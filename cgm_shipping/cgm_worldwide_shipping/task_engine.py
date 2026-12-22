from __future__ import annotations

import frappe
from frappe import _

from cgm_shipping.cgm_worldwide_shipping.customizations.task_template_registry import (
	normalize_template_name,
)
from cgm_shipping.cgm_worldwide_shipping.customizations.template_required_documents import (
	document_type_names_from_template_row as _required_document_type_names,
	serialize_required_document_types as _serialize_required_document_types,
)


def create_project_tasks(project_name: str) -> list[str]:
	"""
	Create tasks for a project based on its shipment type's linked CGM Task Template.
	Returns list of created task names. Called once when a Project is created.
	"""
	project = frappe.get_doc("Project", project_name)
	shipment_type_name = project.get("custom_shipment_type")

	if not shipment_type_name:
		frappe.logger("task_engine").info(
			f"Project {project_name} has no shipment type. No tasks created."
		)
		return []

	from cgm_shipping.cgm_worldwide_shipping.customizations.shipment import get_project_cargo_type

	template_name = _resolve_template(shipment_type_name, get_project_cargo_type(project))

	if not template_name:
		# A log line alone made this invisible: the project simply had no tasks and
		# nobody knew why. Tell the user, since it is fixed by configuration.
		frappe.logger("task_engine").info(
			f"No task template for shipment type {shipment_type_name}. No tasks created."
		)
		frappe.msgprint(
			_("No task plan was created: Shipment Type {0} has no Task Template linked.").format(
				frappe.bold(shipment_type_name)
			),
			title=_("No Task Template"),
			indicator="orange",
		)
		return []

	if frappe.db.exists(
		"Task",
		{"project": project_name, "custom_task_flow_key": ["!=", ""]},
	):
		frappe.logger("task_engine").info(
			f"Project {project_name} already has workflow tasks. Skipping creation."
		)
		return []

	created = _create_from_template(template_name, project, shipment_type_name)
	_run_post_create_automation(project_name, template_name)
	return created


def _resolve_template(shipment_type_name: str, cargo_type: str | None = None) -> str | None:
	"""
	Find the CGM Task Template for a shipment type.
	Priority:
	1. Task Template by Cargo Type row matching the project's cargo type
	2. task_template Link field on Shipment Type
	3. Legacy task_flow_key mapping
	4. None — no tasks created, no error

	Uses shipment.py helpers so missing optional columns never break Start Shipment.
	"""
	from cgm_shipping.cgm_worldwide_shipping.customizations.shipment import (
		get_task_flow_key_for_shipment_type,
		get_task_template_for_shipment_type,
	)
	from cgm_shipping.cgm_worldwide_shipping.customizations.task_template_registry import (
		LEGACY_FLOW_KEY_TO_TEMPLATE,
	)

	template = get_task_template_for_shipment_type(shipment_type_name, cargo_type)
	if template:
		return template

	flow_key = get_task_flow_key_for_shipment_type(shipment_type_name)
	if flow_key:
		mapped = LEGACY_FLOW_KEY_TO_TEMPLATE.get(str(flow_key).strip())
		if mapped and frappe.db.exists("CGM Task Template", mapped):
			return mapped

	return None


def _create_from_template(
	template_name: str,
	project,
	shipment_type_name: str,
) -> list[str]:
	"""Load CGM Task Template (including extended parent if set), create Task records."""
	if not frappe.db.exists("CGM Task Template", template_name):
		frappe.logger("task_engine").warning(
			f"Task template {template_name} not found. No tasks created for {project.name}."
		)
		return []

	template = frappe.get_doc("CGM Task Template", template_name)

	if not template.is_active:
		frappe.logger("task_engine").warning(
			f"Task template {template_name} is inactive. No tasks created for {project.name}."
		)
		return []

	all_items = _collect_items(template)

	if not all_items:
		return []

	company_abbr = _get_company_abbr(project.company)
	created: dict[int, str] = {}

	frappe.flags.cgm_skip_task_project_sync = True
	try:
		for item in sorted(all_items, key=lambda x: x["sequence_no"]):
			task_name = _create_single_task(
				item=item,
				project=project,
				template_name=template_name,
				company_abbr=company_abbr,
				created_map=created,
			)
			created[item["sequence_no"]] = task_name
	finally:
		frappe.flags.cgm_skip_task_project_sync = False

	return list(created.values())


