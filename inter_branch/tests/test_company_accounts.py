"""Directional accounts, separate unit mappings and non-destructive legacy migration."""
from copy import deepcopy
import unittest
from unittest.mock import MagicMock, patch

import frappe

from inter_branch.core.inter_company import plan_mirrors, split_related_party_allocations
from inter_branch.core.inter_company_config import allocation_account, validate_company_accounts
from inter_branch.patches.v0_1.separate_company_account_mappings import migrate_rows
from inter_branch.tests._stubs import DocStub


def configurations():
	return [frappe._dict(idx=1, company="A", related_company="B", due_from_account="From B - A", due_to_account="To B - A"),
		frappe._dict(idx=2, company="B", related_company="A", due_from_account="From A - B", due_to_account="To A - B")]


class TestDirectionalMirrors(unittest.TestCase):
	def test_both_directions_and_balance_reductions(self):
		for company, target in (("A", "B"), ("B", "A")):
			for source_prefix, mirror_prefix in (("From", "To"), ("To", "From")):
				for side, mirror_side in (("debit", "credit"), ("credit", "debit")):
					with self.subTest(company=company, account=source_prefix, side=side):
						rows = [frappe._dict(idx=1, account=f"{source_prefix} {target} - {company}",
							debit=300 if side == "debit" else 0, credit=300 if side == "credit" else 0,
							custom_inter_company_account=f"Bank - {target}", business_unit="Unit")]
						result = plan_mirrors(company, rows, configurations(), lambda *_: None,
							lambda account: account[-1])[target]
						self.assertEqual(result[0]["account"], f"{mirror_prefix} {company} - {target}")
						self.assertEqual(result[0]["side"], mirror_side)
						self.assertEqual(result[0]["amount"], 300)
						self.assertEqual(result[1]["side"], side)
						self.assertEqual(result[1]["amount"], 300)
						self.assertEqual(result[0]["business_unit"], "Unit")

	def test_receivable_and_payable_use_their_own_party(self):
		config = configurations()
		config[1].update(due_from_party_type="Customer", due_from_party="Customer A",
			due_to_party_type="Supplier", due_to_party="Supplier A")
		for account, expected in (("From B - A", "Supplier A"), ("To B - A", "Customer A")):
			result = plan_mirrors("A", [frappe._dict(idx=1, account=account, debit=10,
				custom_inter_company_account="Bank - B")], config, lambda *_: None, lambda _: "B")["B"]
			self.assertEqual(result[0]["party"], expected)

	def test_legacy_counterpart_is_preserved_during_transition(self):
		config = configurations()
		config[1] = frappe._dict(company="B", related_company="A", related_party_account="Old A - B")
		result = plan_mirrors("A", [frappe._dict(idx=1, account="From B - A", credit=10,
			custom_inter_company_account="Bank - B")], config, lambda *_: None, lambda _: "B")["B"]
		self.assertEqual((result[0]["account"], result[0]["side"]), ("Old A - B", "debit"))

	def test_old_distinct_account_still_mirrors_old_counterpart(self):
		config = configurations()
		for row in config:
			row.related_party_account = f"Old - {row.company}"
		result = plan_mirrors("A", [frappe._dict(idx=1, account="Old - A", credit=10,
			custom_inter_company_account="Bank - B")], config, lambda *_: None, lambda _: "B")["B"]
		self.assertEqual(result[0]["account"], "Old - B")

	def test_missing_reverse_refused(self):
		with self.assertRaises(frappe.ValidationError):
			plan_mirrors("A", [frappe._dict(idx=1, account="From B - A", debit=10)],
				configurations()[:1], lambda *_: None, lambda _: "B")


class TableDoc(DocStub):
	def append(self, field, values):
		row = Row(**values)
		getattr(self, field).append(row)
		return row

	def set(self, field, value):
		setattr(self, field, value)


class Row(frappe._dict):
	def set(self, field, value):
		self[field] = value

	def as_dict(self, **kwargs):
		return dict(self)


class TestUnitSplit(unittest.TestCase):
	def test_two_units_share_one_company_mapping_and_save_twice_does_not_resplit(self):
		for sign in (1, -1):
			with self.subTest(sign=sign):
				source = Row(idx=1, account="Software - A", debit=1000 if sign == 1 else 0,
					credit=1000 if sign == -1 else 0, debit_in_account_currency=1000 if sign == 1 else 0,
					credit_in_account_currency=1000 if sign == -1 else 0, business_unit_allocation="Shared")
				doc = TableDoc(company="A", voucher_type="Journal Entry", flags=frappe._dict(), accounts=[source])
				settings = frappe._dict(enabled=1, related_parties=configurations(), business_unit_mappings=[
					frappe._dict(company="A", business_unit=unit, related_company="B") for unit in ("B1", "B2")])
				rule = frappe._dict(company="A", disabled=0, contribution_matrix=[
					frappe._dict(business_unit=unit, allocation_percentage=percent)
					for unit, percent in (("A1", 70), ("B1", 20), ("B2", 10))])
				with patch("inter_branch.core.inter_company.ib_config.get_settings", return_value=settings), \
					patch("inter_branch.core.inter_company.frappe.get_meta") as meta, \
					patch("inter_branch.core.inter_company.frappe.get_doc", return_value=rule), \
					patch("inter_branch.core.inter_company.frappe.get_cached_value", return_value="SAR"), \
					patch("inter_branch.core.inter_company._map_account", return_value="Software - B"):
					meta.return_value.has_field.return_value = True
					split_related_party_allocations(doc)
					split_related_party_allocations(doc)
				self.assertEqual([r.account for r in doc.accounts], ["Software - A", "From B - A", "From B - A"])
				field = "debit" if sign == 1 else "credit"
				self.assertEqual([r[field] for r in doc.accounts], [700, 200, 100])
				self.assertTrue(all(not r.business_unit_allocation for r in doc.accounts))
				self.assertEqual([r.idx for r in doc.accounts], [1, 2, 3])
				self.assertEqual(doc.accounts[1].custom_inter_company_account, "Software - B")


