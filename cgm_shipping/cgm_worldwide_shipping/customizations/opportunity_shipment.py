"""Opportunity as Shipment Intake & Document Verification — config-driven start flow.

Behaviour is driven by Shipment Type master (transport_documents,
required_documents, task_flow_key). No shipment-type name hardcoding.
"""

from __future__ import annotations

import frappe
from frappe import _
from frappe.utils import cint

from cgm_shipping.cgm_worldwide_shipping.customizations.shipment import (
	container_tracking_mode_for_shipment_type,
	get_shipment_type_record,
)
from cgm_shipping.cgm_worldwide_shipping.services.shipment_type_service import (
	PRIMARY_DOC_TO_DOCTYPE,
	PRIMARY_DOC_TO_OPP_FIELD,
	START_GATE_ALTERNATES,
	TRANSPORT_DOC_TO_OPP_FIELD,
	get_allowed_transport_documents,
	resolve_primary_transport_document,
	transport_mode_is_air,
)


def get_transport_documents_with_links(opportunity) -> list[dict]:
	"""Allowed transport documents enriched with current Opportunity link values."""
	allowed = get_allowed_transport_documents(opportunity.get("custom_shipment_type"))
	out: list[dict] = []
	for item in allowed:
		field = item.get("opp_field")
		linked_name = None
		if field and opportunity.meta.has_field(field):
			linked_name = opportunity.get(field)
		out.append({**item, "linked_name": linked_name or None})
	return out


def has_any_transport_document(opportunity) -> bool:
	for item in get_transport_documents_with_links(opportunity):
		if item.get("linked_name"):
			return True
	for field in TRANSPORT_DOC_TO_OPP_FIELD.values():
		if opportunity.meta.has_field(field) and opportunity.get(field):
			return True
	return False


def transport_documents_deferred(opportunity) -> bool:
	"""True when intake explicitly continues without BL / Booking / AWB yet."""
	if not getattr(opportunity, "meta", None) or not opportunity.meta.has_field(
		"custom_transport_docs_deferred"
	):
		return False
	return bool(cint(opportunity.get("custom_transport_docs_deferred")))


def _opportunity_is_air(opportunity) -> bool:
	mode = (opportunity.get("custom_mode_of_transport") or "").strip()
	if transport_mode_is_air(mode=mode):
		return True
	row = get_shipment_type_record(opportunity.get("custom_shipment_type"))
	return transport_mode_is_air(row)


def has_required_transport_documents(opportunity) -> bool:
	"""True when Start Shipment transport gate is satisfied.

	Sea: Bill of Lading and Booking Confirmation are interchangeable (either one).
	Air: Air Waybill or Booking Confirmation (either one) is enough to start; the
	Air Waybill usually arrives later and can be linked afterwards.
	Other required documents still use an OR within their set.

	Operators may tick ``custom_transport_docs_deferred`` when none are available
	yet and attach them later on the Project.
	"""
	if transport_documents_deferred(opportunity):
		return True

	if (opportunity.get("custom_bill_of_lading") or "").strip() or (
		opportunity.get("custom_air_waybill") or ""
	).strip():
		return True

	if _opportunity_is_air(opportunity) and (
		opportunity.get("custom_booking_confirmation") or ""
	).strip():
		return True

	linked = get_transport_documents_with_links(opportunity)
	if not linked:
		return has_any_transport_document(opportunity)

	if not _opportunity_is_air(opportunity):
		alternates = [
			item for item in linked if item.get("transport_document") in START_GATE_ALTERNATES
		]
		if alternates:
			return any(item.get("linked_name") for item in alternates)

	required = [item for item in linked if item.get("is_required_for_start")]
	if not required:
		allowed = get_allowed_transport_documents(opportunity.get("custom_shipment_type"))
		if allowed:
			return has_any_transport_document(opportunity)
		return True
	return any(item.get("linked_name") for item in required)


def assign_opportunity_batch_on_insert(doc, _method=None) -> None:
	"""Preserve manual batch on intake; Booking/BL may fill it on later saves."""
	if not doc.meta.has_field("custom_batch_no"):
		return
	if (doc.get("custom_batch_no") or "").strip():
		return


def resolve_fcl_batch_for_opportunity(opp) -> str | None:
	"""Manual Opportunity batch, else batch from linked Booking/BL."""
	manual = (opp.get("custom_batch_no") or "").strip()
	if manual:
		return manual

	booking = (opp.get("custom_booking_confirmation") or "").strip()
	if booking and frappe.db.exists("Booking Confirmation", booking):
		batch = frappe.db.get_value("Booking Confirmation", booking, "batch_no")
		if batch and str(batch).strip().isdigit():
			return str(batch).strip()

	bl = (opp.get("custom_bill_of_lading") or "").strip()
	if bl and frappe.db.exists("Bill of Lading", bl):
		batch = frappe.db.get_value("Bill of Lading", bl, "batch_no")
		if batch and str(batch).strip().isdigit():
			return str(batch).strip()
	return None