def _collect_items(template, _visited: set | None = None) -> list[dict]:
	"""Recursively collect task items following extends_template."""
	if _visited is None:
		_visited = set()

	if template.name in _visited:
		frappe.logger("task_engine").warning(
			f"Circular extends_template detected at {template.name}. Breaking cycle."
		)
		return []

	_visited.add(template.name)
	items: list[dict] = []

	if template.extends_template:
		parent = frappe.get_doc("CGM Task Template", template.extends_template)
		items.extend(_collect_items(parent, _visited))

	max_parent_seq = max((i["sequence_no"] for i in items), default=0)

	for row in template.tasks:
		doc_names = _required_document_type_names(row)
		items.append(
			{
				"sequence_no": int(row.sequence_no or 0) + max_parent_seq,
				"subject": row.subject,
				"department_role": row.department_role,
				"description": row.description or "",
				"depends_on_sequences": row.depends_on_sequences or "",
				"task_role": (row.get("task_role") or "Standard").strip() or "Standard",
				"payment_kind": (row.get("payment_kind") or "").strip(),
				"permit_stage": (row.get("permit_stage") or "").strip(),
				"container_step": (row.get("container_step") or "").strip(),
				"requires_finance_action": bool(row.requires_finance_action),
				"requires_document_upload": bool(row.requires_document_upload),
				"requires_permit_action": bool(row.requires_permit_action),
				"is_auto_completable": bool(row.is_auto_completable),
				"completion_condition": row.completion_condition or "",
				"completes_on_intake": bool(row.get("completes_on_intake")),
				"can_be_not_needed": bool(row.get("can_be_not_needed")),
				"requires_approval": bool(row.get("requires_approval")),
				"confirmed_from_shipment": bool(row.get("confirmed_from_shipment")),
				"required_document_type_names": doc_names,
				"required_document_types": _serialize_required_document_types(doc_names),
			}
		)

	return items


def _create_single_task(
	item: dict,
	project,
	template_name: str,
	company_abbr: str,
	created_map: dict,
) -> str:

	from cgm_shipping.cgm_worldwide_shipping.customizations.permissions import (
		normalize_department_stem,
	)

	# The template names a Department; each shipment's tasks use its own company's.
	dept_stem = normalize_department_stem(item.get("department_role"))
	department = f"{dept_stem} - {company_abbr}" if company_abbr else dept_stem

	payload = {
		"doctype": "Task",
		"subject": item["subject"],
		"project": project.name,
		"description": item.get("description") or "",
		"department": department,
		"company": project.company,
		"status": "Open",
		"priority": "Low",
		"custom_task_flow_key": template_name,
		"custom_sequence_no": item["sequence_no"],
	}
	# Template-driven behaviour (finance / permits / documents) — see task_behaviour.py.
	meta = frappe.get_meta("Task")
	if meta.has_field("custom_task_role"):
		payload["custom_task_role"] = item.get("task_role") or "Standard"
	if meta.has_field("custom_payment_kind") and item.get("payment_kind"):
		payload["custom_payment_kind"] = item["payment_kind"]
	if meta.has_field("custom_permit_stage") and item.get("permit_stage"):
		payload["custom_permit_stage"] = item["permit_stage"]
	if meta.has_field("custom_container_step") and item.get("container_step"):
		payload["custom_container_step"] = item["container_step"]
	for src, dst in (
		("requires_finance_action", "custom_requires_finance_action"),
		("requires_document_upload", "custom_requires_document_upload"),
		("requires_permit_action", "custom_requires_permit_action"),
		("is_auto_completable", "custom_is_auto_completable"),
	):
		if meta.has_field(dst):
			payload[dst] = 1 if item.get(src) else 0
	for src, dst in (
		("can_be_not_needed", "custom_can_be_not_needed"),
		("requires_approval", "custom_requires_approval"),
		("confirmed_from_shipment", "custom_confirmed_from_shipment"),
	):
		if meta.has_field(dst):
			payload[dst] = 1 if item.get(src) else 0
	if meta.has_field("custom_required_document_types") and item.get("required_document_types"):
		payload["custom_required_document_types"] = item["required_document_types"]

	task = frappe.get_doc(payload)

	if item.get("depends_on_sequences"):
		seq_nums = [
			int(s.strip())
			for s in str(item["depends_on_sequences"]).split(",")
			if s.strip().isdigit()
		]
		for seq in seq_nums:
			parent_task = created_map.get(seq)
			if parent_task:
				task.append("depends_on", {"task": parent_task})

	task.insert(ignore_permissions=True)
	# Workflow tasks belong to the process, not the user who clicked Start Shipment —
	# otherwise Declarants who create the plan become owner of every step and see all tasks.
	if task.owner != "Administrator" and frappe.db.exists("User", "Administrator"):
		frappe.db.set_value("Task", task.name, "owner", "Administrator", update_modified=False)
		task.owner = "Administrator"
	return task.name


