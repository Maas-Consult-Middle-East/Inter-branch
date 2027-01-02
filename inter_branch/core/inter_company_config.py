"""Account roles and validation shared by settings and inter-company posting."""
from __future__ import annotations

import frappe
from frappe import _

ROLES = ("due_from", "due_to")


def account_roles(row):
	"""Yield (role, account, party type, party), retaining old single-account setups."""
	if row.get("due_from_account") and row.get("due_to_account"):
		for role in ROLES:
			yield role, row.get(f"{role}_account"), row.get(f"{role}_party_type"), row.get(f"{role}_party")
		# Old drafts/reversals can still refer to a previous account. Never silently
		# treat that balance as a new receivable or payable.
		if row.get("related_party_account") not in {row.due_from_account, row.due_to_account}:
			if row.get("related_party_account"):
				yield "legacy", row.related_party_account, row.get("party_type"), row.get("party")
	elif row.get("related_party_account"):
		yield "legacy", row.related_party_account, row.get("party_type"), row.get("party")


def allocation_account(row):
	"""Shared expense allocations (including credits reversing them) are receivables."""
	role = "due_from" if row.get("due_from_account") and row.get("due_to_account") else "legacy"
	return next(item for item in account_roles(row) if item[0] == role)


def mirror_account(counter, source_role):
	"""A receivable always mirrors a payable, even when repayment flips the sign."""
	role = {"due_from": "due_to", "due_to": "due_from", "legacy": "legacy"}[source_role]
	# Single-account counterparts remain valid while customers configure the
	# directional accounts; no historic balances are reclassified on migration.
	if not (counter.get("due_from_account") and counter.get("due_to_account")):
		role = "legacy"
	if role == "legacy" and counter.get("related_party_account"):
		return counter.related_party_account, counter.get("party_type"), counter.get("party")
	for candidate, account, party_type, party in account_roles(counter):
		if candidate == role:
			return account, party_type, party
	frappe.throw(_("No compatible reverse account for {0} and {1}. Review Company Accounts before posting.").format(
		counter.company, counter.related_company))


def validate_company_accounts(rows, mappings):
	pairs = {}
	accounts = {}
	for row in rows:
		pair = (row.company, row.related_company)
		if not all(pair) or pair[0] == pair[1]:
			frappe.throw(_("Row {0}: select two different companies.").format(row.idx))
		if pair in pairs:
			frappe.throw(_("Row {0}: only one Company Accounts row is allowed for {1} and {2}.").format(row.idx, *pair))
		pairs[pair] = row
		from_account, to_account = row.get("due_from_account"), row.get("due_to_account")
		if bool(from_account) != bool(to_account) or not (from_account or row.get("related_party_account")):
			frappe.throw(_("Row {0}: select both Due From Account and Due To Account.").format(row.idx))
		if from_account and from_account == to_account:
			frappe.throw(_("Row {0}: Due From and Due To must be different accounts.").format(row.idx))
		currencies = {frappe.get_cached_value("Company", company, "default_currency") for company in pair}
		if len(currencies) != 1 or not next(iter(currencies)):
			frappe.throw(_("Row {0}: both companies must use the same default currency.").format(row.idx))
		currency = next(iter(currencies))
		for role, account, party_type, party in account_roles(row):
			if accounts.setdefault(account, pair) != pair:
				frappe.throw(_("Account {0} is already mapped to another related company.").format(account))
			meta = frappe.db.get_value("Account", account,
				["company", "is_group", "disabled", "root_type", "account_type", "account_currency"], as_dict=True)
			if not meta or meta.company != row.company or meta.is_group or meta.disabled:
				frappe.throw(_("Row {0}: {1} must be an enabled ledger account in {2}.").format(row.idx, account, row.company))
			root_type = {"due_from": "Asset", "due_to": "Liability"}.get(role)
			if root_type and meta.root_type != root_type:
				frappe.throw(_("Row {0}: {1} must be a {2} account.").format(row.idx, account, root_type))
			if meta.account_currency and meta.account_currency != currency:
				frappe.throw(_("Row {0}: {1} must use the company currency {2}.").format(row.idx, account, currency))
			if bool(party_type) != bool(party):
				frappe.throw(_("Row {0}: enter both Party Type and Party for {1}.").format(row.idx, account))
			if meta.account_type in ("Receivable", "Payable") and not (party_type and party):
				frappe.throw(_("Row {0}: Party Type and Party are required for {1}.").format(row.idx, account))
			if party_type and (not frappe.db.exists("Party Type", party_type) or not frappe.db.exists(party_type, party)):
				frappe.throw(_("Row {0}: select a valid Party Type and Party for {1}.").format(row.idx, account))
	for company, related_company in pairs:
		if (related_company, company) not in pairs:
			frappe.throw(_("Add the reverse Company Accounts row: {0} needs accounts for {1}.").format(related_company, company))
	seen = set()
	for row in mappings:
		key = (row.company, row.business_unit)
		if not all(key) or not row.related_company:
			frappe.throw(_("Business Unit Mapping row {0}: Company, Business Unit and Related Company are required.").format(row.idx))
		if key in seen:
			frappe.throw(_("Business Unit {0} is already mapped for {1}.").format(row.business_unit, row.company))
		seen.add(key)
		if (row.company, row.related_company) not in pairs:
			frappe.throw(_("Business Unit {0}: configure Company Accounts for {1} and {2} first.").format(
				row.business_unit, row.company, row.related_company))
