"""Air Export's arrival step is confirmed from the shipment's Actions menu.

Stamps Confirmed From Shipment Actions on the step in the template, and on live
shipments that have not completed it. Idempotent.
"""

import frappe

STEP = "Confirm shipment arrival"
TEMPLATE = "Air Export Workflow"


def execute():
	if not frappe.get_meta("CGM Task Template Item").has_field("confirmed_from_shipment"):
		return
	frappe.db.set_value(
		"CGM Task Template Item",
		{"parent": TEMPLATE, "subject": STEP},
		"confirmed_from_shipment",
		1,
		update_modified=False,
	)
	if frappe.get_meta("Task").has_field("custom_confirmed_from_shipment"):
		for name in frappe.get_all(
			"Task",
			filters={
				"custom_task_flow_key": TEMPLATE,
				"subject": STEP,
				"status": ["not in", ("Completed", "Cancelled")],
			},
			pluck="name",
		):
			frappe.db.set_value("Task", name, "custom_confirmed_from_shipment", 1, update_modified=False)
