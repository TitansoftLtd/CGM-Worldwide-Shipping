"""Department resolution, RBAC, and Task permissions."""
from __future__ import annotations


import frappe

# Map template labels or old department names -> ERPNext department_name (before company suffix).
from cgm_shipping.cgm_worldwide_shipping.customizations.constants import (
	DEPARTMENT_NAME_ALIASES,
)
from cgm_shipping.cgm_worldwide_shipping.customizations.task_template_registry import (
	is_air_task,
	is_sea_import_task,
	sql_air_flow_key_in,
	sql_task_flow_key_in,
)

# Payment kinds (Task Role stamps from CGM Task Template Item) the access rules use.
PAYMENT_KIND_UCR = "UCR"
PAYMENT_KIND_SHIPPING_LINE = "Shipping Line"
# Supervisor charges: KPA port charges (FCL), CFS charges (LCL).
SUPERVISOR_CHARGE_PAYMENT_KINDS = ("KPA", "CFS")
# Application and Finance Payment steps of these kinds may read each other.
LINKED_PAYMENT_KINDS = (PAYMENT_KIND_UCR, PAYMENT_KIND_SHIPPING_LINE)


def get_department_name_stem(raw):
	"""Extract the department name before the company abbreviation suffix."""
	value = (raw or "").strip()
	if not value:
		return ""

	# 1. ERPNext department docnames follow `{department_name} - {abbr}` - strip the suffix.
	if " - " in value:
		return value.split(" - ", 1)[0].strip()
	return value


def normalize_department_stem(raw) -> str:
	"""Template / task stem only (e.g. Finance), never Finance - C from another site."""
	stem = get_department_name_stem(raw)
	if not stem:
		return ""
	return DEPARTMENT_NAME_ALIASES.get(stem, stem)


# ============================================================

# ERPNext RBAC helpers for sea clearance tasks (roles match template departments).


@frappe.request_cache
def _sea_template_rows() -> tuple[dict, ...]:
	"""Sea import template rows (FCL and LCL): department plus the Task Role stamps of each step."""
	from cgm_shipping.cgm_worldwide_shipping.customizations.task_template_registry import (
		SEA_IMPORT_TEMPLATES,
	)
	from cgm_shipping.cgm_worldwide_shipping.customizations.utils import load_sea_task_template

	rows: list[dict] = []
	for template in SEA_IMPORT_TEMPLATES:
		if frappe.db.exists("CGM Task Template", template):
			rows.extend(load_sea_task_template(template))
	return tuple(rows)


def _template_departments(matches) -> frozenset[str]:
	"""Department stems of the template rows *matches* accepts."""
	return frozenset(row["department"] for row in _sea_template_rows() if matches(row))


def user_roles(user: str | None = None) -> set[str]:
	return set(frappe.get_roles(user or frappe.session.user))


def get_sea_task_template_department_stems() -> frozenset[str]:
	return _template_departments(lambda row: True)


def get_user_sea_task_department_stems(user: str | None = None) -> set[str]:
	"""Template department stems the user may access via an ERPNext Role named exactly like the stem."""
	return set(get_sea_task_template_department_stems()) & user_roles(user)


def _roles_from_cgm_role_group(group_name: str) -> frozenset[str]:
	if not group_name or not frappe.db.exists("DocType", "CGM Role Group"):
		return frozenset()
	if not frappe.db.exists("CGM Role Group", group_name):
		return frozenset()
	rows = frappe.get_all(
		"CGM Role Item",
		filters={"parent": group_name, "parenttype": "CGM Role Group"},
		pluck="role",
	)
	return frozenset(r for r in rows if r)


def _roles_from_settings_field(fieldname: str) -> frozenset[str]:
	from cgm_shipping.cgm_worldwide_shipping.customizations.utils import (
		get_cgm_shipping_settings,
	)

	settings = get_cgm_shipping_settings()
	if not settings or not settings.meta.has_field(fieldname):
		return frozenset()
	rows = settings.get(fieldname) or []
	return frozenset(row.role for row in rows if row.role)


# Desk / module roles often added so staff can open Task/Project — they must NOT
# unlock every clearance department when mistakenly listed under Ops/Declaration.
DESK_ROLES_IGNORED_FOR_DEPARTMENT_ACCESS = frozenset(
	{
		"All",
		"Guest",
		"Desk User",
		"Administrator",
		"System Manager",
		"Projects User",
		"Projects Manager",
		"Dashboard Manager",
		"Supplier",
	}
)


