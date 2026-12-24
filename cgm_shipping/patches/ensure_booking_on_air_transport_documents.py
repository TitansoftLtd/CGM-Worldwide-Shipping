"""Air Import and Air Export offer a Booking Confirmation, listed first and optional.

align_air_export_transport_documents only updated a Booking Confirmation row that was
already there, so a site whose Air Export listed just the Air Waybill kept showing only
"Add Air Waybill". This adds the row when it is missing and sets it in the same way
when it is not. Idempotent.
"""

import frappe

CHILD = "Shipment Type Transport Document"
BOOKING = "Booking Confirmation"
SHIPMENT_TYPES = ("Air Import", "Air Export")


def execute():
	if not frappe.db.exists("DocType", CHILD):
		return
	for shipment_type in SHIPMENT_TYPES:
		if not frappe.db.exists("Shipment Type", shipment_type):
			continue
		rows = frappe.get_all(
			CHILD,
			filters={"parent": shipment_type, "parenttype": "Shipment Type"},
			fields=["name", "transport_document", "idx"],
			order_by="idx asc",
		)
		if not rows:
			# No rows: the defaults derived from the Shipment Type already include it.
			continue
		existing = next((r for r in rows if r.transport_document == BOOKING), None)
		if existing:
			frappe.db.set_value(
				CHILD,
				existing.name,
				{"sort_order": 0, "is_required_for_start": 0},
				update_modified=False,
			)
			continue
		frappe.get_doc(
			{
				"doctype": CHILD,
				"parent": shipment_type,
				"parenttype": "Shipment Type",
				"parentfield": "transport_documents",
				"idx": max(r.idx or 0 for r in rows) + 1,
				"transport_document": BOOKING,
				"sort_order": 0,
				"is_required_for_start": 0,
			}
		).db_insert()
		print(f"{shipment_type}: added {BOOKING} to its transport documents")
