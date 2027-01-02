// Copyright (c) 2026, Enfono Technologies and contributors
// For license information, please see license.txt

const COMPANY_TABLES = ["related_parties", "business_unit_mappings"];

function company_configuration_ready(frm) {
	const fields = frm.fields_dict;
	const account_fields = fields.related_parties?.grid?.meta?.fields || [];
	return Boolean(fields.configuration_company)
		&& COMPANY_TABLES.every((table) => fields[table]?.grid)
		&& ["due_from_account", "due_to_account"].every((name) =>
			account_fields.some((field) => field.fieldname === name));
}

frappe.ui.form.on("Inter Branch Settings", {
	setup(frm) {
		// A cached pre-migration schema can arrive with the new form script.
		// Let Frappe render the existing controls; refresh explains the mismatch.
		if (!company_configuration_ready(frm)) return;
		for (const table of COMPANY_TABLES) {
			// Filter the displayed rows only. Keep the complete child table in the
			// document so switching companies and saving never drops other mappings.
			const grid = frm.fields_dict[table].grid;
			const get_data = grid.get_data.bind(grid);
			grid.get_data = function (...args) {
				const rows = get_data(...args) || [];
				const company = frm.doc.configuration_company;
				return company ? rows.filter((row) => row.company === company) : rows;
			};
			frm.set_query("related_company", table, (doc, cdt, cdn) => {
				const row = locals[cdt][cdn];
				return { filters: { name: ["!=", row.company || ""] } };
			});
		}
		for (const [role, root_type] of [["due_from", "Asset"], ["due_to", "Liability"]]) {
			frm.set_query(`${role}_account`, "related_parties", (doc, cdt, cdn) => ({
				filters: { company: locals[cdt][cdn].company || "", root_type, is_group: 0, disabled: 0 },
			}));
			frm.set_query(`${role}_party_type`, "related_parties", (doc, cdt, cdn) => ({
				query: "erpnext.setup.doctype.party_type.party_type.get_party_type",
				filters: { account: locals[cdt][cdn][`${role}_account`] },
			}));
		}
	},
	refresh(frm) {
		if (!company_configuration_ready(frm)) {
			frm.disable_save();
			frm.set_intro(__("The Inter Branch update is incomplete or this page has outdated settings. Ask your administrator to finish the site update, then reload the page."), "orange");
			return;
		}
		if (frm.perm[0]?.write) {
			frm.add_custom_button(__("Add Other Companies"), async () => {
				const company = frm.doc.configuration_company;
				if (!company) {
					frappe.msgprint(__("Select Configure Company first."));
					return;
				}
				const companies = await frappe.db.get_list("Company", {
					fields: ["name"], filters: { name: ["!=", company] }, limit: 0,
				});
				for (const related of companies) {
					if (!(frm.doc.related_parties || []).some((row) =>
						row.company === company && row.related_company === related.name)) {
						frm.add_child("related_parties", { company, related_company: related.name });
						frm.dirty();
					}
				}
				frm.refresh_field("related_parties");
			});
		}
	},
	configuration_company(frm) {
		if (!company_configuration_ready(frm)) return;
		for (const table of COMPANY_TABLES) {
			const grid = frm.fields_dict[table].grid;
			grid.grid_pagination.page_index = 1;
			frm.refresh_field(table);
		}
	},
});

function set_mapping_company(frm, cdt, cdn) {
	if (frm.doc.configuration_company) {
		frappe.model.set_value(cdt, cdn, "company", frm.doc.configuration_company);
	}
}

frappe.ui.form.on("Inter Company Related Party", {
	related_parties_add: set_mapping_company,
	company(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		// Legacy rows retain their original company; they carry existing balances.
		if (row.related_party_account) return;
		frappe.model.set_value(cdt, cdn, {
			related_company: "", due_from_account: "", due_to_account: "",
			due_from_party_type: "", due_from_party: "", due_to_party_type: "", due_to_party: "",
		});
	},
	due_from_party_type(frm, cdt, cdn) { frappe.model.set_value(cdt, cdn, "due_from_party", ""); },
	due_to_party_type(frm, cdt, cdn) { frappe.model.set_value(cdt, cdn, "due_to_party", ""); },
});

frappe.ui.form.on("Inter Company Business Unit Mapping", {
	business_unit_mappings_add: set_mapping_company,
	company(frm, cdt, cdn) {
		frappe.model.set_value(cdt, cdn, { related_company: "", business_unit: "" });
	},
});