def sync_opportunity_batch_from_transport_doc(doc, _method=None) -> None:
	"""FCL batch from Booking/BL overrides sequential batch when linked."""
	if not doc.meta.has_field("custom_batch_no"):
		return
	fcl_batch = resolve_fcl_batch_for_opportunity(doc)
	if fcl_batch:
		doc.custom_batch_no = fcl_batch
	# Once a real transport document arrives, clear the "none yet" deferral.
	if (
		doc.meta.has_field("custom_transport_docs_deferred")
		and cint(doc.get("custom_transport_docs_deferred"))
		and has_any_transport_document(doc)
	):
		doc.custom_transport_docs_deferred = 0


def get_shipment_type_flags(shipment_type: str | None) -> dict:
	"""Read Shipment Type master flags for client-side field visibility (no hardcoded names)."""
	row = get_shipment_type_record(shipment_type)
	if not row:
		return {}

	mode = (row.get("default_mode_of_transport") or "").strip()
	primary = resolve_primary_transport_document(row)
	transport_documents = get_allowed_transport_documents(shipment_type)

	return {
		"is_outbound": bool(row.get("is_outbound")),
		"uses_export_documents": bool(row.get("uses_export_documents")),
		"uses_transit_documents": bool(row.get("uses_transit_documents")),
		"uses_destination_entry": bool(row.get("uses_destination_entry")),
		"uses_container_tracking": bool(row.get("uses_container_tracking")),
		"default_mode_of_transport": mode,
		"task_flow_key": (row.get("task_flow_key") or "").strip(),
		"primary_transport_document": primary,
		"primary_transport_doctype": PRIMARY_DOC_TO_DOCTYPE.get(primary),
		"primary_transport_opp_field": PRIMARY_DOC_TO_OPP_FIELD.get(primary),
		"transport_documents": transport_documents,
		"container_tracker_mode": container_tracking_mode_for_shipment_type(shipment_type),
	}


@frappe.whitelist()
def get_shipment_type_flags_for_doc(shipment_type: str | None = None) -> dict:
	return get_shipment_type_flags(shipment_type)


def apply_project_type_from_shipment_type(project, shipment_type: str | None = None) -> None:
	"""Copy container tracker mode from Shipment Type onto Project."""
	st = shipment_type or project.get("custom_shipment_type")
	if not st:
		return

	mode = container_tracking_mode_for_shipment_type(st)
	if not mode:
		return

	if project.meta.has_field("custom_container_tracker_mode"):
		project.custom_container_tracker_mode = mode

	# Keep ERPNext project_type aligned for legacy reports and integrations.
	if project.meta.has_field("project_type"):
		project.project_type = mode


def opportunity_to_project_field_pairs() -> tuple[tuple[str, str], ...]:
	"""Scalar fields copied Opportunity → Project on create and on later sync."""
	return (
		("custom_eta", "custom_eta"),
		# Project form shows custom_expected_time_of_depatureetd; custom_etd is legacy/hidden.
		("custom_etd", "custom_expected_time_of_depatureetd"),
		("custom_etd", "custom_etd"),
		("custom_shipping_line", "custom_shipping_line"),
		("custom_vessel", "custom_vessel"),
		("custom_airline", "custom_airline"),
		("custom_shipping_order_ref", "custom_shipping_order_ref"),
		("custom_booking_ref", "custom_booking_ref"),
		("custom_handling_agent", "custom_handling_agent"),
		("custom_delivery_destination", "custom_destination_country"),
		("custom_delivery_destination", "custom_final_destination"),
		("custom_port_of_loading", "custom_port_of_loading"),
		("custom_port_of_discharge", "custom_port_of_discharge"),
		("custom_voyage_number", "custom_voyage_number"),
		("custom_cargo_cutoff", "custom_cargo_cutoff"),
		("custom_booking_confirmation", "custom_booking_confirmation"),
		("custom_bill_of_lading", "custom_bill_of_lading"),
		("custom_air_waybill", "custom_air_waybill"),
		("custom_clearance_station", "custom_clearance_station"),
		("custom_station_code", "custom_station_code"),
		("custom_client_refrence_no", "custom_client_refrence_no"),
		("custom_entry_no", "custom_entry_no"),
		("custom_consignee", "custom_consignee"),
		("custom_quantity", "custom_quantity"),
		("custom_gross_weight", "custom_gross_weight"),
		("custom_net_weight", "custom_net_weight"),
		("custom_description_of_goods", "custom_description_of_goods"),
		("custom_country_of_origin", "custom_country_of_origin"),
		("custom_cargo_type", "custom_cargo_type"),
		("custom_cargo_type_", "custom_cargo_type"),
		("custom_number_of_packages", "custom_number_of_packages"),
		("custom_package_type", "custom_package_type"),
		("custom_batch_no", "custom_batch_no"),
		("custom_weight_uom_", "custom_weight_uom"),
	)