def _department_grant_roles(roles: frozenset[str] | set[str]) -> frozenset[str]:
	"""Roles that may grant a clearance department (excludes desk scaffolding roles)."""
	return frozenset(r for r in roles if r and r not in DESK_ROLES_IGNORED_FOR_DEPARTMENT_ACCESS)


@frappe.request_cache
def configured_declaration_roles() -> frozenset[str]:
	"""Declarant roles from CGM Role Group and/or Settings → Roles tab."""
	return _department_grant_roles(
		_roles_from_cgm_role_group("Declaration")
		| _roles_from_settings_field("custom_declaration_roles")
	)


@frappe.request_cache
def declarant_application_department_stems() -> frozenset[str]:
	"""Department stem for Declaration visibility.

	Always ``Declaration`` — do not derive stems from Settings application sequence
	markers. Those can drift from the live task template (e.g. Entry Application on
	seq 12 while the template has Finance Pays Entry Slip there), which previously
	opened Finance tasks to Declarants.
	"""
	return frozenset({"Declaration"})


def user_has_declarant_department_access(user: str | None = None) -> bool:
	"""True when the user has a role listed under Declaration roles (Settings / Role Group)."""
	return bool(_department_grant_roles(user_roles(user)) & configured_declaration_roles())


@frappe.request_cache
def transport_department_stems() -> frozenset[str]:
	"""Department stems for transport container / delivery steps."""
	return frozenset({"Transport"})


@frappe.request_cache
def field_operations_department_stems() -> frozenset[str]:
	"""Department stems for field clearance / stuffing steps."""
	return frozenset({"Field Operations"})


@frappe.request_cache
def configured_transport_roles() -> frozenset[str]:
	"""Transport roles from CGM Role Group and/or Settings → Roles tab."""
	return _department_grant_roles(
		_roles_from_cgm_role_group("Transport")
		| _roles_from_settings_field("custom_transport_roles")
	)


def user_has_transport_department_access(user: str | None = None) -> bool:
	"""True when the user has a role listed under Transport roles (Settings / Role Group)."""
	return bool(_department_grant_roles(user_roles(user)) & configured_transport_roles())


@frappe.request_cache
def configured_field_operations_roles() -> frozenset[str]:
	"""Field Operations roles from CGM Role Group and/or Settings → Roles tab."""
	return _department_grant_roles(
		_roles_from_cgm_role_group("Field Operations")
		| _roles_from_settings_field("custom_field_operations_roles")
	)


def user_has_field_operations_department_access(user: str | None = None) -> bool:
	"""True when the user has a role listed under Field Operations roles."""
	return bool(_department_grant_roles(user_roles(user)) & configured_field_operations_roles())


@frappe.request_cache
def operations_department_stems() -> frozenset[str]:
	"""Department stems for KPA / CFS supervisor application steps (from sea task templates)."""
	from cgm_shipping.cgm_worldwide_shipping.customizations.task_behaviour import ROLE_APPLICATION

	return _template_departments(
		lambda row: row.get("task_role") == ROLE_APPLICATION
		and row.get("payment_kind") in SUPERVISOR_CHARGE_PAYMENT_KINDS
	)


def _default_stems_for_role_group(group_name: str) -> frozenset[str]:
	from cgm_shipping.cgm_worldwide_shipping.customizations.document_responsibilities import (
		DEFAULT_ROLE_GROUPS,
	)

	raw, _roles = DEFAULT_ROLE_GROUPS.get(group_name, ("", ()))
	return frozenset(s.strip() for s in (raw or "").split(",") if s.strip())


def _stems_for_role_group(group_name: str) -> frozenset[str]:
	"""CGM Role Group department_stems, falling back to seeded defaults."""
	from cgm_shipping.cgm_worldwide_shipping.customizations.document_responsibilities import (
		department_stems_for_group,
	)

	stems = department_stems_for_group(group_name)
	return stems if stems else _default_stems_for_role_group(group_name)


def operations_visibility_department_stems() -> frozenset[str]:
	"""Departments Operations roles may see — from CGM Role Group only (not Documentation)."""
	stems = set(_stems_for_role_group("Operations"))
	stems |= set(operations_department_stems())
	stems.add("Operations")
	# Never bundle Documentation into Operations visibility.
	stems.discard("Documentation")
	return frozenset(stems)