def _get_company_abbr(company: str) -> str:
	if not company:
		default_company = frappe.db.get_single_value(
			"CGM Shipping Settings", "default_company"
		)
		company = default_company or ""

	if not company:
		return ""

	return frappe.db.get_value("Company", company, "abbr") or ""


def intake_sequences(template_name: str) -> list[int]:
	"""Sequences of the template's rows marked Complete When Client Documents Are In."""
	name = normalize_template_name(template_name) or template_name
	if not name or not frappe.db.exists("CGM Task Template", name):
		return []
	return sorted(
		item["sequence_no"]
		for item in _collect_items(frappe.get_doc("CGM Task Template", name))
		if item.get("completes_on_intake")
	)


def retry_intake_auto_complete(project_doc) -> list[str]:
	"""Close the intake steps when the client documents arrive after the plan was built.

	The intake auto-complete runs once, as the task plan is created, and only when a
	client document is already attached. A shipment opened before its paperwork kept
	both steps Open for good, because nothing looked again: PROJ-0034 was created in
	August and its documents came in November. Re-check on save so a later upload
	closes them. Returns the intake tasks now Completed.
	"""
	from cgm_shipping.cgm_worldwide_shipping.customizations.project import (
		project_ready_for_documents_received,
	)
	from cgm_shipping.cgm_worldwide_shipping.customizations.sea_clearance import (
		auto_complete_initial_sea_tasks,
	)
	from cgm_shipping.cgm_worldwide_shipping.customizations.workflow_tasks import (
		get_workflow_template_name,
	)

	open_seqs = frappe.get_all(
		"Task",
		filters={
			"project": project_doc.name,
			"status": "Open",
			"custom_task_flow_key": ["!=", ""],
		},
		pluck="custom_sequence_no",
	)
	if not open_seqs:
		return []

	template = get_workflow_template_name(project_doc.name)
	seqs = intake_sequences(template) if template else []
	if not seqs or not set(seqs) & set(open_seqs):
		return []
	if not project_ready_for_documents_received(project_doc):
		return []
	completed = auto_complete_initial_sea_tasks(project_doc.name)
	if completed:
		# Closing the step directly runs no task hook, so the status chart has to be
		# told: otherwise the shipment stays on Draft with Documents Received done.
		from cgm_shipping.cgm_worldwide_shipping.customizations.sea_clearance import (
			sync_project_shipment_status_from_tasks,
		)

		sync_project_shipment_status_from_tasks(project_doc.name)
	return completed


def _run_post_create_automation(project_name: str, template_name: str) -> None:
	"""Intake auto-complete and document carry when CRM documents are ready.

	The template's rows marked Complete When Client Documents Are In are the
	intake tasks; a template without any skips this.
	"""
	from cgm_shipping.cgm_worldwide_shipping.customizations.documents import (
		carry_project_documents_to_sea_tasks,
	)
	from cgm_shipping.cgm_worldwide_shipping.customizations.project import (
		bootstrap_project_workflow_status,
		project_ready_for_documents_received,
	)
	from cgm_shipping.cgm_worldwide_shipping.customizations.sea_clearance import (
		sync_project_shipment_status_from_tasks,
	)

	seqs = intake_sequences(template_name)
	if not seqs:
		return

	project_doc = frappe.get_doc("Project", project_name)
	if not project_ready_for_documents_received(project_doc):
		return

	carry_project_documents_to_sea_tasks(project_name, task_sequences=seqs)
	_auto_complete_intake_tasks(project_name, template_name, sequences=seqs)
	# Status chart: Documents Received once intake task(s) are complete.
	bootstrap_project_workflow_status(project_name)
	sync_project_shipment_status_from_tasks(project_name)


