# Copyright (c) 2026, CGM Worldwide Shipping and contributors
# For license information, please see license.txt

"""A place to keep documents, open by default and narrowed by naming users.

Access rule: no users on the Access tab means anyone with the role can open the
record. Name even one user and only they, plus whoever created it, can. Frappe
controller hooks can only deny, never grant, which is exactly that shape.

These rules cover the record, not its files. Uploads are public by the client's
decision, so they are served from `/files/` with no permission check at all: the
access list hides the record, and anyone holding a file's URL still has the file.
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.model.document import Document
from frappe.utils import getdate, now

ACCESS_CHILD = "Document Register Access"

#: Rights an access row has to tick "Can Edit" to hold.
WRITE_RIGHTS = ("write", "create", "delete", "submit", "cancel", "amend")


class DocumentRegister(Document):
	def validate(self):
		self._stamp_uploads()
		self._check_dates()
		self._tidy_access()

	def _stamp_uploads(self) -> None:
		for row in self.files or []:
			if not row.uploaded_by:
				row.uploaded_by = frappe.session.user
			if not row.uploaded_on:
				row.uploaded_on = now()

	def _check_dates(self) -> None:
		if self.start_date and self.expiry_date and getdate(self.expiry_date) < getdate(self.start_date):
			frappe.throw(_("Expires cannot be before Starts."))

	def _tidy_access(self) -> None:
		"""Drop duplicates and the creator, who keeps access either way."""
		seen: set[str] = set()
		kept = []
		for row in self.access_users or []:
			if not row.user or row.user in seen or row.user == self.owner:
				continue
			seen.add(row.user)
			kept.append(row)

		if len(kept) != len(self.access_users or []):
			self.access_users = kept
			for idx, row in enumerate(self.access_users, start=1):
				row.idx = idx

	@property
	def is_restricted(self) -> bool:
		return bool(_access_rows(self.name))


def _access_rows(name: str | None) -> list[frappe._dict]:
	if not name:
		return []
	return frappe.get_all(
		ACCESS_CHILD,
		filters={"parent": name, "parenttype": "Document Register"},
		fields=["user", "can_edit"],
	)


def _is_manager(user: str) -> bool:
	return "System Manager" in frappe.get_roles(user)


def has_permission(doc, ptype=None, user=None, debug=False) -> bool:
	"""Deny a named-users record to anyone it does not name."""
	user = user or frappe.session.user
	if user == "Administrator":
		return True

	rows = _access_rows(getattr(doc, "name", None))
	if not rows:
		# Nobody named, so the role permissions decide on their own.
		return True

	if doc.owner == user or _is_manager(user):
		return True

	row = next((r for r in rows if r.user == user), None)
	if not row:
		return False

	return not (ptype in WRITE_RIGHTS and not row.can_edit)


def get_permission_query_conditions(user: str | None = None) -> str:
	"""The same rule as SQL, so restricted records leave the list rather than error."""
	user = user or frappe.session.user
	if user == "Administrator" or _is_manager(user):
		return ""

	quoted = frappe.db.escape(user)
	named = """SELECT 1 FROM `tabDocument Register Access` `acc`
		WHERE `acc`.`parent` = `tabDocument Register`.`name`
		AND `acc`.`parenttype` = 'Document Register'"""

	return f"""(
		`tabDocument Register`.`owner` = {quoted}
		OR NOT EXISTS ({named})
		OR EXISTS ({named} AND `acc`.`user` = {quoted})
	)"""


# ============================================================
# The Access tab. Each call writes straight away, so there is no half-set
# sharing waiting on a form save.


def _managed_doc(name: str) -> DocumentRegister:
	doc = frappe.get_doc("Document Register", name)
	if doc.owner != frappe.session.user and not _is_manager(frappe.session.user):
		frappe.throw(_("Only {0} can change who may open this document.").format(doc.owner))
	return doc


@frappe.whitelist()
def get_access_users(name: str) -> list[dict]:
	frappe.has_permission("Document Register", "read", doc=name, throw=True)

	rows = _access_rows(name)
	if not rows:
		return []

	users = {
		u.name: u
		for u in frappe.get_all(
			"User",
			filters={"name": ["in", [r.user for r in rows]]},
			fields=["name", "full_name", "email", "enabled"],
		)
	}
	listed = []
	for row in rows:
		user = users.get(row.user) or frappe._dict(full_name=row.user, email=row.user, enabled=1)
		listed.append(
			{
				"name": row.user,
				"full_name": user.full_name or row.user,
				"email": user.email or row.user,
				"enabled": user.enabled,
				"can_edit": row.can_edit,
			}
		)
	return listed


@frappe.whitelist()
def add_access_user(name: str, user: str, can_edit: int | str = 0) -> None:
	doc = _managed_doc(name)
	if user == doc.owner:
		frappe.throw(_("{0} created this document and can always open it.").format(user))
	if any(row.user == user for row in doc.access_users or []):
		frappe.throw(_("{0} is already listed.").format(user))
	if not frappe.db.get_value("User", user, "enabled"):
		frappe.throw(_("{0} is not an enabled user.").format(user))

	doc.append("access_users", {"user": user, "can_edit": frappe.utils.cint(can_edit)})
	doc.save()


@frappe.whitelist()
def remove_access_user(name: str, user: str) -> None:
	doc = _managed_doc(name)
	doc.access_users = [row for row in doc.access_users or [] if row.user != user]
	for idx, row in enumerate(doc.access_users, start=1):
		row.idx = idx
	doc.save()


@frappe.whitelist()
def set_can_edit(name: str, user: str, can_edit: int | str) -> None:
	doc = _managed_doc(name)
	for row in doc.access_users or []:
		if row.user == user:
			row.can_edit = frappe.utils.cint(can_edit)
			break
	else:
		frappe.throw(_("{0} is not listed.").format(user))
	doc.save()
