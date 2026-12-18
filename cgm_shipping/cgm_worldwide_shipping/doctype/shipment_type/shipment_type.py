# Copyright (c) 2026, Titansoft Limited and contributors
# For license information, please see license.txt

import frappe
from frappe.model.document import Document

FIELD_RULE_DOCTYPES = ("Opportunity", "Project", "Booking Confirmation", "Bill of Lading", "Air Waybill")
_LAYOUT_FIELDTYPES = {"Section Break", "Column Break", "Tab Break", "HTML", "Heading", "Button"}


class ShipmentType(Document):
	def autoname(self):
		self.name = (self.shipment_type_name or "").strip()

	def validate(self):
		for row in self.get("field_rules") or []:
			field = frappe.get_meta(row.document_type).get_field(row.fieldname)
			row.field_label = (field.label or row.fieldname) if field else row.fieldname

	def on_update(self):
		frappe.cache.hdel("cgm_field_rules", self.name)

	def on_trash(self):
		frappe.cache.hdel("cgm_field_rules", self.name)


@frappe.whitelist()
def get_field_rules(shipment_type: str | None = None) -> dict:
	"""Field rules for a Shipment Type: {doctype: {fieldname: "Hide" | "Show" | "Read Only"}}."""
	shipment_type = (shipment_type or "").strip()
	if not shipment_type or not frappe.db.exists("Shipment Type", shipment_type):
		return {}
	cached = frappe.cache.hget("cgm_field_rules", shipment_type)
	if cached is not None:
		return cached
	rules: dict[str, dict[str, str]] = {}
	for row in frappe.get_all(
		"Shipment Type Field Rule",
		filters={"parent": shipment_type, "parenttype": "Shipment Type"},
		fields=["document_type", "fieldname", "behaviour"],
		order_by="idx",
	):
		rules.setdefault(row.document_type, {})[row.fieldname] = row.behaviour
	frappe.cache.hset("cgm_field_rules", shipment_type, rules)
	return rules


@frappe.whitelist()
def get_rule_field_options(document_type: str) -> list[dict]:
	"""Fields of a document that a rule may control, for the Field picker."""
	if document_type not in FIELD_RULE_DOCTYPES:
		return []
	return [
		{"value": f.fieldname, "description": f.label or f.fieldname}
		for f in frappe.get_meta(document_type).fields
		if f.fieldtype not in _LAYOUT_FIELDTYPES
	]
