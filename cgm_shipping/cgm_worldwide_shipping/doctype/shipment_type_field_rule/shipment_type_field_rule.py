# Copyright (c) 2026, Titansoft Limited and contributors
# For license information, please see license.txt

import frappe
from frappe import _
from frappe.model.document import Document


class ShipmentTypeFieldRule(Document):
	def validate(self):
		meta = frappe.get_meta(self.document_type)
		field = meta.get_field(self.fieldname)
		if not field:
			frappe.throw(
				_("Row {0}: {1} has no field named {2}.").format(
					self.idx, _(self.document_type), frappe.bold(self.fieldname)
				)
			)
