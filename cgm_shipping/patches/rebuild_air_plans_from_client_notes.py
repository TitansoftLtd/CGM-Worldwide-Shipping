"""Rebuild the Air Import and Air Export plans from the client's walk-through.

What changed: the client's own steps (IDF approved, COC inspection, the client's
airwaybill, manifest, draft entry, ground-handling hand-off, clearance verification)
are gone because they happen outside the system. IDF, permits and the Finance steps
that pay them can be marked Not Needed. Step 1 of Air Import needs an approver.
Air Export is the shorter plan from the summary (final airwaybill, freight invoice,
delivery note, arrival).

Templates are seeded once and never overwritten, so this rewrites the two templates
from the seed, then brings live shipments along: matching steps keep their work and
are renumbered, steps the plan no longer has are removed unless already Completed
(those are kept as history, taken out of the numbering), and new steps are added.

Idempotent. One-time - retire per docs/guides/patches.md once staging and production
Patch Log show it.
"""

import frappe

TEMPLATE = "CGM Task Template"
PLANS = {
	"Air Import Workflow": ("air_import_tasks", "AIR_IMPORT_GATES"),
	"Air Export Workflow": ("air_export_tasks", "AIR_EXPORT_GATES"),
}
#: Steps that stay but are worded differently now.
RENAMED = {
	"Air Export Workflow": {
		"Book and pay freight and handling charges": "Finance pays freight charges",
		"Weigh package and confirm dimensions": "Weigh package and confirm actual weight",
		"Confirm arrival at destination airport": "Confirm shipment arrival",
	},
}
STAMPS = (
	("task_role", "custom_task_role"),
	("payment_kind", "custom_payment_kind"),
	("permit_stage", "custom_permit_stage"),
	("requires_finance_action", "custom_requires_finance_action"),
	("requires_document_upload", "custom_requires_document_upload"),
	("requires_permit_action", "custom_requires_permit_action"),
	("is_auto_completable", "custom_is_auto_completable"),
	("can_be_not_needed", "custom_can_be_not_needed"),
	("requires_approval", "custom_requires_approval"),
	("confirmed_from_shipment", "custom_confirmed_from_shipment"),
	("required_document_types", "custom_required_document_types"),
)


def execute():
	if not frappe.db.exists("DocType", TEMPLATE):
		return
	from cgm_shipping.cgm_worldwide_shipping.customizations import task_template_seed_data as seed
	from cgm_shipping.cgm_worldwide_shipping.customizations.documents import (
		ensure_document_types,
	)

	ensure_document_types()
	for name, (rows_fn, gates_name) in PLANS.items():
		rows = getattr(seed, rows_fn)()
		gates = getattr(seed, gates_name)
		if frappe.db.exists(TEMPLATE, name):
			_rewrite_template(name, rows, gates, seed)
		_carry_live_projects(name, rows)


def _rewrite_template(name: str, rows: list[dict], gates: list[dict], seed) -> None:
	template = frappe.get_doc(TEMPLATE, name)
	template.set("tasks", [])
	for row in rows:
		template.append(
			"tasks", {**row, "department_role": seed.resolve_department(row["department_role"])}
		)
	subjects = {r["sequence_no"]: r["subject"] for r in rows}
	template.set("gates", [])
	for gate in gates:
		template.append(
			"gates", {**gate, "task_subject": subjects.get(gate["min_completed_task_seq"], "")}
		)
	template.flags.ignore_links = True
	template.save(ignore_permissions=True)
	print(f"{name}: rebuilt with {len(rows)} steps and {len(gates)} gates")


def _carry_live_projects(flow: str, rows: list[dict]) -> None:
	wanted = {r["subject"]: r for r in rows}
	renamed = RENAMED.get(flow, {})
	projects = frappe.get_all(
		"Task", filters={"custom_task_flow_key": flow}, pluck="project", distinct=True
	)
	for project in projects:
		if project:
			_carry_project(flow, project, rows, wanted, renamed)


def _carry_project(flow, project, rows, wanted, renamed) -> None:
	from cgm_shipping.cgm_worldwide_shipping.task_engine import (
		_create_single_task,
		_get_company_abbr,
	)

	tasks = frappe.get_all(
		"Task",
		filters={"project": project, "custom_task_flow_key": flow},
		fields=["name", "subject", "status", "custom_sequence_no"],
		order_by="custom_sequence_no asc",
	)
	by_subject: dict[str, dict] = {}
	for task in tasks:
		subject = renamed.get((task.subject or "").strip(), (task.subject or "").strip())
		if subject in wanted and subject not in by_subject:
			by_subject[subject] = task
			if subject != task.subject:
				frappe.db.set_value("Task", task.name, "subject", subject, update_modified=False)
		elif task.status == "Completed":
			# Done work stays as history, outside the numbering.
			frappe.db.set_value("Task", task.name, "custom_sequence_no", 0, update_modified=False)
		else:
			frappe.delete_doc("Task", task.name, force=True, ignore_permissions=True)

	doc = frappe.get_doc("Project", project)
	frappe.flags.cgm_skip_task_project_sync = True
	try:
		created: dict[int, str] = {}
		for row in rows:
			if row["subject"] in by_subject:
				created[row["sequence_no"]] = by_subject[row["subject"]].name
		for row in rows:
			seq = row["sequence_no"]
			existing = by_subject.get(row["subject"])
			if existing:
				_restamp(existing, row)
				_set_dependencies(existing.name, row, created)
			else:
				created[seq] = _create_single_task(
					item=row,
					project=doc,
					template_name=flow,
					company_abbr=_get_company_abbr(doc.company),
					created_map=created,
				)
	finally:
		frappe.flags.cgm_skip_task_project_sync = False
	print(f"{project}: {flow} now {len(rows)} steps")


def _restamp(existing, row: dict) -> None:
	values = {"custom_sequence_no": row["sequence_no"]}
	if existing.status not in ("Completed", "Cancelled"):
		for src, dst in STAMPS:
			if frappe.get_meta("Task").has_field(dst):
				values[dst] = row.get(src) or (0 if isinstance(row.get(src), int) else "")
	frappe.db.set_value("Task", existing.name, values, update_modified=False)


def _set_dependencies(task_name: str, row: dict, created: dict) -> None:
	wanted = [
		created[int(s)]
		for s in str(row.get("depends_on_sequences") or "").split(",")
		if s.strip().isdigit() and int(s) in created
	]
	frappe.db.delete("Task Depends On", {"parent": task_name, "parenttype": "Task"})
	for idx, dep in enumerate(wanted, start=1):
		frappe.get_doc(
			{
				"doctype": "Task Depends On",
				"parent": task_name,
				"parenttype": "Task",
				"parentfield": "depends_on",
				"idx": idx,
				"task": dep,
			}
		).db_insert()
	frappe.db.set_value(
		"Task",
		task_name,
		"depends_on_tasks",
		"".join(f"{d}," for d in wanted),
		update_modified=False,
	)
