"""Seed Shipment Type > Field Visibility rows for Air and Road types.

Starting point only: administrators can edit or delete these rows on the
Shipment Type afterwards. A Shipment Type that already has rules is left alone.
"""

import frappe

AIR_BOOKING_RULES = (
	("shipping_line", "Hide"),
	("vessel", "Hide"),
	("voyage_number", "Hide"),
	("requested_cargo_type", "Hide"),
	("requested_cargo_quantity", "Hide"),
	("quantity", "Hide"),
	("batch_no", "Hide"),
	("airline", "Show"),
	("number_of_packages", "Show"),
	("package_type", "Show"),
)

# Filled from the Air Waybill / Booking Confirmation / Bill of Lading on save.
NON_SEA_OPPORTUNITY_RULES = (
	("custom_net_weight", "Read Only"),
	("custom_number_of_packages", "Read Only"),
	("custom_package_type", "Read Only"),
)


def execute():
	if not frappe.db.exists("DocType", "Shipment Type Field Rule"):
		return
	for name, mode in frappe.get_all(
		"Shipment Type", fields=["name", "default_mode_of_transport"], as_list=True
	):
		mode = (mode or "").strip().lower()
		if mode not in ("air", "road"):
			continue
		doc = frappe.get_doc("Shipment Type", name)
		if doc.get("field_rules"):
			continue
		rules = [("Opportunity", f, b) for f, b in NON_SEA_OPPORTUNITY_RULES]
		if mode == "air":
			rules += [("Booking Confirmation", f, b) for f, b in AIR_BOOKING_RULES]
		for document_type, fieldname, behaviour in rules:
			if frappe.get_meta(document_type).has_field(fieldname):
				doc.append(
					"field_rules",
					{"document_type": document_type, "fieldname": fieldname, "behaviour": behaviour},
				)
		doc.flags.ignore_permissions = True
		doc.save()
