"""Fill an empty Quantity from packages on Opportunities and Projects.

Why: an Air Booking Confirmation has packages and no containers, but its Quantity was only
worked out from container rows, so Opportunities and Projects created from one (e.g.
CRM-OPP-2026-00150 / PROJ-0130) had Number of Packages and Package Type filled and an empty
Quantity. The booking now falls back to the packages summary; this repairs the records that
already exist.

What: where Quantity is empty, packages are filled and there are no container rows, set
Quantity to "<count> <type>" (the same text LCL and the Air Waybill use). Never overwrites a
Quantity that is already there. Idempotent.
"""

import frappe

from cgm_shipping.cgm_worldwide_shipping.customizations.shipment import (
	package_count_quantity_summary,
)


def execute():
	for doctype in ("Opportunity", "Project"):
		meta = frappe.get_meta(doctype)
		if not all(meta.has_field(f) for f in ("custom_quantity", "custom_number_of_packages")):
			continue
		container_table = meta.get_field("custom_container_information")
		for row in frappe.db.sql(
			f"""select name, custom_number_of_packages, custom_package_type from `tab{doctype}`
			where ifnull(custom_quantity, '') = '' and ifnull(custom_number_of_packages, '') != ''""",
			as_dict=True,
		):
			if container_table and frappe.db.exists(
				container_table.options, {"parent": row.name, "parenttype": doctype}
			):
				continue
			quantity = package_count_quantity_summary(row.custom_number_of_packages, row.custom_package_type)
			if quantity:
				frappe.db.set_value(doctype, row.name, "custom_quantity", quantity, update_modified=False)
				print(f"{doctype} {row.name}: Quantity = {quantity}")
