"""Every `fetch_from` the app ships must point at a field that exists.

Frappe resolves `fetch_from` as one hop: `<link field on this doctype>.<field on the
linked doctype>`. Name a field the target does not have and one of two things happens,
neither of them loud:

* the fetch silently returns nothing, which is how `custom_client_ref_no` pointed at
  `custom_shipment.custom_client_ref_no` for months while Project calls it
  `custom_client_refrence_no`; or
* the save throws `Please check the value of "Fetch From" set for field X`, which is
  how `custom_idfno` blocked every Quotation that had a shipment linked, since the IDF
  number lives on IDF UCR Record and never on Project.

Both shipped in the same file and neither was caught by a test. This walks all of them.
"""

import json
import unittest
from collections import defaultdict
from pathlib import Path

import frappe


def _custom_files():
	app = Path(frappe.get_app_path("cgm_shipping"))
	return sorted(app.glob("*/custom/*.json"))


def _shipped_fields():
	"""fieldname sets the app itself adds, per doctype, so a site that has not migrated
	this branch yet does not fail the test for fields the branch introduces."""
	shipped = defaultdict(set)
	for path in _custom_files():
		data = json.loads(path.read_text())
		for field in data.get("custom_fields") or []:
			if field.get("fieldname"):
				shipped[field["dt"]].add(field["fieldname"])
	return shipped


ALWAYS_PRESENT = {
	"name", "owner", "creation", "modified", "modified_by", "docstatus", "idx",
	"parent", "parentfield", "parenttype",
}


class TestFetchFromTargets(unittest.TestCase):
	def test_every_fetch_from_resolves(self):
		shipped = _shipped_fields()
		checked = 0
		problems = []

		for path in _custom_files():
			data = json.loads(path.read_text())
			for field in data.get("custom_fields") or []:
				fetch_from = field.get("fetch_from")
				if not fetch_from:
					continue
				where = f"{path.name} / {field['dt']}.{field['fieldname']}"
				parts = fetch_from.split(".")
				if len(parts) != 2:
					problems.append(f"{where}: {fetch_from!r} is not <link field>.<field>")
					continue
				source, target = parts

				if not frappe.db.exists("DocType", field["dt"]):
					continue
				link = frappe.get_meta(field["dt"]).get_field(source)
				if link is None and source not in shipped.get(field["dt"], set()):
					problems.append(f"{where}: no field {source!r} on {field['dt']}")
					continue
				if link is None:
					continue
				if link.fieldtype != "Link" or not link.options:
					problems.append(
						f"{where}: {source!r} is a {link.fieldtype}, so it has no document to fetch from"
					)
					continue

				linked = link.options
				if not frappe.db.exists("DocType", linked):
					continue
				known = {df.fieldname for df in frappe.get_meta(linked).fields}
				known |= shipped.get(linked, set()) | ALWAYS_PRESENT
				if target not in known:
					problems.append(f"{where}: {linked} has no field {target!r}")
				checked += 1

		self.assertTrue(checked, "no fetch_from definitions were checked at all")
		self.assertEqual(problems, [], "broken fetch_from:\n  " + "\n  ".join(problems))
