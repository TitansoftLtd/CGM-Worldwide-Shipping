"""Operations Manager may reopen a task marked Not Needed. Only fills an empty list."""

import frappe


def execute():
	settings = frappe.get_single("CGM Shipping Settings")
	if not settings.meta.has_field("task_reopen_roles") or settings.get("task_reopen_roles"):
		return
	if not frappe.db.exists("Role", "Operations Manager"):
		return
	settings.append("task_reopen_roles", {"role": "Operations Manager"})
	settings.save(ignore_permissions=True)