def _auto_complete_intake_tasks(
	project_name: str,
	template_name: str,
	*,
	sequences: list[int] | None = None,
) -> list[str]:
	"""Mark template intake tasks complete when CRM documents already cover them.

	Only this template's tasks: a step number alone would also match another
	plan's task on the same project. Returns the intake tasks now Completed.
	"""
	from frappe.utils import now_datetime

	from cgm_shipping.cgm_worldwide_shipping.customizations.sea_clearance import (
		AUTO_COMPLETE_INTAKE_REMARK,
	)
	from cgm_shipping.cgm_worldwide_shipping.customizations.task import (
		stamped_required_document_types_attached,
	)
	from cgm_shipping.cgm_worldwide_shipping.customizations.task_template_registry import (
		workflow_flow_keys_for_template,
	)

	seqs = sequences if sequences is not None else intake_sequences(template_name)
	name = normalize_template_name(template_name) or template_name
	flow_keys = list(dict.fromkeys([template_name, name, *workflow_flow_keys_for_template(name)]))
	completed: list[str] = []
	for seq in seqs:
		task_name = frappe.db.get_value(
			"Task",
			{
				"project": project_name,
				"custom_task_flow_key": ["in", flow_keys],
				"custom_sequence_no": seq,
			},
			"name",
		)
		if not task_name:
			continue
		if frappe.db.get_value("Task", task_name, "status") == "Completed":
			completed.append(task_name)
			continue
		task = frappe.get_doc("Task", task_name)
		# A step that lists Required Document Types on its template row only closes
		# once every one of them is attached; no list means any client documents do.
		if not stamped_required_document_types_attached(task):
			continue
		task.status = "Completed"
		task.completed_by = frappe.session.user
		task.completed_on = now_datetime()
		task.description = AUTO_COMPLETE_INTAKE_REMARK
		frappe.flags.cgm_auto_completing_sea_task = True
		try:
			task.save(ignore_permissions=True)
		finally:
			frappe.flags.cgm_auto_completing_sea_task = False
		completed.append(task_name)
	return completed


def check_auto_completable_tasks(project_name: str) -> None:
	"""Called on Project save. Marks open auto-completable tasks complete when condition met."""
	project = frappe.get_doc("Project", project_name)

	open_tasks = frappe.get_all(
		"Task",
		filters={
			"project": project_name,
			"status": "Open",
			"custom_task_flow_key": ["!=", ""],
		},
		fields=["name", "custom_sequence_no", "custom_task_flow_key"],
	)

	if not open_tasks:
		return

	templates_seen: dict[str, dict] = {}

	for task_rec in open_tasks:
		tpl_name = normalize_template_name(task_rec.custom_task_flow_key)
		if not tpl_name or not frappe.db.exists("CGM Task Template", tpl_name):
			continue

		if tpl_name not in templates_seen:
			templates_seen[tpl_name] = {
				item["sequence_no"]: item
				for item in _collect_items(frappe.get_doc("CGM Task Template", tpl_name))
				if item.get("is_auto_completable")
			}

		auto_items = templates_seen[tpl_name]
		seq = task_rec.custom_sequence_no
		item = auto_items.get(seq)

		if not item:
			continue

		condition = item.get("completion_condition", "")
		if not condition:
			continue

		if _condition_met(condition, project):
			frappe.db.set_value("Task", task_rec.name, "status", "Completed")


def _condition_met(condition: str, project) -> bool:
	"""Evaluate a dot-path condition against the project doc."""
	if not condition:
		return False

	parts = condition.strip().split(".", 1)
	if len(parts) != 2 or parts[0] != "project":
		return False

	field = parts[1]
	return bool(project.get(field))


def on_project_after_insert(doc, method=None) -> None:
	create_project_tasks(doc.name)


def on_project_update(doc, method=None) -> None:
	check_auto_completable_tasks(doc.name)
	retry_intake_auto_complete(doc)
