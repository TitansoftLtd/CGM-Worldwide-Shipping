"""Air Import task 1 closes at project creation when the client's documents are in.

Why: "Receive proforma invoice packing list COA" is the intake step, but the template
row was not marked Complete When Client Documents Are In, so the Project stayed on Draft
even though the CI and packing list were already attached on the Opportunity.

What: sets that flag on Air Import Workflow's first task unless the template already has a
flagged row (an administrator's choice is left alone). The task still only closes when its
Required Document Types (CI, PKL) are attached. Idempotent.
"""

import frappe

TEMPLATE = "Air Import Workflow"
SEQUENCE = 1


def execute():
	if not frappe.get_meta("CGM Task Template Item").has_field("completes_on_intake"):
		return
	if not frappe.db.exists("CGM Task Template", TEMPLATE):
		return
	rows = frappe.get_all(
		"CGM Task Template Item",
		filters={"parent": TEMPLATE, "parenttype": "CGM Task Template"},
		fields=["name", "sequence_no", "completes_on_intake"],
	)
	if any(row.completes_on_intake for row in rows):
		return
	for row in rows:
		if int(row.sequence_no or 0) == SEQUENCE:
			frappe.db.set_value(
				"CGM Task Template Item", row.name, "completes_on_intake", 1, update_modified=False
			)
			print(f"{TEMPLATE}: task {SEQUENCE} now completes on intake")
