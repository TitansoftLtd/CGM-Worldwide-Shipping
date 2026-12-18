"""Air shipments are not asked for Port of Loading / Port of Discharge.

Adds Hide rows to Shipment Type > Field Visibility for every Air Shipment Type on
the Air Waybill, Booking Confirmation and Project. A starting point only: edit or
delete the rows on the Shipment Type to change it. Rows already present are left alone.
"""

import frappe

RULES = (
	("Air Waybill", "port_of_loading"),
	("Air Waybill", "port_of_discharge"),
	("Booking Confirmation", "port_of_loading"),
	("Booking Confirmation", "port_of_discharge"),
	("Project", "custom_port_of_loading"),
	("Project", "custom_port_of_discharge"),
	("Opportunity", "custom_port_of_loading"),
	("Opportunity", "custom_port_of_discharge"),
)


def execute():
	if not frappe.db.exists("DocType", "Shipment Type Field Rule"):
		return
	for name in frappe.get_all("Shipment Type", filters={"default_mode_of_transport": "Air"}, pluck="name"):
		doc = frappe.get_doc("Shipment Type", name)
		have = {(r.document_type, r.fieldname) for r in doc.get("field_rules") or []}
		added = False
		for document_type, fieldname in RULES:
			if (document_type, fieldname) in have:
				continue
			if not frappe.get_meta(document_type).has_field(fieldname):
				continue
			doc.append(
				"field_rules",
				{"document_type": document_type, "fieldname": fieldname, "behaviour": "Hide"},
			)
			added = True
		if added:
			doc.flags.ignore_permissions = True
			doc.save()