class TestSettingsValidation(unittest.TestCase):
	def setUp(self):
		self.rows = configurations()
		self.meta = {
			account: frappe._dict(company=row.company, is_group=0, disabled=0,
				root_type="Asset" if role == "due_from" else "Liability", account_currency="SAR")
			for row in self.rows for role, account in (("due_from", row.due_from_account), ("due_to", row.due_to_account))
		}
		self.db = MagicMock()
		self.db.get_value.side_effect = lambda doctype, account, *args, **kwargs: self.meta.get(account)
		self.addCleanup(patch.stopall)
		patch("inter_branch.core.inter_company_config.frappe.db", new=self.db).start()
		patch("inter_branch.core.inter_company_config.frappe.get_cached_value", return_value="SAR").start()

	def validate(self, mappings=None):
		validate_company_accounts(self.rows, mappings or [])

	def test_valid_multiple_units_for_one_pair(self):
		self.validate([frappe._dict(company="A", business_unit=unit, related_company="B") for unit in ("B1", "B2")])

	def test_invalid_account_properties(self):
		for field, value in (("company", "B"), ("is_group", 1), ("disabled", 1), ("root_type", "Liability"), ("account_currency", "USD")):
			with self.subTest(field=field):
				original = self.meta["From B - A"].get(field)
				self.meta["From B - A"][field] = value
				with self.assertRaises(frappe.ValidationError): self.validate()
				self.meta["From B - A"][field] = original

	def test_missing_or_same_accounts(self):
		for value in (None, "From B - A"):
			self.rows[0].due_to_account = value
			with self.assertRaises(frappe.ValidationError): self.validate()

	def test_missing_reverse(self):
		self.rows.pop()
		with self.assertRaises(frappe.ValidationError): self.validate()

	def test_self_company(self):
		self.rows[0].related_company = "A"
		with self.assertRaises(frappe.ValidationError): self.validate()

	def test_duplicate_pair(self):
		self.rows.append(deepcopy(self.rows[0]))
		with self.assertRaises(frappe.ValidationError): self.validate()

	def test_account_reuse(self):
		row = deepcopy(self.rows[0]); row.related_company = "C"; self.rows.append(row)
		with self.assertRaises(frappe.ValidationError): self.validate()

	def test_duplicate_unit(self):
		mapping = frappe._dict(company="A", business_unit="B1", related_company="B")
		with self.assertRaises(frappe.ValidationError): self.validate([mapping, mapping])

	def test_unit_without_company_accounts(self):
		with self.assertRaises(frappe.ValidationError):
			self.validate([frappe._dict(company="A", business_unit="C1", related_company="C")])

	def test_currency_mismatch(self):
		with patch("inter_branch.core.inter_company_config.frappe.get_cached_value", side_effect=["SAR", "USD"]):
			with self.assertRaises(frappe.ValidationError): self.validate()

	def test_receivable_requires_party(self):
		self.meta["From B - A"].account_type = "Receivable"
		with self.assertRaises(frappe.ValidationError): self.validate()
		self.rows[0].update(due_from_party_type="Customer", due_from_party="B Customer")
		self.validate()
		self.db.exists.return_value = False
		with self.assertRaises(frappe.ValidationError): self.validate()


class TestLegacyMigration(unittest.TestCase):
	def test_preserves_accounts_parties_and_units_and_is_idempotent(self):
		settings = TableDoc(related_parties=[Row(company="A", related_company="B", related_party_account="Old B - A",
			business_unit=unit, party_type="Supplier", party="B Supplier") for unit in ("B1", "B2")], business_unit_mappings=[])
		migrate_rows(settings)
		migrate_rows(settings)
		self.assertEqual(len(settings.related_parties), 1)
		self.assertEqual(allocation_account(settings.related_parties[0]), ("legacy", "Old B - A", "Supplier", "B Supplier"))
		self.assertEqual({r.business_unit for r in settings.business_unit_mappings}, {"B1", "B2"})
		self.assertFalse(settings.related_parties[0].get("due_from_account"))

	def test_conflicts_stop_migration(self):
		settings = TableDoc(related_parties=[Row(company="A", related_company="B", related_party_account=account)
			for account in ("One", "Two")], business_unit_mappings=[])
		with self.assertRaises(frappe.ValidationError): migrate_rows(settings)
