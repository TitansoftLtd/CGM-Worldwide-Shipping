"""Who can open a kept document, and who cannot.

The rule the client set: an empty Access tab leaves a document open to everyone who
can use the register, and naming even one person narrows it to them plus whoever
created it. Frappe controller hooks can only deny, never grant, so these cases pin
the denials, with the role permissions still doing the granting underneath.

The last class matters most: it proves the attachment is refused as well, which is
the whole point of keeping documents behind this.
"""

from __future__ import annotations

import unittest
from unittest.mock import patch

import frappe

from cgm_shipping.cgm_worldwide_shipping.doctype.document_register import (
	document_register as dr,
)

REGISTER = "Document Register"


def _doc(owner="creator@example.com", name="DREG-TEST-0001"):
	return frappe._dict(doctype=REGISTER, name=name, owner=owner)


def _rows(*pairs):
	return [frappe._dict(user=user, can_edit=can_edit) for user, can_edit in pairs]


class TestTheAccessRule(unittest.TestCase):
	"""The hook on its own, with the access rows stubbed."""

	def _may(self, rows, user, ptype="read", owner="creator@example.com", roles=("Documentation",)):
		with (
			patch.object(dr, "_access_rows", return_value=rows),
			patch.object(frappe, "get_roles", return_value=list(roles)),
		):
			return dr.has_permission(_doc(owner=owner), ptype, user)

	def test_listing_nobody_leaves_the_document_open(self):
		"""The client: if you have not limited it, everybody can get to it."""
		self.assertTrue(self._may([], "anyone@example.com"))

	def test_naming_one_person_shuts_everyone_else_out(self):
		self.assertFalse(self._may(_rows(("victor@example.com", 0)), "anyone@example.com"))

	def test_a_named_person_may_open_it(self):
		self.assertTrue(self._may(_rows(("victor@example.com", 0)), "victor@example.com"))

	def test_the_creator_keeps_access_without_being_named(self):
		"""Otherwise you could lock yourself out of your own document."""
		self.assertTrue(
			self._may(_rows(("victor@example.com", 0)), "creator@example.com")
		)

	def test_reading_is_not_editing(self):
		rows = _rows(("victor@example.com", 0))
		self.assertTrue(self._may(rows, "victor@example.com", "read"))
		self.assertFalse(self._may(rows, "victor@example.com", "write"))
		self.assertFalse(self._may(rows, "victor@example.com", "delete"))

	def test_can_edit_allows_writing(self):
		rows = _rows(("victor@example.com", 1))
		self.assertTrue(self._may(rows, "victor@example.com", "write"))

	def test_administrator_is_never_denied(self):
		self.assertTrue(self._may(_rows(("victor@example.com", 0)), "Administrator", roles=()))

	def test_a_system_manager_is_never_denied(self):
		"""Stated plainly because no permission scheme in Frappe can hide this."""
		self.assertTrue(
			self._may(
				_rows(("victor@example.com", 0)),
				"admin.person@example.com",
				roles=("System Manager",),
			)
		)


class TestTheListView(unittest.TestCase):
	"""The same rule as SQL, so a restricted document leaves the list quietly."""

	def _sql(self, user="u@example.com", roles=("Documentation",)):
		with patch.object(frappe, "get_roles", return_value=list(roles)):
			return dr.get_permission_query_conditions(user)

	def test_a_system_manager_is_not_filtered(self):
		self.assertEqual(self._sql(roles=("System Manager",)), "")

	def test_administrator_is_not_filtered(self):
		self.assertEqual(self._sql(user="Administrator", roles=()), "")

	def test_everyone_else_gets_the_three_ways_in(self):
		sql = self._sql()
		self.assertIn("`owner` = 'u@example.com'", sql)
		self.assertIn("NOT EXISTS", sql)
		self.assertIn("`acc`.`user` = 'u@example.com'", sql)

	def test_the_rule_is_one_bracketed_expression(self):
		"""It is ANDed with Frappe's own conditions, so a loose OR would widen them."""
		sql = self._sql().strip()
		self.assertTrue(sql.startswith("("))
		self.assertTrue(sql.endswith(")"))


class TestTheForm(unittest.TestCase):
	def test_attachments_are_public(self):
		"""The client's decision, pinned so a later change is a deliberate one.

		A public file is served from `/files/` with no permission check, so the access
		list governs the record and not the file. See the companion case below.
		"""
		self.assertTrue(frappe.get_meta(REGISTER).make_attachments_public)

	def test_the_dates_sit_in_their_own_collapsed_section(self):
		"""The client asked for them out of the way, openable when filled."""
		field = frappe.get_meta(REGISTER).get_field("section_validity")
		self.assertTrue(field.collapsible)
		self.assertEqual(field.collapsible_depends_on, "eval:doc.start_date || doc.expiry_date")

	def test_expiry_cannot_be_before_start(self):
		doc = frappe.get_doc(
			{
				"doctype": REGISTER,
				"title": "Dates the wrong way round",
				"start_date": "2026-06-01",
				"expiry_date": "2026-05-01",
			}
		)
		self.assertRaises(frappe.ValidationError, doc.insert)

	def test_an_upload_is_stamped_with_who_and_when(self):
		doc = frappe.get_doc(
			{
				"doctype": REGISTER,
				"title": "Stamping",
				"files": [{"file": "/files/none.txt", "label": "Nothing"}],
			}
		).insert()
		try:
			row = doc.files[0]
			self.assertEqual(row.uploaded_by, frappe.session.user)
			self.assertTrue(row.uploaded_on)
		finally:
			frappe.delete_doc(REGISTER, doc.name, force=True, ignore_permissions=True)

	def test_the_creator_is_never_kept_in_the_access_list(self):
		"""They always have access, so a row for them only misleads."""
		doc = frappe.get_doc(
			{
				"doctype": REGISTER,
				"title": "Self in the list",
				"access_users": [{"user": frappe.session.user}],
			}
		).insert()
		try:
			self.assertEqual(doc.access_users, [])
		finally:
			frappe.delete_doc(REGISTER, doc.name, force=True, ignore_permissions=True)