def documentation_visibility_department_stems() -> frozenset[str]:
	"""Departments Documentation roles may see in Task list / form."""
	stems = set(_stems_for_role_group("Documentation"))
	stems.add("Documentation")
	return frozenset(stems)


def field_operations_visibility_department_stems() -> frozenset[str]:
	"""Departments Field Operations roles may see in Task list / form."""
	stems = set(_stems_for_role_group("Field Operations"))
	stems |= set(field_operations_department_stems())
	return frozenset(stems)


@frappe.request_cache
def finance_payment_department_stems() -> frozenset[str]:
	"""Department stem for Finance payment visibility.

	Always ``Finance`` — do not derive stems from Settings ``Finance Payment``
	sequence numbers. Those markers can drift from the live task template
	(e.g. seq 11 marked payment while the template has Create Entry there),
	which previously opened Operations / Declaration / Transport to Finance users.
	"""
	return frozenset({"Finance"})


@frappe.request_cache
def configured_finance_roles() -> frozenset[str]:
	"""Finance roles from CGM Role Group and/or Settings → Roles tab."""
	return _department_grant_roles(
		_roles_from_cgm_role_group("Finance") | _roles_from_settings_field("custom_finance_roles")
	)


@frappe.request_cache
def configured_operations_roles() -> frozenset[str]:
	"""Operations roles from CGM Role Group and/or Settings → Roles tab."""
	return _department_grant_roles(
		_roles_from_cgm_role_group("Operations")
		| _roles_from_settings_field("custom_operations_roles")
	)


@frappe.request_cache
def configured_documentation_roles() -> frozenset[str]:
	"""Documentation roles from CGM Role Group and/or Settings → Roles tab.

	No hardcoded default roles here — empty list means nobody gets Documentation tasks
	until roles are placed on the Documentation list (same rule as Finance / Operations).
	"""
	return _department_grant_roles(
		_roles_from_cgm_role_group("Documentation")
		| _roles_from_settings_field("custom_documentation_roles")
	)


def user_has_finance_department_access(user: str | None = None) -> bool:
	"""True when the user has a role listed under Finance roles (Settings / Role Group)."""
	return bool(_department_grant_roles(user_roles(user)) & configured_finance_roles())


def user_has_operations_department_access(user: str | None = None) -> bool:
	"""True when the user has a role listed under Operations roles (Settings / Role Group)."""
	return bool(_department_grant_roles(user_roles(user)) & configured_operations_roles())


def user_has_documentation_department_access(user: str | None = None) -> bool:
	"""True when the user has a role listed under Documentation roles (Settings / Role Group).

	Role name alone (e.g. CGM Documentation) does not grant Documentation tasks —
	the role must be placed on the Documentation list. Placing it under Operations
	grants Operations-department tasks instead.
	"""
	return bool(_department_grant_roles(user_roles(user)) & configured_documentation_roles())


def visibility_department_stems_for_user(user: str | None = None) -> set[str]:
	"""Department stems from Roles-tab membership only.

	Example: role listed under Operations roles → Operations department tasks only.
	Finance roles → Finance tasks only. Declaration roles → Declaration only.
	A role listed in two groups sees both departments' tasks.

	Desk roles such as Projects User never unlock a department, even if still listed
	under Operations / Declaration in Settings.
	"""
	from cgm_shipping.cgm_worldwide_shipping.customizations.document_responsibilities import (
		ROLE_GROUP_DECLARATION,
		ROLE_GROUP_DOCUMENTATION,
		ROLE_GROUP_FIELD_OPERATIONS,
		ROLE_GROUP_FINANCE,
		ROLE_GROUP_OPERATIONS,
		ROLE_GROUP_TRANSPORT,
	)

	roles = _department_grant_roles(user_roles(user))
	stems: set[str] = set(get_user_sea_task_department_stems(user))

	group_specs: list[tuple[str, frozenset[str], frozenset[str]]] = [
		(ROLE_GROUP_FINANCE, configured_finance_roles(), finance_payment_department_stems() or frozenset({"Finance"})),
		(
			ROLE_GROUP_DECLARATION,
			configured_declaration_roles(),
			declarant_application_department_stems(),
		),
		(
			ROLE_GROUP_OPERATIONS,
			configured_operations_roles(),
			frozenset({"Operations"}),
		),
		(
			ROLE_GROUP_DOCUMENTATION,
			configured_documentation_roles(),
			frozenset({"Documentation"}),
		),
		(
			ROLE_GROUP_TRANSPORT,
			configured_transport_roles(),
			transport_department_stems(),
		),
		(
			ROLE_GROUP_FIELD_OPERATIONS,
			configured_field_operations_roles(),
			field_operations_department_stems(),
		),
	]

	for group_name, group_roles, fallback in group_specs:
		if not (roles & group_roles):
			continue
		group_stems = set(_stems_for_role_group(group_name) or fallback)
		if group_name == ROLE_GROUP_OPERATIONS:
			# Operations list must never open Documentation tasks.
			group_stems.discard("Documentation")
			if not group_stems:
				group_stems = {"Operations"}
		stems |= group_stems

	return stems


