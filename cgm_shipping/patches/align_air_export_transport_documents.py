"""Air Export lists Booking Confirmation first and optional, as Air Import does.

An air shipment can start from a Booking Confirmation when the Air Waybill is not
issued yet. Air Export had the booking listed after the waybill and marked required;
the start rules already treat it as optional on air, so this only brings the listing
in line. Idempotent.
"""

import frappe


def execute():
	frappe.db.set_value(
		"Shipment Type Transport Document",
		{"parent": "Air Export", "transport_document": "Booking Confirmation"},
		{"sort_order": 0, "is_required_for_start": 0},
		update_modified=False,
	)