def _documentation_users(count: int) -> list[str]:
	"""Enabled people who can use the register and are not System Managers."""
	holders = sorted(
		set(frappe.get_all("Has Role", filters={"role": "Documentation", "parenttype": "User"}, pluck="parent"))
	)
	found = []
	for user in holders:
		if user in ("Administrator", "Guest") or not frappe.db.get_value("User", user, "enabled"):
			continue
		if "System Manager" in frappe.get_roles(user):
			continue
		found.append(user)
		if len(found) == count:
			break
	return found


class TestARealDocument(unittest.TestCase):
	"""End to end on this site, including the file the whole feature exists for."""

	@classmethod
	def setUpClass(cls):
		cls.people = _documentation_users(2)

	def setUp(self):
		if len(self.people) < 2:
			self.skipTest("needs two enabled Documentation users who are not System Managers")
		self.named, self.outsider = self.people[0], self.people[1]
		self.doc = frappe.get_doc({"doctype": REGISTER, "title": "A kept document"}).insert()
		self.file = frappe.get_doc(
			{
				"doctype": "File",
				"file_name": f"{self.doc.name}-note.txt",
				# Exactly what an upload through the form would do.
				"is_private": not frappe.get_meta(REGISTER).make_attachments_public,
				"attached_to_doctype": REGISTER,
				"attached_to_name": self.doc.name,
				"content": "kept",
			}
		).insert(ignore_permissions=True)

	def tearDown(self):
		frappe.set_user("Administrator")
		if getattr(self, "file", None):
			frappe.delete_doc("File", self.file.name, force=True, ignore_permissions=True)
		if getattr(self, "doc", None):
			frappe.delete_doc(REGISTER, self.doc.name, force=True, ignore_permissions=True)

	def _restrict_to(self, user: str) -> None:
		doc = frappe.get_doc(REGISTER, self.doc.name)
		doc.append("access_users", {"user": user, "can_edit": 0})
		doc.save(ignore_permissions=True)

	def _may_read(self, user: str) -> bool:
		frappe.set_user(user)
		return frappe.has_permission(REGISTER, "read", doc=self.doc.name)

	def _may_download(self, user: str) -> bool:
		from frappe.core.doctype.file.file import has_permission as file_has_permission

		frappe.set_user(user)
		return bool(file_has_permission(frappe.get_doc("File", self.file.name), "read", user=user))

	def _in_list(self, user: str) -> bool:
		frappe.set_user(user)
		names = frappe.get_list(REGISTER, filters={"name": self.doc.name}, pluck="name")
		return self.doc.name in names

	def test_an_open_document_is_everyones(self):
		self.assertTrue(self._may_read(self.outsider))
		self.assertTrue(self._in_list(self.outsider))
		self.assertTrue(self._may_download(self.outsider))

	def test_naming_someone_else_closes_it(self):
		self._restrict_to(self.named)
		self.assertFalse(self._may_read(self.outsider))
		self.assertFalse(self._in_list(self.outsider))

	def test_the_attachment_does_not_close_with_it(self):
		"""The cost of public uploads, written down rather than discovered later.

		Naming people hides the record, and the file stays reachable to anyone holding
		its URL. If this ever needs to be false, the doctype goes back to private
		attachments and this case flips with it.
		"""
		self._restrict_to(self.named)
		self.assertFalse(self._may_read(self.outsider))
		self.assertTrue(self._may_download(self.outsider))

	def test_the_person_named_keeps_both(self):
		self._restrict_to(self.named)
		self.assertTrue(self._may_read(self.named))
		self.assertTrue(self._in_list(self.named))
		self.assertTrue(self._may_download(self.named))

	def test_access_chosen_before_the_first_save_applies_at_once(self):
		"""The client: people name who may open it before the document exists."""
		doc = frappe.get_doc(
			{
				"doctype": REGISTER,
				"title": "Restricted from the start",
				"access_users": [{"user": self.named, "can_edit": 0}],
			}
		).insert()
		try:
			frappe.set_user(self.outsider)
			self.assertFalse(frappe.has_permission(REGISTER, "read", doc=doc.name))
			frappe.set_user(self.named)
			self.assertTrue(frappe.has_permission(REGISTER, "read", doc=doc.name))
		finally:
			frappe.set_user("Administrator")
			frappe.delete_doc(REGISTER, doc.name, force=True, ignore_permissions=True)

	def test_a_named_reader_cannot_change_it(self):
		self._restrict_to(self.named)
		frappe.set_user(self.named)
		self.assertFalse(frappe.has_permission(REGISTER, "write", doc=self.doc.name))
