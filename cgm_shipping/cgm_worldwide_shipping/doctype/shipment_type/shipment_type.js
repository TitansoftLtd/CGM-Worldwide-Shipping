// Copyright (c) 2026, Titansoft Limited and contributors
// For license information, please see license.txt

frappe.ui.form.on("Shipment Type", {
});

frappe.ui.form.on("Shipment Type Field Rule", {
	form_render(frm, cdt, cdn) {
		load_rule_field_options(frm, locals[cdt][cdn]);
	},
	document_type(frm, cdt, cdn) {
		frappe.model.set_value(cdt, cdn, "fieldname", "");
		frappe.model.set_value(cdt, cdn, "field_label", "");
		load_rule_field_options(frm, locals[cdt][cdn]);
	},
	fieldname(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		const match = (frm._rule_field_options?.[row.document_type] || []).find(
			(opt) => opt.value === row.fieldname
		);
		if (match) {
			frappe.model.set_value(cdt, cdn, "field_label", match.description);
		}
	},
});

function load_rule_field_options(frm, row) {
	if (!row || !row.document_type) {
		return;
	}
	frm._rule_field_options = frm._rule_field_options || {};
	const apply = (options) => {
		const grid_row = frm.fields_dict.field_rules.grid.get_row(row.name);
		const field = grid_row?.grid_form?.fields_dict?.fieldname;
		if (field) {
			field.set_data(options);
		}
	};
	if (frm._rule_field_options[row.document_type]) {
		apply(frm._rule_field_options[row.document_type]);
		return;
	}
	frappe.call({
		method: "cgm_shipping.cgm_worldwide_shipping.doctype.shipment_type.shipment_type.get_rule_field_options",
		args: { document_type: row.document_type },
		callback(r) {
			frm._rule_field_options[row.document_type] = r.message || [];
			apply(frm._rule_field_options[row.document_type]);
		},
	});
}
