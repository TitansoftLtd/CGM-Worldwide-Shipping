"""Fill Port of Loading / Port of Discharge on existing Projects.

The Project had no port fields, so the copy from Opportunity / Air Waybill /
Booking / Bill of Lading skipped them. Now that the fields exist, copy the values
from each Project's source Opportunity where the Project's own are empty.
"""

import frappe

FIELDS = ("custom_port_of_loading", "custom_port_of_discharge")


def execute():
	meta = frappe.get_meta("Project")
	if not all(meta.has_field(f) for f in FIELDS):
		return
	if not frappe.get_meta("Opportunity").has_field(FIELDS[0]):
		return
	for project in frappe.get_all(
		"Project",
		filters={"custom_source_opportunity": ["is", "set"]},
		fields=["name", "custom_source_opportunity", *FIELDS],
	):
		values = frappe.db.get_value("Opportunity", project.custom_source_opportunity, list(FIELDS), as_dict=True)
		if not values:
			continue
		updates = {f: values[f] for f in FIELDS if values.get(f) and not project.get(f)}
		if updates:
			frappe.db.set_value("Project", project.name, updates, update_modified=False)
