"""Template steps name a Department record instead of a typed stem.

Department on a CGM Task Template step is now a Link. Rows saved as "Finance" become
"Finance - <abbr>" (the site's own Department), so the list opens on the right value
and a template saves. Tasks are still created against each shipment's company, as
the engine reads only the part before the dash. A stem with no matching Department
is left as it is. Idempotent.
"""

import frappe


def execute():
	if not frappe.db.exists("DocType", "Department"):
		return
	from cgm_shipping.cgm_worldwide_shipping.customizations.task_template_seed_data import (
		resolve_department,
	)

	for row in frappe.get_all(
		"CGM Task Template Item", fields=["name", "department_role"]
	):
		resolved = resolve_department(row.department_role)
		if resolved and resolved != row.department_role:
			frappe.db.set_value(
				"CGM Task Template Item", row.name, "department_role", resolved, update_modified=False
			)
