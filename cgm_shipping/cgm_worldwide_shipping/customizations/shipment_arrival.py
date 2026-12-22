"""Confirm a step from the shipment's Actions menu.

A template step marked Confirmed From Shipment Actions (the arrival of an air export)
needs no assignee: anyone who can open the shipment confirms it, which completes the
step through the normal Task save, so its dependencies and the status chart still apply.
"""

import frappe
from frappe import _

TASK_FLAG = "custom_confirmed_from_shipment"


def _pending_task(project: str) -> str | None:
	if not frappe.get_meta("Task").has_field(TASK_FLAG):
		return None
	return frappe.db.get_value(
		"Task",
		{
			TASK_FLAG: 1,
			"project": project,
			"status": ["not in", ("Completed", "Cancelled")],
		},
		"name",
		order_by="custom_sequence_no asc",
	)


@frappe.whitelist()
def pending_confirmation(project: str) -> dict | None:
	"""The step the Actions button would confirm, or None."""
	if not frappe.has_permission("Project", "read", project):
		return None
	name = _pending_task(project)
	if not name:
		return None
	return {"task": name, "subject": frappe.db.get_value("Task", name, "subject")}


@frappe.whitelist()
def confirm_from_shipment(project: str) -> str:
	frappe.has_permission("Project", "read", project, throw=True)
	name = _pending_task(project)
	if not name:
		frappe.throw(_("Nothing is waiting to be confirmed on this shipment."))
	task = frappe.get_doc("Task", name)
	task.status = "Completed"
	task.completed_by = frappe.session.user
	task.completed_on = frappe.utils.now_datetime()
	task.flags.ignore_permissions = True
	task.save()
	return task.name
