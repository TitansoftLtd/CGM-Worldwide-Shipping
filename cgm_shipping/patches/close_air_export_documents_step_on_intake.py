"""Air Export's "Receive documents from client" closes when the client documents are in.

The step stayed Open (and the status chart on Draft) even with CI and PKL attached on
the Opportunity. Marks the template step Complete When Client Documents Are In, then
closes it on live shipments whose documents are already there. Idempotent.
"""

import frappe

TEMPLATE = "Air Export Workflow"
STEP = "Receive documents from client"


def execute():
	frappe.db.set_value(
		"CGM Task Template Item",
		{"parent": TEMPLATE, "subject": STEP},
		"completes_on_intake",
		1,
		update_modified=False,
	)
	from cgm_shipping.cgm_worldwide_shipping.task_engine import retry_intake_auto_complete

	for project in frappe.get_all(
		"Task",
		filters={"custom_task_flow_key": TEMPLATE, "subject": STEP, "status": "Open"},
		pluck="project",
	):
		if project:
			retry_intake_auto_complete(frappe.get_doc("Project", project))
