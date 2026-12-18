"""Fill Required Document Types on template tasks whose name states the document.

Why: these tasks had Document Upload Required ticked but no Required Document Types, so
the template said "needs documents" without saying which. The task name makes it clear:
"Client shares airwaybill" needs the AWB, "Receive invoice and packing list" needs CI and PKL.

What: sets the list on the rows below, only where the row's list is still empty, so a value an
administrator has chosen is never overwritten. Matched by template, sequence and subject.

Deliberately NOT here: Lodge Delivery Order (Sea Import 14, Sea Import LCL 12). It must not
block on an upload - see stop_requiring_sea_import_step_documents. Tasks whose name does not
say which document (e.g. "Receive shipment documents") are left for the team to choose.

Idempotent. One-time - retire per docs/guides/patches.md once staging and production Patch
Log show it.
"""

import frappe

# (template, sequence, subject, Required Document Types)
ROWS = (
	("Sea Export Workflow", 1, "Receive booking from shipping line", "Booking"),
	("Sea Export Workflow", 2, "Receive invoice and packing list from client", "CI, PKL"),
	("Road Transit Outbound Workflow", 1, "Receive invoice and packing list from client", "CI, PKL"),
	("Air Import Workflow", 8, "Client shares airwaybill", "AWB"),
	("Air Export Workflow", 4, "Generate airwaybill number", "AWB"),
	("Sea Transit Import Workflow", 10, "Obtain C2 and exit note", "C2, Exit Note"),
	("Road Import workflow", 12, "Obtain C2", "C2"),
	("Road Transit Inbound Workflow", 12, "Obtain C2", "C2"),
)


def execute():
	for template, sequence, subject, documents in ROWS:
		rows = frappe.get_all(
			"CGM Task Template Item",
			filters={"parent": template, "parenttype": "CGM Task Template", "sequence_no": sequence},
			fields=["name", "subject", "required_document_types"],
		)
		for row in rows:
			if (row.subject or "").strip().lower() != subject.lower():
				continue
			if (row.required_document_types or "").strip():
				continue
			frappe.db.set_value(
				"CGM Task Template Item", row.name, "required_document_types", documents, update_modified=False
			)
			print(f"{template} step {sequence}: Required Document Types = {documents}")
