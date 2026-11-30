"""Approving leave out of date order must not change whether it is affordable.

The case these are built from is real. Hilda Cheruiyot applied for 2 days on
2026-09-28 with 2.75 days standing. Her October leave was approved first, because
the director approves in batches, and ERPNext then measured September against
October's consumption and refused it: 8.75 accrued by 28 September, minus 8.00 taken
across the whole period, leaves 0.75.

The rule here is the one the client stated, and it is tighter than allowing a
negative balance: walk the ledger in date order and allow the leave only if the
running balance never goes below zero.
"""

from __future__ import annotations

import unittest
from unittest.mock import patch

import frappe
from frappe.utils import getdate

from cgm_shipping.cgm_worldwide_shipping.overrides import leave_application as la

#: HR-LAL-2026-00149 exactly as production holds it: 7 carried forward, then 1.75
#: earned at each month end, less the leave already approved.
HILDA_LEDGER = (
	("2026-08-01", 7.00),  # carried forward
	("2026-08-01", 0.00),  # new leaves allocated
	("2026-08-14", -6.00),  # HR-LAP-2026-00001-1
	("2026-08-31", 1.75),
	("2026-09-30", 1.75),
	("2026-10-08", -2.00),  # HR-LAP-2026-00046, approved before September's
	("2026-10-31", 1.75),
	("2026-11-30", 1.75),
)

ALLOCATION = {"name": "HR-LAL-2026-00149", "from_date": "2026-08-01", "to_date": "2026-12-31"}


def _movements(rows):
	return [(getdate(date), leaves) for date, leaves in rows]


def _application(days, from_date="2026-09-28", to_date="2026-09-29"):
	return frappe._dict(
		name="HR-LAP-2026-00040",
		employee="CGMWS/029",
		leave_type="Annual Leave",
		from_date=from_date,
		to_date=to_date,
		total_leave_days=days,
	)


def _decide(days, ledger=HILDA_LEDGER, allocation=ALLOCATION, **kwargs):
	with (
		patch.object(la, "allocation_covering", return_value=allocation),
		patch.object(la, "ledger_movements", return_value=_movements(ledger)),
		patch.object(la, "_precision", return_value=2),
	):
		return la.balance_stays_positive(_application(days, **kwargs))


class TestTheRunningBalance(unittest.TestCase):
	def test_the_september_application_is_allowed(self):
		"""2.75 stood on the day, 2.00 was asked for, and it never dips below zero."""
		self.assertTrue(_decide(2.0))

	def test_the_order_of_approval_changes_nothing(self):
		"""Same answer whether October was decided first or not at all."""
		without_october = tuple(row for row in HILDA_LEDGER if row[0] != "2026-10-08")
		self.assertTrue(_decide(2.0, ledger=without_october))
		self.assertTrue(_decide(2.0))

	def test_a_genuine_overdraft_is_still_refused(self):
		"""The whole point of not allowing a negative balance."""
		self.assertFalse(_decide(5.0))

	def test_it_is_refused_when_it_dips_by_a_quarter_day(self):
		"""2.75 standing, 3.00 asked for. No tolerance for going under."""
		self.assertFalse(_decide(3.0))

	def test_it_is_refused_when_the_dip_comes_later(self):
		"""Affordable on the day, and it would strand the October leave already approved.

		2.75 on 28 September takes her to exactly zero, then +1.75 earned on the 30th
		and -2.00 taken on 8 October puts her at -0.25. ERPNext would not catch this.
		"""
		self.assertFalse(_decide(2.75))

	def test_spending_to_exactly_zero_is_allowed(self):
		"""Nothing is left, but nothing is owed either."""
		self.assertTrue(_decide(2.0, ledger=(("2026-08-01", 2.0),)))

	def test_a_credit_landing_the_same_day_is_counted_first(self):
		"""Leave starting the day leave is earned is funded by it."""
		ledger = (("2026-09-30", 1.75),)
		self.assertTrue(_decide(1.0, ledger=ledger, from_date="2026-09-30", to_date="2026-09-30"))

	def test_an_application_spanning_allocations_is_left_to_erpnext(self):
		"""ERPNext says itself it cannot give a real balance across allocations."""
		self.assertFalse(_decide(2.0, allocation=None))

	def test_an_incomplete_application_is_left_to_erpnext(self):
		doc = frappe._dict(employee=None, leave_type="Annual Leave", from_date=None, to_date=None)
		self.assertFalse(la.balance_stays_positive(doc))


class TestTheOverrideIsWiredUp(unittest.TestCase):
	def test_leave_application_uses_the_cgm_class(self):
		from frappe.model.document import get_controller

		self.assertTrue(issubclass(get_controller("Leave Application"), la.CGMLeaveApplication))

	def test_it_only_suppresses_a_refusal_it_disagrees_with(self):
		"""A real overdraft still reaches ERPNext's own throw, with its own message."""
		doc = la.CGMLeaveApplication.__new__(la.CGMLeaveApplication)
		calls = []

		with (
			patch.object(la, "balance_stays_positive", return_value=False),
			patch.object(
				la.LeaveApplication,
				"show_insufficient_balance_message",
				lambda self, balance: calls.append(balance),
			),
		):
			doc.show_insufficient_balance_message(0.75)
		self.assertEqual(calls, [0.75])

		with (
			patch.object(la, "balance_stays_positive", return_value=True),
			patch.object(
				la.LeaveApplication,
				"show_insufficient_balance_message",
				lambda self, balance: calls.append(balance),
			),
		):
			doc.show_insufficient_balance_message(0.75)
		self.assertEqual(calls, [0.75], "the refusal should have been suppressed")
