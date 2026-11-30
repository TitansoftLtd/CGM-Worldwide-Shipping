# Copyright (c) 2026, Titansoft Limited and contributors
"""Judge a leave application on the balance as it stood, not on the order it was approved in.

ERPNext asks: how much had accrued by the start date, minus everything taken anywhere
in the allocation period. That counts leave dated *after* this application against a
balance that has not yet been credited with the accruals funding it, so the same two
applications pass or fail depending only on which is approved first. Supervisors here
approve in batches, so the later one often goes first.

This walks the ledger in date order instead and asks the question that matters: does
taking these days drive the balance below zero at any point? If it never does, the
leave is affordable and the refusal was an artefact. If it does, the refusal stands.

Strictly tighter than allowing a negative balance, which is what this exists to avoid:
a genuine overdraft is still refused, on the same message, at the same moment.
"""

from __future__ import annotations

import frappe
from frappe.utils import cint, flt, getdate
from hrms.hr.doctype.leave_application.leave_application import LeaveApplication

LEDGER = "Leave Ledger Entry"
ALLOCATION = "Leave Allocation"


class CGMLeaveApplication(LeaveApplication):
	def show_insufficient_balance_message(self, leave_balance_for_consumption: float) -> None:
		if balance_stays_positive(self):
			return
		super().show_insufficient_balance_message(leave_balance_for_consumption)


def _precision() -> int:
	return cint(frappe.db.get_single_value("System Settings", "float_precision")) or 2


def allocation_covering(doc) -> dict | None:
	"""The one submitted allocation holding both ends of this application.

	None when the dates span two allocations or sit outside any: ERPNext says itself
	that it cannot give a real balance across allocations, so its answer stands.
	"""
	rows = frappe.get_all(
		ALLOCATION,
		filters={
			"employee": doc.employee,
			"leave_type": doc.leave_type,
			"docstatus": 1,
			"from_date": ["<=", doc.from_date],
			"to_date": [">=", doc.to_date],
		},
		fields=["name", "from_date", "to_date"],
		limit=2,
	)
	return rows[0] if len(rows) == 1 else None


def ledger_movements(doc, allocation: dict) -> list[tuple]:
	"""Every credit and debit inside the allocation, as (date, leaves).

	This application's own entries are left out so an amendment is not counted twice.
	"""
	rows = frappe.get_all(
		LEDGER,
		filters={
			"employee": doc.employee,
			"leave_type": doc.leave_type,
			"docstatus": 1,
			"from_date": ["between", [allocation["from_date"], allocation["to_date"]]],
		},
		fields=["from_date", "leaves", "transaction_name"],
	)
	return [
		(getdate(row.from_date), flt(row.leaves))
		for row in rows
		if row.transaction_name != doc.name
	]


def balance_stays_positive(doc) -> bool:
	"""True when these days never take the running balance below zero."""
	if not (doc.employee and doc.leave_type and doc.from_date and doc.to_date):
		return False

	allocation = allocation_covering(doc)
	if not allocation:
		return False

	movements = ledger_movements(doc, allocation)
	movements.append((getdate(doc.from_date), -flt(doc.total_leave_days)))
	# A debit settles against the balance standing at the start of that day, so a
	# credit landing the same day is applied first.
	movements.sort(key=lambda row: (row[0], row[1] < 0))

	precision = _precision()
	balance = 0.0
	for _date, leaves in movements:
		balance = flt(balance + leaves, precision)
		if balance < 0:
			return False
	return True
