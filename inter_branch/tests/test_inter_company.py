"""Unit tests for inter-company mirror planning.

Stand-in rows and lookups only — no companies or chart of accounts needed.

Run:
    bench --site <site> run-tests --module inter_branch.tests.test_inter_company
"""

import unittest

import frappe

from inter_branch.core.inter_company import _prorate, plan_mirrors

RELATED = [
	frappe._dict(company="Kairoos", related_party_account="Related Party - Allo - K", related_company="Allo"),
	frappe._dict(company="Allo", related_party_account="Related Party - Kairoos - A", related_company="Kairoos"),
]

# Kairoos account -> Allo account, by account name.
ALLO_CHART = {"Software Expenses - K": "Software Expenses - A", "Rent - K": "Rent - A", "Bank - K": "Bank - A"}


def map_account(account, company):
	return ALLO_CHART.get(account) if company == "Allo" else None


def account_company(account):
	return "Allo" if account.endswith(" - A") else "Kairoos"


def leg(idx, account, debit=0.0, credit=0.0, **extra):
	return frappe._dict(idx=idx, account=account, debit=debit, credit=credit, **extra)


def plan(rows):
	return plan_mirrors("Kairoos", rows, RELATED, map_account, account_company)


def summary(legs):
	return sorted((l["account"], l["side"], l["amount"]) for l in legs)


class TestPlanMirrors(unittest.TestCase):
	def test_shared_expense_split_70_30(self):
		result = plan([
			leg(1, "Software Expenses - K", debit=700),
			leg(2, "Related Party - Allo - K", debit=300),
			leg(3, "Bank - K", credit=1000),
		])
		self.assertEqual(list(result), ["Allo"])
		self.assertEqual(
			summary(result["Allo"]),
			[("Related Party - Kairoos - A", "credit", 300), ("Software Expenses - A", "debit", 300)],
		)

	def test_offset_is_prorated_across_same_side_lines(self):
		result = plan([
			leg(1, "Software Expenses - K", debit=400),
			leg(2, "Rent - K", debit=300),
			leg(3, "Related Party - Allo - K", debit=300),
			leg(4, "Bank - K", credit=1000),
		])["Allo"]
		debits = sum(l["amount"] for l in result if l["side"] == "debit")
		self.assertEqual(debits, 300)
		self.assertEqual(
			summary(result),
			[
				("Related Party - Kairoos - A", "credit", 300),
				("Rent - A", "debit", 128.57),
				("Software Expenses - A", "debit", 171.43),
			],
		)

	def test_credit_to_related_party_mirrors_as_debit(self):
		# Allo paid a Kairoos bill: Kairoos books the expense and owes Allo.
		result = plan([
			leg(1, "Software Expenses - K", debit=500),
			leg(2, "Related Party - Allo - K", credit=500, custom_inter_company_account="Bank - A"),
		])["Allo"]
		self.assertEqual(
			summary(result), [("Bank - A", "credit", 500), ("Related Party - Kairoos - A", "debit", 500)]
		)

	def test_override_wins_over_same_side_lines(self):
		result = plan([
			leg(1, "Software Expenses - K", debit=700),
			leg(2, "Related Party - Allo - K", debit=300, custom_inter_company_account="Rent - A"),
			leg(3, "Bank - K", credit=1000),
		])["Allo"]
		self.assertIn(("Rent - A", "debit", 300), summary(result))

	def test_funding_entry_without_override_is_refused(self):
		with self.assertRaises(frappe.ValidationError):
			plan([leg(1, "Related Party - Allo - K", debit=300), leg(2, "Bank - K", credit=300)])

	def test_override_in_wrong_company_is_refused(self):
		with self.assertRaises(frappe.ValidationError):
			plan([
				leg(1, "Related Party - Allo - K", debit=300, custom_inter_company_account="Bank - K"),
				leg(2, "Bank - K", credit=300),
			])

	def test_unmatched_offset_account_is_refused(self):
		with self.assertRaises(frappe.ValidationError):
			plan([
				leg(1, "Travel - K", debit=700),
				leg(2, "Related Party - Allo - K", debit=300),
				leg(3, "Bank - K", credit=1000),
			])

	def test_business_unit_of_the_related_party_line_reaches_every_mirror_leg(self):
		result = plan([
			leg(1, "Software Expenses - K", debit=700, business_unit="BU Kairoos"),
			leg(2, "Related Party - Allo - K", debit=300, business_unit="BU Allo"),
			leg(3, "Bank - K", credit=1000),
		])["Allo"]
		self.assertEqual({l["business_unit"] for l in result}, {"BU Allo"})

	def test_entry_without_related_party_lines_plans_nothing(self):
		self.assertEqual(plan([leg(1, "Software Expenses - K", debit=10), leg(2, "Bank - K", credit=10)]), {})

	def test_auto_inserted_legs_are_not_offsets(self):
		result = plan([
			leg(1, "Software Expenses - K", debit=700),
			leg(2, "Due from X - K", debit=50, custom_auto_inserted=1),
			leg(3, "Related Party - Allo - K", debit=300),
			leg(4, "Bank - K", credit=1050),
		])["Allo"]
		self.assertIn(("Software Expenses - A", "debit", 300), summary(result))


class TestProrate(unittest.TestCase):
	def test_shares_always_sum_to_amount(self):
		shares = _prorate(100, [1, 1, 1])
		self.assertEqual(shares, [33.33, 33.33, 33.34])
		self.assertEqual(round(sum(shares), 2), 100)


class TestMirrorSubmission(unittest.TestCase):
	def test_mirror_submits_with_recursion_guard_and_system_permissions(self):
		self._run_submission()

	def test_submission_failure_propagates_to_source(self):
		with self.assertRaisesRegex(frappe.ValidationError, "Target validation failed"):
			self._run_submission(frappe.ValidationError("Target validation failed"))

	def _run_submission(self, failure=None):
		from unittest.mock import MagicMock, patch
		from contextlib import ExitStack
		from inter_branch.core import inter_company as module

		doc = frappe._dict(company="Kairoos", posting_date="2027-01-02", doctype="Journal Entry",
			name="SOURCE-1", user_remark="Shared cost")
		je = MagicMock()
		je.flags = frappe._dict()
		je.name = "MIRROR-1"
		def submit():
			self.assertTrue(je.flags.skip_inter_company_mirror)
			self.assertTrue(je.flags.ignore_permissions)
			self.assertTrue(module._skip(je))
			je.insert.assert_called_once_with(ignore_permissions=True)
			if failure:
				raise failure
		je.submit.side_effect = submit
		legs = plan([leg(1, "Software Expenses - K", debit=700),
			leg(2, "Related Party - Allo - K", debit=300), leg(3, "Bank - K", credit=1000)])
		with ExitStack() as stack:
			for target, kwargs in [
				("_plan", {"return_value": legs}),
				("frappe.get_meta", {}),
				("frappe.get_cached_value", {"return_value": "Main - A"}),
				("ib_config.get_bridge_branch", {"return_value": None}),
				("ib_journal._new_journal_entry", {"return_value": je}),
				("ib_journal._add_leg", {}),
				("frappe.msgprint", {}),
				("frappe.utils.get_link_to_form", {"return_value": "MIRROR-1"}),
				("_", {"side_effect": lambda text: text}),
			]:
				stack.enter_context(patch(f"inter_branch.core.inter_company.{target}", **kwargs))
			module.post_related_party_mirrors(doc)
		je.submit.assert_called_once()
