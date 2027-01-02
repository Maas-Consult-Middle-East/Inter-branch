"""Separate legacy BU rows without changing account balances or posting semantics."""
import frappe


def migrate_rows(settings):
	"""Consolidate repeated company pairs and copy units; safe to run more than once."""
	pairs = {}
	mappings = {
		(row.company, row.business_unit): row.related_company
		for row in settings.get("business_unit_mappings") or []
	}
	keep = []
	for row in settings.get("related_parties") or []:
		pair = (row.company, row.related_company)
		first = pairs.get(pair)
		if first:
			fields = ("related_party_account", "party_type", "party", "due_from_account", "due_to_account",
				"due_from_party_type", "due_from_party", "due_to_party_type", "due_to_party")
			if any(first.get(field) != row.get(field) for field in fields):
				raise frappe.ValidationError(f"Conflicting legacy account mappings for {pair}. Review before migrating.")
		else:
			pairs[pair] = row
			keep.append(row)
		if row.get("business_unit"):
			key = (row.company, row.business_unit)
			if key in mappings and mappings[key] != row.related_company:
				raise frappe.ValidationError(f"Conflicting Business Unit mapping for {key}. Review before migrating.")
			if key not in mappings:
				settings.append("business_unit_mappings", {
					"company": row.company, "business_unit": row.business_unit,
					"related_company": row.related_company,
				})
				mappings[key] = row.related_company
		row.business_unit = None
	settings.set("related_parties", keep)


def execute():
	settings = frappe.get_single("Inter Branch Settings")
	migrate_rows(settings)
	settings.save(ignore_permissions=True)
