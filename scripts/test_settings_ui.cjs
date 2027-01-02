// Native-grid adapter checks: exact company filtering, retention, queries and add button.
const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");
const handlers = {};
const queries = {};
const buttons = {};
const doc = { configuration_company: "Kairoos", related_parties: [
	{ company: "Kairoos", related_company: "JT" },
	{ company: "Kairoos (JT)", related_company: "Kairoos" },
], business_unit_mappings: [{ company: "Kairoos", business_unit: "JT Unit", related_company: "JT" }] };
const account_fields = ["due_from_account", "due_to_account"].map((fieldname) => ({fieldname}));
const grids = { configuration_company: {} };
for (const table of ["related_parties", "business_unit_mappings"]) {
	grids[table] = { grid: { meta: { fields: account_fields }, get_data: () => doc[table], grid_pagination: { page_index: 3 } } };
}
const frm = { doc, fields_dict: grids, perm: [{write: true}],
	set_query(field, table, query) { queries[`${table}.${field}`] = query; },
	add_custom_button(label, callback) { buttons[label] = callback; },
	refresh_field() {}, dirty() {},
	add_child(table, row) { doc[table].push(row); },
};
const context = { __: (s) => s, locals: { rows: { selected: doc.related_parties[0] } },
	frappe: { ui: { form: { on: (name, events) => { handlers[name] = events; } } },
		db: { get_list: async () => [{name: "JT"}, {name: "Allo"}] },
		model: { set_value() {} }, msgprint() {},
	},
};
vm.runInNewContext(fs.readFileSync(path.join(__dirname,
	"../inter_branch/inter_branch/doctype/inter_branch_settings/inter_branch_settings.js"), "utf8"), context);
(async () => {
	const events = handlers["Inter Branch Settings"];
	// The new JS can arrive before migrate or with stale browser metadata.
	// A missing child table must not abort rendering the entire settings page.
	for (const fields_dict of [
		{ related_parties: grids.related_parties },
		{ ...grids, related_parties: { grid: { meta: {fields: []} } } },
	]) {
		let disabled = false;
		let warning = "";
		const stale = { ...frm, fields_dict,
			disable_save() { disabled = true; },
			set_intro(message) { warning = message; },
			add_custom_button() { throw new Error("New actions must not be enabled on old metadata"); },
		};
		assert.doesNotThrow(() => events.setup(stale));
		assert.doesNotThrow(() => events.refresh(stale));
		assert.doesNotThrow(() => events.configuration_company(stale));
		assert.equal(disabled, true);
		assert.match(warning, /update/i);
	}
	events.setup(frm);
	assert.equal(grids.related_parties.grid.get_data().length, 1);
	assert.equal(doc.related_parties.length, 2);
	doc.configuration_company = "Kairoos (JT)";
	events.configuration_company(frm);
	assert.equal(grids.related_parties.grid.get_data()[0].company, "Kairoos (JT)");
	assert.equal(grids.related_parties.grid.grid_pagination.page_index, 1);
	assert.equal(grids.business_unit_mappings.grid.get_data().length, 0);
	doc.configuration_company = "";
	assert.equal(grids.related_parties.grid.get_data().length, 2);
	doc.configuration_company = "Kairoos";
	const from = queries["related_parties.due_from_account"](doc, "rows", "selected");
	assert.equal(from.filters.company, "Kairoos");
	assert.equal(from.filters.root_type, "Asset");
	assert.equal(from.filters.disabled, 0);
	assert.equal(queries["related_parties.due_to_account"](doc, "rows", "selected").filters.root_type, "Liability");
	events.refresh(frm);
	await buttons["Add Other Companies"]();
	await buttons["Add Other Companies"]();
	assert.equal(doc.related_parties.length, 3);
	assert.equal(doc.related_parties[2].related_company, "Allo");
	assert.equal(doc.related_parties[2].due_from_account, undefined);
	assert.equal(doc.related_parties[1].company, "Kairoos (JT)");
	assert.equal(doc.business_unit_mappings.length, 1);
	console.log("Settings UI checks passed: exact filtering, preserved rows, account queries, duplicate-free addition.");
})().catch((error) => { console.error(error); process.exitCode = 1; });
