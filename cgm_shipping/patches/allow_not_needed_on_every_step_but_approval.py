"""Any template step can be marked Not Needed, except one that needs approval.

Ticks Can Be Marked Not Needed on every step of every template, clears it where the
step needs approval, and brings along tasks nobody has finished. Idempotent.
"""

import frappe


def execute():
	item = "CGM Task Template Item"
	if frappe.get_meta(item).has_field("can_be_not_needed"):
		frappe.db.sql(
			f"update `tab{item}` set can_be_not_needed = if(requires_approval = 1, 0, 1)"
		)
	if frappe.get_meta("Task").has_field("custom_can_be_not_needed"):
		frappe.db.sql(
			"""update `tabTask`
			set custom_can_be_not_needed = if(custom_requires_approval = 1, 0, 1)
			where ifnull(custom_task_flow_key, '') != ''
			and status not in ('Completed', 'Cancelled')"""
		)
