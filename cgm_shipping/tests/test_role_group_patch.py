"""A role the site has not created must not stop migrate.

align_access_with_job_matrix adds Senior Supervisor to the Settings operations
group. Staging has no such role, so link validation threw inside settings.save()
and took the whole migrate down with it:

    LinkValidationError: Could not find Row #4: Role: Senior Supervisor

Every other step in that patch already skips a role the site does not have
(the permission rules, the role profiles, the desktop icons). set_role_groups was
the one that did not, so it is the one that broke the deploy.
"""

import unittest
from unittest.mock import patch

import frappe

from cgm_shipping.patches import align_access_with_job_matrix as job_matrix


class _Meta:
	def __init__(self, fields):
		self._fields = set(fields)

	def has_field(self, name):
		return name in self._fields


class _Settings:
	def __init__(self, fields):
		self._fields = {k: [frappe._dict(r) for r in v] for k, v in fields.items()}
		self.saved = False
		self.flags = frappe._dict()

	@property
	def meta(self):
		return _Meta(self._fields)

	def get(self, field):
		return self._fields.get(field, [])

	def append(self, field, row):
		self._fields.setdefault(field, []).append(frappe._dict(row))

	def set(self, field, rows):
		self._fields[field] = list(rows)

	def save(self):
		self.saved = True


def _run(fields, roles_on_site):
	"""Run set_role_groups against a stub Single, with only `roles_on_site` existing."""
	settings = _Settings(fields)
	log = []

	def exists(doctype, name=None, *args, **kwargs):
		if doctype == "Role":
			return name in roles_on_site
		return True

	with (
		patch.object(job_matrix.frappe, "get_single", return_value=settings),
		patch.object(frappe.db, "exists", side_effect=exists),
	):
		job_matrix.set_role_groups(log)
	return settings, log


class TestSetRoleGroups(unittest.TestCase):
	def test_a_role_the_site_does_not_have_is_skipped(self):
		"""The reported failure: no save is attempted, so migrate survives."""
		settings, log = _run(
			{"custom_documentation_roles": [], "custom_operations_roles": []},
			roles_on_site=set(),
		)
		self.assertFalse(settings.saved, "it saved a row naming a role that does not exist")
		self.assertEqual(settings.get("custom_operations_roles"), [])
		self.assertTrue(any("not on this site" in line for line in log), log)

	def test_the_role_is_added_where_the_site_has_it(self):
		settings, _log = _run(
			{"custom_documentation_roles": [], "custom_operations_roles": []},
			roles_on_site={"Senior Supervisor"},
		)
		self.assertTrue(settings.saved)
		self.assertEqual(
			[row.role for row in settings.get("custom_operations_roles")],
			["Senior Supervisor"],
		)

	def test_nothing_is_saved_when_the_groups_already_match(self):
		settings, _log = _run(
			{
				"custom_documentation_roles": [],
				"custom_operations_roles": [{"role": "Senior Supervisor"}],
			},
			roles_on_site={"Senior Supervisor"},
		)
		self.assertFalse(settings.saved)

	def test_hr_user_still_leaves_the_documentation_group(self):
		settings, _log = _run(
			{
				"custom_documentation_roles": [{"role": "HR User"}, {"role": "Documentation"}],
				"custom_operations_roles": [],
			},
			roles_on_site={"HR User", "Documentation"},
		)
		self.assertTrue(settings.saved)
		self.assertEqual(
			[row.role for row in settings.get("custom_documentation_roles")], ["Documentation"]
		)

	def test_a_row_naming_a_deleted_role_is_dropped_rather_than_blocking_the_save(self):
		"""One stale row would otherwise fail link validation for every later save."""
		settings, log = _run(
			{
				"custom_documentation_roles": [{"role": "HR User"}, {"role": "Documentation"}],
				"custom_operations_roles": [{"role": "Gone Role"}],
			},
			roles_on_site={"HR User", "Documentation"},
		)
		self.assertTrue(settings.saved)
		self.assertEqual([row.role for row in settings.get("custom_operations_roles")], [])
		self.assertTrue(any("no longer has" in line for line in log), log)