# ============================================================
# Restrict sea clearance Task list/form access by department and role.


def _link_rules() -> tuple[tuple[str, str, str, tuple[str, ...] | None], ...]:
	"""Paired steps that may read each other, by Task Role stamp.

	Each rule is (application role, finance role, the stamp both carry, the values
	it is limited to): a UCR / Shipping Line application and the Finance Payment of
	the same kind, and each permit stage's application and Finance step.
	"""
	from cgm_shipping.cgm_worldwide_shipping.customizations.task_behaviour import (
		ROLE_APPLICATION,
		ROLE_FINANCE_PAYMENT,
		ROLE_PERMIT_APPLICATION,
		ROLE_PERMIT_FINANCE,
	)

	return (
		(ROLE_APPLICATION, ROLE_FINANCE_PAYMENT, "custom_payment_kind", LINKED_PAYMENT_KINDS),
		(ROLE_PERMIT_APPLICATION, ROLE_PERMIT_FINANCE, "custom_permit_stage", None),
	)


def _is_linked_step(row: dict, role: str, column: str, values) -> bool:
	"""Whether a template row is the *role* side of a link rule."""
	if row.get("task_role") != role:
		return False
	return values is None or row.get(column.removeprefix("custom_")) in values


def _linked_application_department_stems() -> frozenset[str]:
	return _template_departments(
		lambda row: any(_is_linked_step(row, app, col, vals) for app, _fin, col, vals in _link_rules())
	)


def _linked_finance_department_stems() -> frozenset[str]:
	return _template_departments(
		lambda row: any(_is_linked_step(row, fin, col, vals) for _app, fin, col, vals in _link_rules())
	)


def user_bypasses_sea_task_department_filter(user: str | None = None) -> bool:
	"""Only Administrator skips row-level sea task filtering."""
	return (user or frappe.session.user) == "Administrator"


def is_clearance_department_restricted_task(doc) -> bool:
	"""True when Task must pass department/role checks.

	Sea-import flow keys are the primary signal. Also treat any Task whose
	department stem is a sea-template department as restricted — otherwise a
	mismatched/blank ``custom_task_flow_key`` would leak every clearance task
	to users who only have Task read (e.g. Projects User on Assistant Finance Manager).
	"""
	if is_sea_import_task(doc):
		return True
	if not hasattr(doc, "get"):
		return False
	stem = normalize_department_stem(doc.get("department"))
	if not stem:
		return False
	return stem in get_sea_task_template_department_stems()


def department_matches_stems(department: str | None, stems: set[str]) -> bool:
	if not stems:
		return False
	return normalize_department_stem(department) in stems


def user_is_assigned_to_task(doc, user: str) -> bool:
	assign = doc.get("_assign") if hasattr(doc, "get") else None
	if not assign:
		return False
	if isinstance(assign, str):
		try:
			assign = frappe.parse_json(assign)
		except Exception:
			assign = [assign]
	if isinstance(assign, list):
		return user in assign
	return False


def _task_stamps(doc) -> frappe._dict:
	"""Task Role stamps of *doc*; reads them when a SQL row was fetched without."""
	if isinstance(doc, dict) and "custom_task_role" not in doc and doc.get("name"):
		return frappe._dict(
			frappe.db.get_value(
				"Task",
				doc["name"],
				["custom_task_role", "custom_payment_kind", "custom_permit_stage"],
				as_dict=True,
			)
			or {}
		)
	return frappe._dict(
		custom_task_role=doc.get("custom_task_role"),
		custom_payment_kind=doc.get("custom_payment_kind"),
		custom_permit_stage=doc.get("custom_permit_stage"),
	)