def align_project_etd_fields(project) -> bool:
	"""Keep Project visible ETD and legacy hidden ETD in sync."""
	meta = project.meta
	visible = "custom_expected_time_of_depatureetd"
	legacy = "custom_etd"
	has_visible = meta.has_field(visible)
	has_legacy = meta.has_field(legacy)
	if not has_visible and not has_legacy:
		return False

	visible_val = project.get(visible) if has_visible else None
	legacy_val = project.get(legacy) if has_legacy else None
	value = visible_val or legacy_val
	if value in (None, ""):
		return False

	changed = False
	if has_visible and project.get(visible) != value:
		project.set(visible, value)
		changed = True
	if has_legacy and project.get(legacy) != value:
		project.set(legacy, value)
		changed = True
	return changed


def copy_opportunity_scalars_to_project(project, opp, *, only_empty: bool = True) -> bool:
	"""Copy filled Opportunity scalars onto a linked Project."""
	meta = project.meta
	changed = False

	for src_field, dest_field in opportunity_to_project_field_pairs():
		if not meta.has_field(dest_field) or not opp.meta.has_field(src_field):
			continue
		if dest_field == "custom_batch_no":
			value = (opp.get("custom_batch_no") or "").strip() or resolve_fcl_batch_for_opportunity(opp)
		else:
			value = opp.get(src_field)
		if value in (None, ""):
			continue
		if only_empty and project.get(dest_field):
			continue
		if project.get(dest_field) != value:
			project.set(dest_field, value)
			changed = True

	if align_project_etd_fields(project):
		changed = True

	return changed


def get_required_intake_documents(shipment_type: str | None) -> list[dict]:
	"""Mandatory Document Type rows from Shipment Type.required_documents."""
	if not shipment_type or not frappe.db.exists("Shipment Type", shipment_type):
		return []
	meta = frappe.get_meta("Shipment Type")
	if not meta.has_field("required_documents"):
		return []

	st = frappe.get_doc("Shipment Type", shipment_type)
	out: list[dict] = []
	for row in st.get("required_documents") or []:
		if not row.get("document_type"):
			continue
		if row.get("is_mandatory") in (0, "0", False):
			continue
		out.append(
			{
				"document_type": row.document_type,
				"notes": row.get("notes") or "",
			}
		)
	return out