def _project_has_linked_task(project: str, role: str, column: str, value) -> bool:
	"""Whether the Sea Import project has a *role* step whose *column* stamp is *value*."""
	if not project or not value:
		return False
	from cgm_shipping.cgm_worldwide_shipping.customizations.task_template_registry import (
		sea_import_flow_keys,
	)

	return bool(
		frappe.db.exists(
			"Task",
			{
				"project": project,
				"custom_task_flow_key": ["in", sea_import_flow_keys()],
				"custom_task_role": role,
				column: value,
			},
		)
	)


def _user_can_access_linked_sea_project_task(doc, user: str) -> bool:
	"""Cross-access paired application ↔ finance tasks, by Task Role stamp.

	- Finance may open the paired application task.
	- Declaration may open the paired Finance pays task when they own Upload Receipt
	  (same department that uploaded the invoice attaches the receipt).
	- Documentation may open Finance Pays Shipping Line when they own Upload Receipt
	  (attach receipt using the POP).
	"""
	if not hasattr(doc, "get"):
		return False
	if not is_sea_import_task(doc):
		return False
	project = doc.get("project")
	if not project:
		return False

	from cgm_shipping.cgm_worldwide_shipping.customizations.document_responsibilities import (
		ACTION_UPLOAD_RECEIPT,
		FLOW_PERMIT,
		FLOW_SHIPPING_LINE,
		FLOW_UCR,
		user_has_responsibility,
	)
	from cgm_shipping.cgm_worldwide_shipping.customizations.task_behaviour import (
		ROLE_APPLICATION,
		ROLE_FINANCE_PAYMENT,
		ROLE_PERMIT_APPLICATION,
		ROLE_PERMIT_FINANCE,
	)

	stamps = _task_stamps(doc)
	role, kind = stamps.custom_task_role, stamps.custom_payment_kind

	if user_has_finance_department_access(user):
		if role == ROLE_PERMIT_APPLICATION:
			return True
		if (
			role == ROLE_APPLICATION
			and kind in LINKED_PAYMENT_KINDS
			and _project_has_linked_task(project, ROLE_FINANCE_PAYMENT, "custom_payment_kind", kind)
		):
			return True

	if user_has_declarant_department_access(user):
		if (
			role == ROLE_FINANCE_PAYMENT
			and kind == PAYMENT_KIND_UCR
			and user_has_responsibility(FLOW_UCR, ACTION_UPLOAD_RECEIPT, user)
			and _project_has_linked_task(project, ROLE_APPLICATION, "custom_payment_kind", kind)
		):
			return True
		if role == ROLE_PERMIT_FINANCE and user_has_responsibility(
			FLOW_PERMIT, ACTION_UPLOAD_RECEIPT, user
		):
			return True

	return bool(
		role == ROLE_FINANCE_PAYMENT
		and kind == PAYMENT_KIND_SHIPPING_LINE
		and user_has_responsibility(FLOW_SHIPPING_LINE, ACTION_UPLOAD_RECEIPT, user)
		and _project_has_linked_task(project, ROLE_APPLICATION, "custom_payment_kind", kind)
	)


def user_can_access_sea_task(
	doc,
	user: str | None = None,
	*,
	department: str | None = None,
	owner: str | None = None,
) -> bool:
	"""Whether *user* may read a single sea clearance task."""
	user = user or frappe.session.user
	if user_bypasses_sea_task_department_filter(user):
		return True

	if hasattr(doc, "get"):
		department = department if department is not None else doc.get("department")
		owner = owner if owner is not None else doc.get("owner")

	# Sea workflow tasks are process-owned; role/department (and _assign) control access.
	# Do not grant all steps to whoever clicked Start Shipment (document owner).
	if user_is_assigned_to_task(doc, user):
		return True

	if department_matches_stems(department, visibility_department_stems_for_user(user)):
		return True

	if _user_can_access_sea_payment_task_by_role(doc, user):
		return True

	if _user_can_access_linked_sea_project_task(doc, user):
		return True

	if declarant_runs_whole_air_file(doc, user):
		return True

	return False


def declarant_runs_whole_air_file(doc, user: str) -> bool:
	"""A declarant works every step of an air file, not just Declaration.

	Department scoping left them 5 of 16 steps. Air only; sea keeps its split.
	"""
	return bool(user_has_declarant_department_access(user)) and is_air_task(doc)


def _user_can_access_sea_payment_task_by_role(doc, user: str) -> bool:
	"""Finance steps (Finance Payment / Permit Finance stamps) for Settings finance roles."""
	if not hasattr(doc, "get"):
		return False
	from cgm_shipping.cgm_worldwide_shipping.customizations.task_behaviour import (
		ROLE_FINANCE_PAYMENT,
		ROLE_PERMIT_FINANCE,
	)

	if _task_stamps(doc).custom_task_role not in (ROLE_FINANCE_PAYMENT, ROLE_PERMIT_FINANCE):
		return False
	stem = normalize_department_stem(doc.get("department"))
	if stem and stem not in finance_payment_department_stems():
		return False
	return user_has_finance_department_access(user)


def _department_link_sql_fragment(stem: str) -> str:
	"""SQL: task department equals stem or '{stem} - {company abbr}' (any abbr)."""
	dept_col = "IFNULL(`tabTask`.`department`, '')"
	fragments = [
		f"`tabTask`.`department` = {frappe.db.escape(stem)}",
		f"LOCATE({frappe.db.escape(stem + ' -')}, {dept_col}) = 1",
	]
	# Avoid Operations stem matching Field Operations - CWSCL.
	if stem == "Operations":
		fragments[-1] = (
			f"(LOCATE({frappe.db.escape('Operations -')}, {dept_col}) = 1 "
			f"AND LOCATE({frappe.db.escape('Field Operations -')}, {dept_col}) != 1)"
		)
	return "(" + " OR ".join(fragments) + ")"


def _build_department_sql_conditions(stems: set[str]) -> str:
	parts = [_department_link_sql_fragment(stem) for stem in sorted(stems)]
	return "(" + " OR ".join(parts) + ")"


def _linked_finance_flow(column: str, value: str | None) -> str | None:
	"""Responsibility flow whose Upload Receipt owner may read this Finance step."""
	from cgm_shipping.cgm_worldwide_shipping.customizations.document_responsibilities import (
		FLOW_PERMIT,
		FLOW_SHIPPING_LINE,
		FLOW_UCR,
	)

	if column == "custom_permit_stage":
		return FLOW_PERMIT
	return {PAYMENT_KIND_UCR: FLOW_UCR, PAYMENT_KIND_SHIPPING_LINE: FLOW_SHIPPING_LINE}.get(value)


def _build_linked_sea_task_sql(stems: set[str], user: str | None = None) -> str | None:
	"""SQL OR-clauses for linked UCR / permit / Shipping Line tasks in list views.

	Mirrors _user_can_access_linked_sea_project_task: a department that owns the
	Application side only sees the paired *Finance* step when the user holds the
	Upload Receipt responsibility for that flow. Owning the department alone is not
	enough. The Application side is shown to Finance-side departments as before.
	Matched on Task Role stamps, not step numbers.
	"""
	from cgm_shipping.cgm_worldwide_shipping.customizations.document_responsibilities import (
		ACTION_UPLOAD_RECEIPT,
		user_has_responsibility,
	)

	user = user or frappe.session.user
	flow_in = sql_task_flow_key_in(column="lk.custom_task_flow_key")
	sees_finance = bool(stems & _linked_application_department_stems())
	sees_application = bool(stems & _linked_finance_department_stems())

	def clause(shown: str, other: str, column: str, values) -> str:
		limit = (
			f" AND `tabTask`.`{column}` IN ({', '.join(frappe.db.escape(v) for v in values)})"
			if values
			else ""
		)
		return (
			f"(`tabTask`.`custom_task_role` = {frappe.db.escape(shown)}{limit} "
			f"AND EXISTS (SELECT 1 FROM `tabTask` lk "
			f"WHERE lk.project = `tabTask`.project "
			f"AND {flow_in} "
			f"AND lk.custom_task_role = {frappe.db.escape(other)} "
			f"AND lk.`{column}` = `tabTask`.`{column}` LIMIT 1))"
		)

	parts: list[str] = []
	for app_role, fin_role, column, values in _link_rules():
		if sees_finance:
			if values:
				# Payment kinds: grant only the kinds this user may upload receipts for.
				allowed = tuple(
					v
					for v in values
					if (flow := _linked_finance_flow(column, v))
					and user_has_responsibility(flow, ACTION_UPLOAD_RECEIPT, user)
				)
				if allowed:
					parts.append(clause(fin_role, app_role, column, allowed))
			else:
				flow = _linked_finance_flow(column, None)
				if flow and user_has_responsibility(flow, ACTION_UPLOAD_RECEIPT, user):
					parts.append(clause(fin_role, app_role, column, values))
		if sees_application:
			parts.append(clause(app_role, fin_role, column, values))
	if not parts:
		return None
	return "(" + " OR ".join(parts) + ")"