def evaluate_start_shipment_readiness(opportunity_name: str, doc=None) -> dict:
	"""Check primary transport doc + required documents uploaded & verified.

	Save hooks pass ``doc``: the database still holds the previous version there,
	so re-reading it would judge readiness on the documents before this save.
	"""
	from cgm_shipping.cgm_worldwide_shipping.customizations.documents import (
		document_types_match,
		get_opportunity_documents_field,
		is_shipment_document_verified,
		primary_attachment,
	)

	frappe.has_permission("Opportunity", ptype="read", doc=opportunity_name, throw=True)
	opp = doc or frappe.get_doc("Opportunity", opportunity_name)
	shipment_type = opp.get("custom_shipment_type")
	flags = get_shipment_type_flags(shipment_type)

	blockers: list[str] = []
	missing_docs: list[str] = []
	unverified_docs: list[str] = []

	if not shipment_type:
		blockers.append(_("Select a Shipment Type before starting the shipment."))

	transport_documents = get_transport_documents_with_links(opp)
	deferred = transport_documents_deferred(opp)
	if not has_required_transport_documents(opp):
		if not _opportunity_is_air(opp):
			alternates = [
				item["transport_document"]
				for item in transport_documents
				if item.get("transport_document") in START_GATE_ALTERNATES
			]
		else:
			alternates = []
		if len(alternates) >= 2:
			blockers.append(
				_("Link Bill of Lading or Booking Confirmation (whichever was provided first).")
			)
		else:
			missing_transport = [
				item["transport_document"]
				for item in transport_documents
				if item.get("is_required_for_start") and not item.get("linked_name")
			]
			has_bl_or_awb = any(
				item.get("transport_document") in {"Bill of Lading", "Air Waybill"}
				and item.get("linked_name")
				for item in transport_documents
			)
			if has_bl_or_awb:
				missing_transport = [
					label for label in missing_transport if label != "Booking Confirmation"
				]
			if missing_transport:
				blockers.append(
					_("Link required transport document(s): {0}").format(
						", ".join(missing_transport)
					)
				)
			elif transport_documents:
				blockers.append(_("Attach at least one transport document to this shipment."))

	docs_field = get_opportunity_documents_field()
	uploaded_rows = list(opp.get(docs_field) or []) if docs_field else []

	for req in get_required_intake_documents(shipment_type):
		doc_type = req["document_type"]
		matched = [
			row
			for row in uploaded_rows
			if document_types_match(row.get("document_type"), doc_type)
		]
		with_file = [row for row in matched if primary_attachment(row)]
		if not with_file:
			missing_docs.append(doc_type)
			continue
		if not any(is_shipment_document_verified(row) for row in with_file):
			unverified_docs.append(doc_type)

	if missing_docs:
		blockers.append(
			_("Upload required document(s): {0}").format(", ".join(missing_docs))
		)
	if unverified_docs:
		blockers.append(
			_("Verify required document(s): {0}").format(", ".join(unverified_docs))
		)

	existing_project = None
	if frappe.get_meta("Project").has_field("custom_source_opportunity"):
		existing_project = frappe.db.get_value(
			"Project", {"custom_source_opportunity": opportunity_name}, "name"
		)

	return {
		"ok": not blockers,
		"blockers": blockers,
		"missing_documents": missing_docs,
		"unverified_documents": unverified_docs,
		"primary_transport_document": flags.get("primary_transport_document"),
		"primary_transport_doctype": flags.get("primary_transport_doctype"),
		"primary_transport_opp_field": flags.get("primary_transport_opp_field"),
		"transport_documents": transport_documents,
		"primary_linked": has_any_transport_document(opp),
		"transport_docs_linked": has_any_transport_document(opp),
		"required_transport_linked": has_required_transport_documents(opp),
		"transport_docs_deferred": deferred,
		"existing_project": existing_project,
		"workflow_state": opp.get("workflow_state"),
		"mode_of_transport": (opp.get("custom_mode_of_transport") or flags.get("default_mode_of_transport") or ""),
		"is_air": _opportunity_is_air(opp),
		"has_bl_or_awb": bool(
			(opp.get("custom_bill_of_lading") or "").strip()
			or (opp.get("custom_air_waybill") or "").strip()
		),
	}


@frappe.whitelist()
def set_transport_docs_deferred(opportunity: str, deferred: int | str = 1) -> dict:
	"""Mark / clear 'none provided yet' without bumping modified (avoids form conflicts)."""
	from cgm_shipping.cgm_worldwide_shipping.customizations.opportunity_intake_wizard import (
		STAGE_AWAITING_PRIMARY,
		STAGE_AUTHORIZATION,
		STAGE_DOCUMENTS,
		build_intake_wizard_html,
		sync_opportunity_intake_stage,
	)

	if not opportunity or not frappe.db.exists("Opportunity", opportunity):
		frappe.throw(_("Opportunity not found."))
	frappe.has_permission("Opportunity", ptype="write", doc=opportunity, throw=True)

	if not frappe.get_meta("Opportunity").has_field("custom_transport_docs_deferred"):
		frappe.throw(
			_("Missing field Custom Transport Docs Deferred - run bench migrate."),
			title=_("Migrate required"),
		)

	deferred_flag = 1 if cint(deferred) else 0
	opp = frappe.get_doc("Opportunity", opportunity)
	if deferred_flag and has_any_transport_document(opp):
		frappe.throw(
			_("A transport document is already linked. Clear it first if you need to defer.")
		)

	# Do not bump ``modified`` — Desk form still holds the previous timestamp.
	frappe.db.set_value(
		"Opportunity",
		opportunity,
		"custom_transport_docs_deferred",
		deferred_flag,
		update_modified=False,
	)
	opp.custom_transport_docs_deferred = deferred_flag
	sync_opportunity_intake_stage(opp)

	stage_updates: dict = {}
	if opp.meta.has_field("custom_intake_stage"):
		stage_updates["custom_intake_stage"] = opp.get("custom_intake_stage") or STAGE_AWAITING_PRIMARY
	if opp.meta.has_field("custom_primary_doc_linked"):
		stage_updates["custom_primary_doc_linked"] = cint(opp.get("custom_primary_doc_linked"))
	if opp.meta.has_field("custom_uses_container_tracking"):
		stage_updates["custom_uses_container_tracking"] = cint(
			opp.get("custom_uses_container_tracking")
		)
	if stage_updates:
		frappe.db.set_value("Opportunity", opportunity, stage_updates, update_modified=False)

	readiness = evaluate_start_shipment_readiness(opportunity)
	stage = (opp.get("custom_intake_stage") or STAGE_DOCUMENTS).strip()
	if stage not in (STAGE_AWAITING_PRIMARY, STAGE_DOCUMENTS, STAGE_AUTHORIZATION):
		stage = STAGE_DOCUMENTS if deferred_flag else STAGE_AWAITING_PRIMARY

	return {
		"deferred": deferred_flag,
		"stage": stage,
		"primary_doc_linked": cint(opp.get("custom_primary_doc_linked")),
		"readiness": readiness,
		"html": build_intake_wizard_html(stage, readiness),
	}