def _finance_only_visibility(user: str) -> bool:
	"""True when user is Finance Settings/role only (not Ops/Declarant/Documentation/Transport/Field Ops)."""
	return user_has_finance_department_access(user) and not (
		user_has_operations_department_access(user)
		or user_has_declarant_department_access(user)
		or user_has_documentation_department_access(user)
		or user_has_transport_department_access(user)
		or user_has_field_operations_department_access(user)
	)


def _documentation_only_visibility(user: str) -> bool:
	"""True when user is Documentation Settings/role only."""
	return user_has_documentation_department_access(user) and not (
		user_has_finance_department_access(user)
		or user_has_operations_department_access(user)
		or user_has_declarant_department_access(user)
		or user_has_transport_department_access(user)
		or user_has_field_operations_department_access(user)
	)


def _operations_only_visibility(user: str) -> bool:
	"""True when user is Operations Settings/role only."""
	return user_has_operations_department_access(user) and not (
		user_has_finance_department_access(user)
		or user_has_documentation_department_access(user)
		or user_has_declarant_department_access(user)
		or user_has_transport_department_access(user)
		or user_has_field_operations_department_access(user)
	)


def _transport_only_visibility(user: str) -> bool:
	"""True when user is Transport Settings/role only."""
	return user_has_transport_department_access(user) and not (
		user_has_finance_department_access(user)
		or user_has_documentation_department_access(user)
		or user_has_declarant_department_access(user)
		or user_has_operations_department_access(user)
		or user_has_field_operations_department_access(user)
	)


def _field_operations_only_visibility(user: str) -> bool:
	"""True when user is Field Operations Settings/role only."""
	return user_has_field_operations_department_access(user) and not (
		user_has_finance_department_access(user)
		or user_has_documentation_department_access(user)
		or user_has_declarant_department_access(user)
		or user_has_operations_department_access(user)
		or user_has_transport_department_access(user)
	)


def _declaration_only_visibility(user: str) -> bool:
	"""True when user is Declaration Settings/role only."""
	return user_has_declarant_department_access(user) and not (
		user_has_finance_department_access(user)
		or user_has_documentation_department_access(user)
		or user_has_operations_department_access(user)
		or user_has_transport_department_access(user)
		or user_has_field_operations_department_access(user)
	)


def _department_only_sql(
	*,
	restricted: str,
	assigned_only: str,
	stems: set[str],
	also_visible: str = "",
) -> str:
	"""List filter locked to the given department stems, plus tasks assigned to the user."""
	visibility_parts = [assigned_only, _build_department_sql_conditions(stems)]
	if also_visible:
		visibility_parts.append(also_visible)
	restricted_visible = f"({restricted} AND ({' OR '.join(visibility_parts)}))"
	unrestricted = f"(NOT ({restricted}))"
	return f"({unrestricted} OR {restricted_visible})"


def air_file_sql_for_user(user: str) -> str:
	"""List-view half of declarant_runs_whole_air_file. Empty for everyone else."""
	if not user_has_declarant_department_access(user):
		return ""
	return f"({sql_air_flow_key_in()})"


def get_permission_query_conditions(user: str | None = None) -> str | None:
	"""List view / report SQL filter for Task."""
	user = user or frappe.session.user
	if user_bypasses_sea_task_department_filter(user):
		return None

	# One CGM Role Group → only that group's department stems (no cross-department dump).
	stems = visibility_department_stems_for_user(user)

	assign_token = frappe.db.escape(f'"{user}"')
	sea_flow = sql_task_flow_key_in()
	# Also restrict by clearance department stem so a wrong/blank flow key cannot leak tasks.
	clearance_dept = _build_department_sql_conditions(
		set(get_sea_task_template_department_stems())
	)
	restricted = f"(({sea_flow}) OR {clearance_dept})"
	# Assignment only — not owner (Start Shipment used to make Declarants owner of every step).
	assigned_only = f"(LOCATE({assign_token}, IFNULL(`tabTask`.`_assign`, '')) > 0)"
	# A declarant works the whole air file.
	air_visible = air_file_sql_for_user(user)

	# Single-department users: lock to that department only (no cross-department handoff leaks).
	if _documentation_only_visibility(user):
		return _department_only_sql(
			restricted=restricted,
			assigned_only=assigned_only,
			stems=set(documentation_visibility_department_stems()) or {"Documentation"},
			also_visible=air_visible,
		)
	if _operations_only_visibility(user):
		return _department_only_sql(
			restricted=restricted,
			assigned_only=assigned_only,
			stems=set(operations_visibility_department_stems()) or {"Operations"},
			also_visible=air_visible,
		)
	if _transport_only_visibility(user):
		return _department_only_sql(
			restricted=restricted,
			assigned_only=assigned_only,
			stems=set(transport_department_stems()) | set(_stems_for_role_group("Transport")),
			also_visible=air_visible,
		)
	if _field_operations_only_visibility(user):
		return _department_only_sql(
			restricted=restricted,
			assigned_only=assigned_only,
			stems=set(field_operations_visibility_department_stems()) or {"Field Operations"},
			also_visible=air_visible,
		)
	if _finance_only_visibility(user):
		return _department_only_sql(
			restricted=restricted,
			assigned_only=assigned_only,
			stems=set(finance_payment_department_stems()) or {"Finance"},
			also_visible=air_visible,
		)
	if _declaration_only_visibility(user):
		# Declaration department only — never Finance via stale application markers.
		return _department_only_sql(
			restricted=restricted,
			assigned_only=assigned_only,
			stems=set(declarant_application_department_stems()) or {"Declaration"},
			also_visible=air_visible,
		)

	# Hybrid users (roles in more than one Settings list): union of their departments.
	visibility_parts = [assigned_only]
	if air_visible:
		visibility_parts.append(air_visible)
	if stems:
		visibility_parts.insert(0, _build_department_sql_conditions(stems))

	linked = _build_linked_sea_task_sql(stems, user)
	if linked:
		visibility_parts.append(linked)

	if user_has_finance_department_access(user):
		stems |= set(finance_payment_department_stems())
		visibility_parts = [assigned_only]
		if air_visible:
			visibility_parts.append(air_visible)
		if stems:
			visibility_parts.insert(0, _build_department_sql_conditions(stems))
		linked = _build_linked_sea_task_sql(stems, user)
		if linked:
			visibility_parts.append(linked)

	restricted_visible = f"({restricted} AND ({' OR '.join(visibility_parts)}))"
	unrestricted = f"(NOT ({restricted}))"

	return f"({unrestricted} OR {restricted_visible})"


#: Payment evidence: the POP, the bank receipt, the proof Finance files. Everything
#: else a shipment carries is the pack the job is run from.
FINANCE_TASK_ROLES = ("Finance Payment", "Permit Finance")


def task_paperwork_readable(doc, user: str | None = None) -> bool:
	"""May this user read this task because they work the shipment it belongs to?

	Every permit, IDF and entry on a shipment sits on a Declaration task. Scoping
	those by department told a field officer - the person who carries them to the
	port - that the documents did not exist, and Frappe then refused the download
	of any private one because it checks the parent task. Reading the paperwork of
	a shipment you already work is not a department matter.

	Deliberately narrow: read only, never Finance's payment evidence, and the Task
	list stays scoped by get_permission_query_conditions. This opens one document
	to someone who can already open its shipment; it does not widen the list.
	"""
	if not hasattr(doc, "get"):
		return False
	if (doc.get("custom_task_role") or "").strip() in FINANCE_TASK_ROLES:
		return False
	project = doc.get("project")
	if not project:
		return False
	return bool(frappe.has_permission("Project", doc=project, user=user))


def has_permission(doc, ptype=None, user=None, **kwargs):
	"""Deny access to clearance tasks outside the user's departments."""
	user = user or frappe.session.user
	if user_bypasses_sea_task_department_filter(user):
		return True
	if not is_clearance_department_restricted_task(doc):
		return True
	if user_can_access_sea_task(doc, user):
		return True
	if ptype in (None, "read", "select") and task_paperwork_readable(doc, user):
		return True
	return False


def filter_sea_tasks_for_user(tasks: list[dict], user: str | None = None) -> list[dict]:
	"""Filter task rows (e.g. from SQL) for the current user's visibility."""
	user = user or frappe.session.user
	if user_bypasses_sea_task_department_filter(user):
		return tasks
	out: list[dict] = []
	for row in tasks:
		if not is_clearance_department_restricted_task(row):
			out.append(row)
			continue
		if user_can_access_sea_task(
			row,
			user,
			department=row.get("department"),
			owner=row.get("owner"),
		):
			out.append(row)
	return out