@frappe.whitelist()
def get_start_shipment_readiness(opportunity: str) -> dict:
	return evaluate_start_shipment_readiness(opportunity)


@frappe.whitelist()
def start_shipment_from_opportunity(opportunity: str) -> str:
	"""Gate + create Project (Start Shipment)."""
	from cgm_shipping.cgm_worldwide_shipping.customizations.constants import (
		APPROVED_WORKFLOW_STATE,
	)
	from cgm_shipping.cgm_worldwide_shipping.customizations.project import (
		create_project_from_opportunity,
	)

	readiness = evaluate_start_shipment_readiness(opportunity)
	if readiness.get("existing_project"):
		return readiness["existing_project"]

	if not readiness["ok"]:
		frappe.throw(
			"<br>".join(readiness["blockers"]),
			title=_("Cannot Start Shipment"),
		)

	opp = frappe.get_doc("Opportunity", opportunity)
	if opp.get("workflow_state") and opp.workflow_state != APPROVED_WORKFLOW_STATE:
		frappe.throw(
			_(
				"Opportunity must be <b>Approved</b> before starting the shipment "
				"(current: {0})."
			).format(opp.workflow_state)
		)

	return create_project_from_opportunity(opportunity)


def seed_required_documents_on_opportunity(doc, _method=None) -> None:
	"""Ensure Clients Documents has a row for each Shipment Type required document."""
	from cgm_shipping.cgm_worldwide_shipping.customizations.documents import (
		document_types_match,
		get_opportunity_documents_field,
	)

	shipment_type = doc.get("custom_shipment_type")
	if not shipment_type:
		return

	docs_field = get_opportunity_documents_field()
	if not docs_field or not doc.meta.has_field(docs_field):
		return

	required = get_required_intake_documents(shipment_type)
	if not required:
		return

	existing = list(doc.get(docs_field) or [])
	for req in required:
		doc_type = req["document_type"]
		if any(document_types_match(row.get("document_type"), doc_type) for row in existing):
			continue
		row = doc.append(docs_field, {"document_type": doc_type, "status": "Missing"})
		existing.append(row)


def keep_customer_in_opportunity_title(doc, _method=None) -> None:
	"""The Opportunity title names the customer, never the container count.

	Opportunities turned up on production titled "8 x 20FT" or "10 x 40FT" - the
	container summary copied off the Bill of Lading - instead of the company. The
	customer link itself was always right; only the title was wrong.

	Two things let it persist unseen. ERPNext fills the title from the customer
	**only when it is empty** (`if not self.title`), so one bad value was permanent.
	And this app hides the field on the form, so nobody could see it to correct it.

	What wrote it was never found: on production there is no Client Script, no
	Server Script, no Property Setter on the field, and the live DocField carries
	no `options`, `default` or `fetch_from`, so Frappe's `set_title_field` template
	path cannot fire either. It was intermittent rather than systematic - on 15
	October one Opportunity broke while the three created after it were fine.

	So this does not try to name the cause. It restores the invariant on every
	save, after ERPNext has had its turn, which holds whatever did it.

	Deliberately narrow: it acts only when the title is **exactly** the record's own
	quantity string. A title somebody typed is left alone, and so is one that
	already names the customer.
	"""
	if not doc.meta.has_field("custom_quantity"):
		return

	quantity = (doc.get("custom_quantity") or "").strip()
	if not quantity:
		return

	title = (doc.get("title") or "").strip()
	if title != quantity:
		return

	customer = (doc.get("customer_name") or doc.get("party_name") or "").strip()
	if not customer:
		# Nothing better to use. Leaving the quantity beats blanking the title,
		# which would make the row read as its document ID instead.
		return

	doc.title = customer
