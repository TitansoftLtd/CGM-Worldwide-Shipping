function configure_project_document_grid(frm) {
	const grid = frm.fields_dict.custom_shipment_documents?.grid;
	if (!grid) {
		return;
	}

	if (cgm_has_shipment_document_versioning()) {
		let changed = false;
		const draft_field = cgm_draft_document_field();
		for (const row of frm.doc.custom_shipment_documents || []) {
			const draft = draft_field ? row[draft_field] : null;
			if (draft_field && !draft && !row.final_attachment && row.attachment) {
				if (row.status === "Missing") {
					row.attachment = "";
					changed = true;
					continue;
				}
				row[draft_field] = row.attachment;
				changed = true;
			}
			const next_draft = draft_field ? row[draft_field] : null;
			if (next_draft || row.final_attachment) {
				row.attachment = row.final_attachment || next_draft || row.attachment;
			} else if (row.attachment) {
				row.attachment = "";
				changed = true;
			}
		}
		if (changed) {
			frm.refresh_field("custom_shipment_documents");
		}
	}

	cgm_configure_shipment_document_grid(grid);
	cgm_sync_shipment_document_rows_on_refresh(frm, "custom_shipment_documents");
}

function configure_project_status_fields(frm) {
	cgm_configure_project_status_fields(frm);
	cgm_configure_document_status_grids(frm);
	cgm_configure_permit_status_grids(frm);
}

const WORKFLOW_COLOURS = {
	Success: "green",
	Warning: "orange",
	Danger: "red",
	Primary: "blue",
	Inverse: "black",
	Info: "light-blue",
};

function configure_project_container_grid(frm) {
	const grid = frm.fields_dict.custom_container_information?.grid;
	if (!grid) {
		return;
	}
	if (!frm.doc.name || frm.is_new()) {
		return;
	}
	if (frm._cgm_container_modes_loaded === frm.doc.name) {
		return;
	}
	frappe.call({
		method:
			"cgm_shipping.cgm_worldwide_shipping.doctype.container_tracker.container_tracker.get_containers_for_project",
		args: { project: frm.doc.name },
		callback(r) {
			if (r.exc || frm.doc.name !== frm._cgm_container_modes_loading) {
				return;
			}
			// update_docfield_property does nothing while the rows are unbuilt, so
			// marking this loaded here would hide nothing and never be retried -
			// the column then stayed wrong until the page was reloaded.
			if (!grid.grid_rows) {
				frm._cgm_container_modes_loading = null;
				return;
			}
			const modes = new Set((r.message || []).map((row) => row.container_mode).filter(Boolean));
			const hideCharges =
				modes.size === 1 && modes.has("Export");
			["demurrage_days"].forEach((fieldname) => {
				try {
					grid.update_docfield_property(fieldname, "hidden", hideCharges ? 1 : 0);
				} catch (e) {
					// Not a column of this grid; nothing to hide.
				}
			});
			frm._cgm_container_modes_loaded = frm.doc.name;
		},
	});
	frm._cgm_container_modes_loading = frm.doc.name;
}

function project_has_containers(frm) {
	return (frm.doc.custom_container_information || []).some(
		(row) => (row.container_number || "").trim()
	);
}

function project_ata_value(frm) {
	return frm.doc.custom_actual_time_of_arrival_ata || frm.doc.custom_ata || null;
}

function project_supports_container_allocation(frm) {
	if (frm.doc.custom_mode_of_transport !== "Sea") {
		return false;
	}
	return Boolean(
		frm.doc.custom_port_arrival_confirmed ||
			project_has_containers(frm) ||
			(frm.doc.custom_container_information || []).length
	);
}

const CGM_PROJECT_ACTIONS = __("Actions");

function schedule_project_inner_actions_menu(frm) {
	if (frm.is_new()) {
		return;
	}
	const run = () => build_project_inner_actions_menu(frm);
	[0, 50, 200, 500, 800, 1200, 2000].forEach((delay) => setTimeout(run, delay));
	$(frm.wrapper)
		.off("render_complete.cgm_proj_inner_actions")
		.on("render_complete.cgm_proj_inner_actions", () => setTimeout(run, 50));
}

function project_workflow_transition_allowed(transition, frm) {
	const user = frappe.session.user;
	if (!frappe.user_roles.includes(transition.allowed)) {
		return false;
	}
	return (
		user === "Administrator" ||
		transition.allow_self_approval ||
		user !== frm.doc.owner
	);
}

function add_project_inner_action(frm, label, fn) {
	frm.add_custom_button(__(label), fn, CGM_PROJECT_ACTIONS);
}

async function append_project_attachment_actions(frm) {
	const state = frm.__cgm_attachment_state_promise
		? await frm.__cgm_attachment_state_promise
		: {};
	if (state.can_send) {
		const label =
			state.profiles?.length === 1
				? state.profiles[0].send_button_label
				: __("Send for Review");
		add_project_inner_action(frm, label, () =>
			cgm_shipping.attachment_approval.open_send_dialog(frm)
		);
	}
	if (state.can_review) {
		const label =
			state.profiles?.find((profile) => profile.pending_count)?.review_button_label ||
			__("Review Documents");
		add_project_inner_action(frm, label, () =>
			cgm_shipping.attachment_approval.open_review_dialog(frm)
		);
	}
}

async function build_project_inner_actions_menu(frm) {
	if (cur_frm !== frm || frm.is_new() || frm.doc.__unsaved) {
		return;
	}

	// The menu is requested many times per load. Rebuilding it for the same document state
	// only makes the buttons blink, so stop when it is already showing.
	const d = frm.doc;
	const state_key = JSON.stringify([d.name, d.modified, d.workflow_state, d.status, d.docstatus]);
	const $built = frm.page.get_inner_group_button?.(CGM_PROJECT_ACTIONS);
	if (
		state_key === frm._cgm_proj_actions_state_key &&
		$built?.length &&
		$built.find(".dropdown-item").length
	) {
		return;
	}

	// Single inner-toolbar Actions menu — hide page-header Actions (workflow / attachments).
	frm.page.clear_actions_menu();
	frm.page.hide_actions_menu();
	// Frappe hides the primary button when there is nothing to save. Unhiding it
	// unconditionally showed an empty black button, so only show one that has a label.
	if (frm.page.btn_primary && (frm.page.btn_primary.text() || "").trim()) {
		frm.page.btn_primary.removeClass("hide");
	}
	frm.page.clear_secondary_action();

	const transitions = await frappe.workflow.get_transitions(frm.doc);
	transitions.forEach((transition) => {
		if (!project_workflow_transition_allowed(transition, frm)) {
			return;
		}
		add_project_inner_action(frm, transition.action, () => {
			if (
				frappe.workflow?.workflows?.[frm.doctype]?.enable_action_confirmation
			) {
				frappe.confirm(__("Are you sure you want to {0}?", [transition.action]), () =>
					frm.states?.handle_workflow_action(transition)
				);
				return;
			}
			frm.states?.handle_workflow_action(transition);
		});
	});

	await append_project_attachment_actions(frm);
	frm._cgm_proj_actions_state_key = state_key;
}

function mount_port_arrival_confirmation_button(frm) {
	const on_confirm = () => {
		const confirmMessage = __(
			"Confirm that the shipment has arrived at the port? ATA will be saved on the Project and all Container Trackers will be created/updated."
		);
		const submit = (ata) => {
			if (!ata) {
				frappe.msgprint({
					title: __("ATA required"),
					message: __("Enter the Actual Time of Arrival (ATA) before confirming."),
					indicator: "orange",
				});
				return;
			}
			frappe.call({
				method:
					"cgm_shipping.cgm_worldwide_shipping.customizations.container_tracker.confirm_shipment_arrival_at_port",
				args: { project_name: frm.doc.name, ata: ata },
				freeze: true,
				freeze_message: __("Creating container trackers..."),
				callback(r) {
					if (r.exc) {
						return;
					}
					frm.reload_doc();
					const count = r.message?.tracker_count || 0;
					const savedAta = r.message?.ata || ata;
					frappe.show_alert({
						message: __(
							"Port arrival confirmed - ATA {0} saved on Project and {1} container tracker(s).",
							[savedAta, count]
						),
						indicator: "green",
					});
				},
			});
		};

		frappe.prompt(
			[
				{
					fieldname: "ata",
					fieldtype: "Date",
					label: __("Actual Time of Arrival (ATA)"),
					description: __(
						"This date is written to the Project ATA field and to every Container Tracker for this shipment."
					),
					default: project_ata_value(frm) || frappe.datetime.get_today(),
					reqd: 1,
				},
			],
			(values) => {
				frappe.confirm(confirmMessage, () => submit(values.ata));
			},
			__("Confirm Port Arrival")
		);
	};

	frm.add_custom_button(__("Confirm Shipment Arrival at the Port"), on_confirm, CGM_PROJECT_ACTIONS);
}

function setup_port_arrival_confirmation_button(frm) {
	if (frm.is_new() || !frm.doc.name) {
		return;
	}
	if (frm.doc.custom_mode_of_transport !== "Sea") {
		return;
	}
	if (frm.doc.custom_port_arrival_confirmed) {
		return;
	}

	if (project_has_containers(frm)) {
		mount_port_arrival_confirmation_button(frm);
		return;
	}

	frappe.call({
		method:
			"cgm_shipping.cgm_worldwide_shipping.customizations.container_tracker.project_can_confirm_port_arrival",
		args: { project: frm.doc.name },
		callback(r) {
			if (r.exc || !r.message?.can_confirm || frm.doc.name !== frm.docname) {
				return;
			}
			mount_port_arrival_confirmation_button(frm);
		},
	});
}

function setup_cancel_project_button(frm) {
	// ERPNext's "Set Project Status" writes the status straight onto every task,
	// so choosing Completed closed a shipment past every completion gate and never
	// created its Container Trackers (PROJ-0037). Only cancelling is offered; the
	// server refuses Completed as well.
	frm.remove_custom_button(__("Set Project Status"), __("Actions"));
	if (frm.is_new() || !frm.doc.name || frm.doc.status === "Cancelled") {
		return;
	}

	add_project_inner_action(frm, "Cancel Project and Tasks", () => {
		frappe.confirm(
			__("Set this project and all of its tasks to {0}?", [__("Cancelled").bold()]),
			() => {
				frappe
					.xcall("erpnext.projects.doctype.project.project.set_project_status", {
						project: frm.doc.name,
						status: "Cancelled",
					})
					.then(() => frm.reload_doc());
			}
		);
	});
}

function setup_create_container_allocation_button(frm) {
	if (frm.is_new() || !frm.doc.name || !project_supports_container_allocation(frm)) {
		return;
	}

	frm.add_custom_button(
		__("Create Container Allocation"),
		() => open_project_create_allocation_dialog(frm.doc.name),
		__("Actions")
	);
}

function open_project_create_allocation_dialog(project) {
	frappe.call({
		method:
			"cgm_shipping.cgm_worldwide_shipping.customizations.container_allocation.get_container_allocation_defaults",
		args: { project },
		freeze: true,
		callback(r) {
			if (r.exc) {
				return;
			}
			const payload = r.message || {};
			const containers = payload.containers || [];
			if (!containers.length) {
				frappe.msgprint(
					__(
						"No unallocated containers on this project. Containers already on an allocation stay there until you move them from Container Allocation (Allocate Remaining / Move Containers)."
					)
				);
				return;
			}

			const dialog = new frappe.ui.Dialog({
				title: __("Create Container Allocation"),
				fields: [
					{
						fieldname: "help",
						fieldtype: "HTML",
						options: `<div class="text-muted" style="margin-bottom: var(--margin-sm);">
							${__("Unallocated containers")}: <b>${containers.length}</b>
							${
								payload.bill_of_lading
									? " · " + __("BL") + ": " + frappe.utils.escape_html(payload.bill_of_lading)
									: ""
							}
						</div>`,
					},
					{
						fieldname: "container_trackers",
						fieldtype: "MultiCheck",
						label: __("Containers"),
						reqd: 1,
						columns: 1,
						options: containers.map((c) => ({
							label: `${c.container_number || c.container_tracker}${
								c.cargo_size ? " · " + c.cargo_size : ""
							}`,
							value: c.container_tracker,
							checked: 1,
						})),
					},
					{
						fieldname: "transporter",
						fieldtype: "Link",
						label: __("Transporter"),
						options: "Supplier",
						reqd: 1,
						get_query: () => ({ filters: { is_transporter: 1 } }),
					},
					{
						fieldname: "trucks_booked",
						fieldtype: "Int",
						label: __("Number of Trucks Booked"),
						default: containers.length,
					},
				],
				primary_action_label: __("Create & Submit"),
				primary_action(values) {
					const trackers = values.container_trackers || [];
					if (!trackers.length) {
						frappe.msgprint(__("Select at least one container."));
						return;
					}
					frappe.call({
						method:
							"cgm_shipping.cgm_worldwide_shipping.customizations.container_allocation.create_allocation_for_containers",
						args: {
							project,
							transporter: values.transporter,
							container_trackers: trackers,
							trucks_booked: values.trucks_booked || trackers.length,
							submit: 1,
						},
						freeze: true,
						freeze_message: __("Creating allocation…"),
						callback(res) {
							if (res.exc) {
								return;
							}
							dialog.hide();
							frappe.show_alert({
								message: res.message?.message || __("Allocation created."),
								indicator: "green",
							});
							if (res.message?.name) {
								frappe.set_route("Form", "Container Allocation", res.message.name);
							}
						},
					});
				},
			});
			dialog.show();
		},
	});
}

function is_clearance_project(frm) {
	return ["Sea", "Air", "Road"].includes(frm.doc.custom_mode_of_transport);
}

function open_project_clearance_tasks(frm) {
	if (!frm.doc.name || frm.is_new()) {
		return;
	}
	frappe.call({
		method:
			"cgm_shipping.cgm_worldwide_shipping.customizations.workflow_tasks.get_project_workflow_flow_keys_api",
		args: { project: frm.doc.name },
		callback(r) {
			const flowKeys = (r.message || []).filter(Boolean);
			frappe.route_options = {
				project: frm.doc.name,
				status: ["in", ["Open", "Working", "Pending Review", "Overdue", "Completed"]],
			};
			if (flowKeys.length === 1) {
				frappe.route_options.custom_task_flow_key = flowKeys[0];
			} else if (flowKeys.length > 1) {
				frappe.route_options.custom_task_flow_key = ["in", flowKeys];
			}
			frappe.set_route("List", "Task");
		},
	});
}

function sync_consignee_from_customer(frm) {
	if (!frm.doc.customer || !frm.fields_dict.custom_consignee) {
		return;
	}
	frappe.db.get_value("Customer", frm.doc.customer, "customer_name", (values) => {
		frm.set_value("custom_consignee", values?.customer_name || frm.doc.customer);
	});
}

function setup_customer_batch_autocomplete(frm) {
	const fieldname = "custom_batch_no";
	if (!frm.fields_dict[fieldname] || !frm.doc.customer) {
		return;
	}
	frappe.call({
		method:
			"cgm_shipping.cgm_worldwide_shipping.doctype.bill_of_lading.bill_of_lading.get_customer_batch_numbers",
		args: { customer: frm.doc.customer },
		callback(r) {
			const options = (r.message || []).join("\n");
			frm.set_df_property(fieldname, "options", options);
			const df = frm.get_field(fieldname)?.df;
			if (df && df.fieldtype === "Data") {
				frm.set_df_property(fieldname, "fieldtype", "Autocomplete");
			}
			frm.set_df_property(fieldname, "read_only", 0);
			frm.refresh_field(fieldname);
		},
	});
}

function toggle_project_transport_reference_fields(frm) {
	const transportToggle = cgm_shipping.transport_reference.toggle(frm, {
		air_waybill: "custom_awb_number",
		bill_of_lading: "custom_bill_of_lading",
		container_table: "custom_container_information",
	});
	const cargoTypeToggle = cgm_shipping.transport_reference.toggle_cargo_type(frm, {
		booking_confirmation: "custom_booking_confirmation",
	});
	toggle_project_cargo_fields(frm);
	return Promise.all([transportToggle, cargoTypeToggle]).then(([category]) => {
		toggle_project_document_stage_fields(frm, category);
	});
}

function project_cargo_type_code(frm) {
	return (frm.doc.custom_cargo_type || "").trim().toUpperCase();
}

function project_is_air(frm) {
	const mode = String(frm.doc.custom_mode_of_transport || "").trim().toLowerCase();
	if (mode === "air") {
		return true;
	}
	return String(frm.doc.custom_shipment_type || "").trim().toLowerCase().startsWith("air");
}

function toggle_project_cargo_fields(frm) {
	const is_lcl = project_cargo_type_code(frm) === "LCL";
	const is_air = project_is_air(frm);
	const show_fcl = !is_lcl && !is_air;
	const show_packages = cgm_shipping.package_visibility.should_show(frm);
	const showRequestedCargo = show_fcl && !frm.doc.custom_bill_of_lading;

	[
		["custom_requested_cargo_quantity", showRequestedCargo],
		["custom_number_of_packages", show_packages],
		["custom_package_type", show_packages],
	].forEach(([fieldname, show]) => {
		if (!frm.fields_dict[fieldname]) {
			return;
		}
		frm.set_df_property(fieldname, "hidden", show ? 0 : 1);
	});

	if (frm.fields_dict.custom_booking_confirmation) {
		const showBooking = Boolean(frm.doc.custom_booking_confirmation);
		frm.set_df_property("custom_booking_confirmation", "depends_on", "eval:doc.custom_booking_confirmation");
		frm.set_df_property("custom_booking_confirmation", "hidden", showBooking ? 0 : 1);
		frm.toggle_display("custom_booking_confirmation", showBooking);
	}
	if (frm.fields_dict.custom_cargo_type) {
		frm.set_df_property("custom_cargo_type", "hidden", 0);
	}

	if (showRequestedCargo) {
		frm.refresh_field("custom_requested_cargo_quantity");
	}
	if (show_packages) {
		frm.refresh_field("custom_number_of_packages");
		frm.refresh_field("custom_package_type");
	}
}

function toggle_project_document_stage_fields(frm, category) {
	const hasBillOfLading = Boolean(frm.doc.custom_bill_of_lading);
	if (category !== "sea") {
		return;
	}

	const is_lcl = project_cargo_type_code(frm) === "LCL";
	const showBookingCargo = !hasBillOfLading && !is_lcl;
	const showContainerSection = hasBillOfLading || is_lcl;
	const showContainers = hasBillOfLading && !is_lcl;

	[
		["custom_section_break_yqqmp", hasBillOfLading],
		["custom_bill_of_lading", hasBillOfLading],
		["custom_section_break_amabs", showContainerSection],
		["custom_container_information", showContainers],
		["custom_section_break_is8hz", showBookingCargo],
		["custom_requested_cargo_quantity", showBookingCargo],
	].forEach(([fieldname, show]) => {
		if (frm.fields_dict[fieldname]) {
			frm.toggle_display(fieldname, show);
		}
	});
}

function setup_add_bill_of_lading_button(frm) {
	frm.remove_custom_button(__("Add Bill of Lading"), __("Shipment"));
	frm.remove_custom_button(__("Add Bill of Lading"), __("Actions"));
	frm.remove_custom_button(__("Add Booking Confirmation"), __("Actions"));
	frm.remove_custom_button(__("Add Air Waybill"), __("Actions"));
	if (frm.is_new() || !frm.doc.name) {
		return;
	}

	// Air shipments take an Air Waybill where sea shipments take a Bill of Lading.
	const is_air = project_is_air(frm);
	if (is_air && frm.fields_dict.custom_air_waybill && !frm.doc.custom_air_waybill) {
		frm.add_custom_button(
			__("Add Air Waybill"),
			() => open_air_waybill_from_project(frm),
			__("Actions")
		);
	}

	if (!is_air && !frm.doc.custom_bill_of_lading) {
		frm.add_custom_button(
			__("Add Bill of Lading"),
			() => open_bill_of_lading_from_project(frm),
			__("Actions")
		);
	}
	if (
		frm.fields_dict.custom_booking_confirmation &&
		!frm.doc.custom_booking_confirmation
	) {
		frm.add_custom_button(
			__("Add Booking Confirmation"),
			() => open_booking_confirmation_from_project(frm),
			__("Actions")
		);
	}
}

function open_bill_of_lading_from_project(frm) {
	const opportunity = frm.doc.custom_source_opportunity;
	if (opportunity) {
		localStorage.setItem("cgm_return_opportunity", opportunity);
		localStorage.setItem("cgm_bl_seed_opportunity", opportunity);
	}

	cgm_shipping.transport_reference
		.usable_booking(frm.doc.custom_booking_confirmation)
		.then((booking) => {
			frappe.route_options = {
				linked_opportunity: opportunity || undefined,
				booking_confirmation: booking || undefined,
				customer: frm.doc.customer || undefined,
				shipment_type: frm.doc.custom_shipment_type || undefined,
				client_refrence_no: frm.doc.custom_client_refrence_no || undefined,
				cargo_type: frm.doc.custom_cargo_type || undefined,
				batch_no: frm.doc.custom_batch_no || undefined,
			};
			frappe.model.with_doctype("Bill of Lading", () => {
				frappe.new_doc("Bill of Lading");
			});
		});
}

function open_air_waybill_from_project(frm) {
	const opportunity = frm.doc.custom_source_opportunity;
	if (opportunity) {
		// Same hand-off as Add Bill of Lading: the form is prefilled from the Opportunity
		// and the user comes back to it after submitting.
		localStorage.setItem("cgm_return_opportunity", opportunity);
		localStorage.setItem("cgm_awb_seed_opportunity", opportunity);
	}

	// What the Project already holds wins; the Opportunity fills any gaps on the form.
	const route_options = {
		linked_opportunity: opportunity || undefined,
		customer: frm.doc.customer || undefined,
		shipment_type: frm.doc.custom_shipment_type || undefined,
		client_reference_no: frm.doc.custom_client_refrence_no || undefined,
		airline: frm.doc.custom_airline || undefined,
		eta: frm.doc.custom_eta || undefined,
		etd: frm.doc.custom_etd || frm.doc.custom_expected_time_of_depatureetd || undefined,
		weight_uom: frm.doc.custom_weight_uom || undefined,
		net_weight: frm.doc.custom_net_weight || undefined,
		gross_weight: frm.doc.custom_gross_weight || undefined,
		number_of_packages: frm.doc.custom_number_of_packages || undefined,
		package_type: frm.doc.custom_package_type || undefined,
		description: frm.doc.custom_description_of_goods || undefined,
	};
	Object.keys(route_options).forEach((key) => {
		if (route_options[key] === undefined) {
			delete route_options[key];
		}
	});
	frappe.route_options = route_options;
	frappe.model.with_doctype("Air Waybill", () => {
		frappe.new_doc("Air Waybill");
	});
}

function open_booking_confirmation_from_project(frm) {
	const opportunity = frm.doc.custom_source_opportunity;
	if (opportunity) {
		localStorage.setItem("cgm_return_opportunity", opportunity);
	}

	frappe.route_options = {
		linked_opportunity: opportunity || undefined,
		customer: frm.doc.customer || undefined,
		shipment_type: frm.doc.custom_shipment_type || undefined,
		client_reference_no: frm.doc.custom_client_refrence_no || undefined,
	};
	frappe.model.with_doctype("Booking Confirmation", () => {
		frappe.new_doc("Booking Confirmation");
	});
}

function project_clearance_indicator(doc) {
	const status = doc.custom_shipment_status;
	if (!status) return null;
	let colour = frappe.utils.guess_colour(status);
	const wf = locals["Workflow State"] && locals["Workflow State"][status];
	if (wf && wf.style && WORKFLOW_COLOURS[wf.style]) {
		colour = WORKFLOW_COLOURS[wf.style];
	}
	return [__(status), colour];
}

function ensure_project_form_layout_visible(frm) {
	if (!frm?.layout?.wrapper || frm.is_new()) {
		return;
	}
	const visible_controls = frm.layout.wrapper.find(".frappe-control:not(.hide-control)").length;
	if (visible_controls > 0) {
		return;
	}
	frm.layout.doc = frm.doc;
	if (typeof frm.layout.refresh === "function") {
		frm.layout.refresh(frm.doc);
	}
	frm.layout.wrapper.find(".form-section").each(function () {
		const $section = $(this);
		if ($section.find(".frappe-control").length) {
			$section.removeClass("empty-section").addClass("visible-section");
		}
	});
	(frm.layout.tabs || []).forEach((tab) => {
		if (tab.toggle) {
			tab.toggle(true);
		}
	});
	const tabs = frm.layout.tabs || [];
	const has_active = tabs.some((tab) => tab.is_active?.());
	if (!has_active) {
		const first_visible = tabs.find((tab) => !tab.is_hidden?.());
		first_visible?.set_active?.();
	}
	const after_fix = frm.layout.wrapper.find(".frappe-control:not(.hide-control)").length;
	if (!after_fix) {
		console.warn("CGM Project form still has no visible fields after layout recovery", frm.doc.name);
	}
}

// Collapse the burst of `refresh` events a single form load produces. Tasks and
// container trackers change independently of the Project, so this is a short
// staleness window rather than a revision key — anything that knows the data moved
// (realtime event, post-action callbacks) passes force to bypass it.
const TRACKING_DASHBOARD_MIN_INTERVAL_MS = 5000;

function render_shipment_progress_chart(frm, { force = false } = {}) {
	const field = frm.get_field("custom_shipment_progress_html");
	if (!field || !frm.doc.name) {
		return;
	}
	frappe.require("/assets/cgm_shipping/css/project_tracking.css");

	const now = new Date().getTime();
	if (frm.__cgm_tracking_project !== frm.doc.name) {
		frm.__cgm_tracking_project = frm.doc.name;
		frm.__cgm_tracking_fetched_at = 0;
		frm.__cgm_tracking_payload = null;
	}

	const skip_fetch =
		!force &&
		(frm.__cgm_tracking_inflight ||
			now - (frm.__cgm_tracking_fetched_at || 0) < TRACKING_DASHBOARD_MIN_INTERVAL_MS);
	if (skip_fetch) {
		// A form refresh repaints the HTML field, so always redraw — just from the
		// payload we already have instead of hitting the server again.
		if (frm.__cgm_tracking_payload) {
			paint_shipment_progress_chart(frm, field, frm.__cgm_tracking_payload);
		}
		return;
	}

	frm.__cgm_tracking_inflight = true;
	frm.__cgm_tracking_fetched_at = now;
	frappe.call({
		method: "cgm_shipping.cgm_worldwide_shipping.customizations.project_layout.get_project_tracking_dashboard",
		args: { project: frm.doc.name },
		always() {
			frm.__cgm_tracking_inflight = false;
		},
		callback(r) {
			if (r.exc || !r.message) {
				// Allow an immediate retry rather than sitting on a failed render.
				frm.__cgm_tracking_fetched_at = 0;
				return;
			}
			frm.__cgm_tracking_payload = r.message;
			paint_shipment_progress_chart(frm, field, r.message);
		},
	});
}

function paint_shipment_progress_chart(frm, field, payload) {
	const d = payload;
	const passedSet = new Set(d.passed_states || []);
	const steps = (d.states || [])
		.map((state, i) => {
			let cls = "cgm-progress-step";
			// Clearance chart: green only when that gate's task is actually done.
			// Do not infer passed from index — out-of-order completion leaves gaps.
			const isPassed = d.uses_clearance_states
				? passedSet.has(state)
				: passedSet.has(state) || i < d.current_index;
			if (isPassed && state !== d.current_status) cls += " is-done";
			if (state === d.current_status) cls += " is-current";
			return `<span class="${cls}" title="${frappe.utils.escape_html(state)}">${frappe.utils.escape_html(state)}</span>`;
		})
		.join("");
	let taskLine = `<div class="cgm-progress-meta">${__(
		"No clearance tasks on this project yet."
	)}</div>`;
	if (d.tasks_total > 0) {
		let nextHint = __("Next open task");
		if (d.first_open_task) {
			nextHint = `Task ${d.first_open_task.seq}: ${d.first_open_task.subject}`;
		} else if (d.tasks_completed >= d.tasks_total) {
			nextHint = __("All clearance tasks completed");
		}
		const taskLabel = d.task_progress_label || __("workflow tasks");
		taskLine = `<div class="cgm-progress-meta"><b>${d.tasks_completed}/${d.tasks_total}</b> ${frappe.utils.escape_html(taskLabel)} completed - next open: <b>${frappe.utils.escape_html(nextHint)}</b></div>`;
	}
	const berth = frappe.utils.escape_html(d.berth_phase || "Before Vessel Berth");
	const wfNote =
		d.workflow_behind && d.workflow_status
			? ` · ${__("Workflow field")}: <b>${frappe.utils.escape_html(d.workflow_status)}</b> (${__("syncing")})`
			: d.workflow_ahead && d.workflow_status
				? ` · ${__("Workflow field was ahead - correcting to tasks")}`
				: "";
	const legendLine = d.uses_clearance_states
		? `<div class="cgm-tracking-legend">
				${
					d.show_berth_phase
						? `${__("Berth phase")}: <b>${berth}</b> · `
						: ""
				}${__("Green")} = passed · <b>${frappe.utils.escape_html(d.current_status)}</b> = current${wfNote}
			</div>`
		: `<div class="cgm-tracking-legend">
				${__("Green")} = passed · <b>${frappe.utils.escape_html(d.current_status)}</b> = current
			</div>`;
	let inspectionLine = "";
	if (d.inspection_notification_status === "Notified" && d.inspection_notified_on) {
		inspectionLine = `<div class="cgm-inspection-notified">${__(
			"Client notified for inspection"
		)} · ${frappe.datetime.str_to_user(d.inspection_notified_on)}</div>`;
	} else if (d.inspection_notification_status === "Confirmed" && d.inspection_confirmed_on) {
		const by = d.inspection_confirmed_by
			? ` · ${frappe.utils.escape_html(d.inspection_confirmed_by)}`
			: "";
		inspectionLine = `<div class="cgm-inspection-confirmed">${__(
			"Inspection confirmed"
		)} · ${frappe.datetime.str_to_user(d.inspection_confirmed_on)}${by}</div>`;
	}
	let portArrivalLine = "";
	if (d.port_arrival_confirmed && d.port_arrival_confirmed_on) {
		const by = d.port_arrival_confirmed_by
			? ` · ${frappe.utils.escape_html(d.port_arrival_confirmed_by)}`
			: "";
		portArrivalLine = `<div class="cgm-port-arrival-confirmed">${__(
			"Port arrival confirmed"
		)} · ${frappe.datetime.str_to_user(d.port_arrival_confirmed_on)}${by}</div>`;
	}
	field.$wrapper
		.closest('[data-fieldname="custom_shipment_progress_html"]')
		.addClass("cgm-shipment-progress-field");
	field.$wrapper.html(`
		<div class="cgm-shipment-progress">
			<h4>${__("Shipment clearance workflow")}</h4>
			<div class="cgm-progress-steps">${steps}</div>
			${taskLine}
			${inspectionLine}
			${portArrivalLine}
			${legendLine}
		</div>
	`);
	// Task-derived progress lives in the chart only — do not write custom_shipment_status
	// into frm.doc. A silent set_value (even no_dirty) still persists on the next save and
	// triggers the Documents Received document check when those docs are missing.
	if (d.uses_clearance_states && d.current_status) {
		const indicator = project_clearance_indicator({
			custom_shipment_status: d.current_status,
		});
		if (indicator) {
			frm.page.set_indicator(indicator[0], indicator[1]);
		}
	}
	render_container_tracking_table(frm, d);
}

function format_currency_amount(value, currency) {
	if (value == null || value === "") {
		return "";
	}
	const resolvedCurrency =
		currency ||
		frappe.defaults.get_default("currency") ||
		frappe.boot.sysdefaults.currency;
	return format_currency(flt(value), resolvedCurrency);
}

function sum_amounts_by_currency(rows, amountField, currencyField) {
	const totals = {};
	(rows || []).forEach((row) => {
		const amount = flt(row[amountField]);
		if (!amount) {
			return;
		}
		const currency =
			row[currencyField] ||
			frappe.defaults.get_default("currency") ||
			frappe.boot.sysdefaults.currency;
		totals[currency] = (totals[currency] || 0) + amount;
	});
	return totals;
}

function format_currency_totals_label(totals) {
	return Object.entries(totals || {})
		.filter(([, amount]) => flt(amount) > 0)
		.map(([currency, amount]) => format_currency_amount(amount, currency))
		.join(" · ");
}

function container_still_open_for_charges(c) {
	return !(c.actual_empty_return || c.interchange_date);
}

function container_has_active_charges(c) {
	if (!container_still_open_for_charges(c)) {
		return false;
	}
	return cint(c.demurrage_days) > 0 || cint(c.kpa_days) > 0;
}

function container_status_dot(status, alert_status) {
	const alert = alert_status || "";
	// A red alarm still wins. Demurrage is accruing and must never read as calm.
	if (alert.includes("🔴") || alert.includes("🚨") || status === "Return Overdue") {
		return "🔴";
	}
	// A soft "return due in N days" no longer repaints the dot. It is printed on
	// the card just below, and painting the dot yellow hid the status underneath:
	// a container whose cargo was off read the same as one nobody had touched.
	// Nothing is lost by letting the status through - once a box is genuinely
	// late its status becomes Return Overdue, which is red above.
	return (
		{
			green: "🟢",
			orange: "🟠",
			yellow: "🟡",
			blue: "🔵",
			red: "🔴",
		}[container_status_badge_class(status)] || "⚪"
	);
}

function container_card_escape(value) {
	return frappe.utils.escape_html(value == null ? "" : String(value));
}

function container_card_format_date(value) {
	if (!value) {
		return "";
	}
	return frappe.datetime.str_to_user(value);
}

function container_card_row(label, value, options = {}) {
	if (value == null || value === "") {
		return "";
	}
	const valueClass = options.warn ? "cgm-container-card-value cgm-rag-red" : "cgm-container-card-value";
	return `<div class="cgm-container-card-row">
		<span class="cgm-container-card-label">${container_card_escape(label)}</span>
		<span class="${valueClass}">${container_card_escape(value)}</span>
	</div>`;
}

function container_card_days_label(count, suffix) {
	if (count == null || count === "") {
		return "";
	}
	const n = cint(count);
	return n === 1 ? `1 ${suffix}` : `${n} ${suffix}`;
}

function container_card_return_countdown(expected_return) {
	if (!expected_return) {
		return "";
	}
	const today = frappe.datetime.get_today();
	const remaining = frappe.datetime.get_diff(expected_return, today);
	if (remaining > 0) {
		return __("{0} days remaining", [remaining]);
	}
	if (remaining === 0) {
		return __("due today");
	}
	return __("overdue by {0} days", [Math.abs(remaining)]);
}

function render_container_card_body(c) {
	const status = c.status || "";
	const today = frappe.datetime.get_today();
	const demurrageDays = cint(c.demurrage_days);
	const kpaDays = cint(c.kpa_days);
	const sections = [];

	const movementRows = [
		container_card_row(__("Current location"), c.current_location),
		container_card_row(__("ATA"), container_card_format_date(c.ata)),
		container_card_row(__("Discharged"), container_card_format_date(c.discharging_date)),
		container_card_row(__("Gate out (Mombasa)"), container_card_format_date(c.gate_out_date_port)),
		container_card_row(__("Offloaded"), container_card_format_date(c.offloading_date)),
		container_card_row(__("Empty return"), container_card_format_date(c.actual_empty_return)),
		container_card_row(__("Interchange"), container_card_format_date(c.interchange_date)),
	];
	if (c.port_days_used != null && !c.gate_out_date_port && c.discharging_date) {
		movementRows.push(
			container_card_row(__("Days in port"), container_card_days_label(c.port_days_used, __("days")))
		);
	}
	if (
		c.expected_empty_return &&
		// Return cycle still open - from the shared status table, so transit
		// containers show their expected return too.
		window.cgm_shipping?.container_tracking?.is_return_open?.(status)
	) {
		movementRows.push(
			container_card_row(
				__("Expected empty return"),
				`${container_card_format_date(c.expected_empty_return)} (${container_card_return_countdown(
					c.expected_empty_return
				)})`
			)
		);
	}
	if (c.days_outstanding > 0) {
		movementRows.push(
			container_card_row(
				__("Return overdue"),
				container_card_days_label(c.days_outstanding, __("days")),
				{ warn: true }
			)
		);
	}
	const movementHtml = movementRows.filter(Boolean).join("");
	if (movementHtml) {
		sections.push(`
			<div class="cgm-container-card-section">
				<div class="cgm-container-card-section-title">${__("Movement")}</div>
				${movementHtml}
			</div>
		`);
	}

	const slFreeEnd = container_card_format_date(c.free_days_end_date);
	let slFreeEndDisplay = slFreeEnd;
	const stillCountingReturn = !c.actual_empty_return && !c.interchange_date;
	const stillAtMombasa =
		!c.gate_out_date_port &&
		!c.offloading_date &&
		!c.gate_in_date_warehouse &&
		stillCountingReturn;
	if (slFreeEnd && stillCountingReturn && c.free_days_end_date) {
		const slRemaining = frappe.datetime.get_diff(c.free_days_end_date, today);
		if (slRemaining >= 0) {
			slFreeEndDisplay = `${slFreeEnd} (${__("{0} days left", [slRemaining])})`;
		} else if (demurrageDays <= 0) {
			slFreeEndDisplay = `${slFreeEnd} (${__("free period ended")})`;
		}
	}

	const shippingRows = [
		container_card_row(__("Free start"), container_card_format_date(c.free_days_start_date)),
		container_card_row(__("Free end"), slFreeEndDisplay),
		container_card_row(__("Free days"), c.free_days != null ? String(c.free_days) : ""),
		container_card_row(
			__("Demurrage/Detention days"),
			demurrageDays > 0 ? container_card_days_label(demurrageDays, __("days")) : demurrageDays === 0 ? "0" : "",
			{ warn: demurrageDays > 0 }
		),
	];
	if (c.demurrage_amount > 0) {
		shippingRows.push(
			container_card_row(
				__("Demurrage amount"),
				format_currency_amount(c.demurrage_amount, c.demurrage_rate_currency),
				{ warn: true }
			)
		);
	} else if (demurrageDays > 0) {
		shippingRows.push(
			container_card_row(
				__("Demurrage amount"),
				format_currency_amount(c.demurrage_amount || 0, c.demurrage_rate_currency)
			)
		);
	}
	if (!c.free_days_end_date && c.discharging_date) {
		shippingRows.push(
			container_card_row(__("Shipping line free days"), __("Not set - enter on tracker"), { warn: true })
		);
	}
	sections.push(`
		<div class="cgm-container-card-section">
			<div class="cgm-container-card-section-title">${__("Shipping line")}${
				c.shipping_line ? ` · ${container_card_escape(c.shipping_line)}` : ""
			}</div>
			${shippingRows.filter(Boolean).join("")}
		</div>
	`);

	const kpaFreeEnd = container_card_format_date(c.kpa_free_days_end_date);
	let kpaFreeEndDisplay = kpaFreeEnd;
	if (kpaFreeEnd && stillAtMombasa && c.kpa_free_days_end_date) {
		const kpaRemaining = frappe.datetime.get_diff(c.kpa_free_days_end_date, today);
		if (kpaRemaining >= 0) {
			kpaFreeEndDisplay = `${kpaFreeEnd} (${__("{0} days left", [kpaRemaining])})`;
		} else if (kpaDays <= 0) {
			kpaFreeEndDisplay = `${kpaFreeEnd} (${__("free period ended")})`;
		}
	}

	const kpaRows = [
		container_card_row(__("KPA free start"), container_card_format_date(c.kpa_free_days_start_date)),
		container_card_row(__("KPA free end"), kpaFreeEndDisplay),
		container_card_row(__("KPA free days"), c.kpa_free_days != null ? String(c.kpa_free_days) : ""),
		container_card_row(
			__("KPA chargeable days"),
			kpaDays > 0 ? container_card_days_label(kpaDays, __("days")) : kpaDays === 0 ? "0" : "",
			{ warn: kpaDays > 0 }
		),
	];
	if (c.kpa_amount > 0) {
		kpaRows.push(
			container_card_row(
				__("KPA port amount"),
				format_currency_amount(c.kpa_amount, c.kpa_rate_currency),
				{ warn: true }
			)
		);
	} else if (kpaDays > 0) {
		kpaRows.push(
			container_card_row(
				__("KPA port amount"),
				format_currency_amount(c.kpa_amount || 0, c.kpa_rate_currency)
			)
		);
	}
	sections.push(`
		<div class="cgm-container-card-section">
			<div class="cgm-container-card-section-title">${__("KPA (Mombasa port)")}</div>
			${kpaRows.filter(Boolean).join("")}
		</div>
	`);

	if (
		(c.deposit_arrangement || "").trim() === "Container Deposit" ||
		flt(c.deposit_amount) > 0
	) {
		const depositBadge = container_deposit_badge_class(c);
		const depositRows = [
			container_card_row(__("Deposit amount"), format_currency_amount(c.deposit_amount || 0)),
			container_card_row(__("Payment status"), depositBadge.label),
			container_card_row(__("Refund status"), c.deposit_refund_status || "—"),
		];
		if (c.deposit_return_date) {
			depositRows.push(container_card_row(__("Returned on"), container_card_format_date(c.deposit_return_date)));
		}
		sections.push(`
			<div class="cgm-container-card-section">
				<div class="cgm-container-card-section-title">${__("Container deposit")}</div>
				${depositRows.filter(Boolean).join("")}
			</div>
		`);
	}

	if (!movementHtml && !c.discharging_date && !c.ata) {
		return `<div class="cgm-container-card-empty">${__(
			"Awaiting vessel arrival and discharge dates."
		)}</div><div class="cgm-container-card-grid">${sections.join("")}</div>`;
	}

	return `<div class="cgm-container-card-grid">${sections.join("")}</div>`;
}

function container_deposit_badge_class(c) {
	const hasDeposit =
		(c.deposit_arrangement || "").trim() === "Container Deposit" || flt(c.deposit_amount) > 0;
	if (!hasDeposit) {
		return { label: __("No Deposit"), tone: "gray" };
	}
	const refund = (c.deposit_refund_status || "").trim();
	if (refund === "Received") {
		return { label: __("Deposit Refunded"), tone: "green" };
	}
	if (refund === "Forfeited") {
		return { label: __("Deposit Forfeited"), tone: "muted" };
	}
	if (refund === "Pending") {
		return { label: __("Refund Pending"), tone: "orange" };
	}
	const payment = (c.deposit_payment_status || "").trim();
	if (payment === "Paid") {
		return { label: __("Deposit Paid"), tone: "blue" };
	}
	if (payment === "Unpaid") {
		return { label: __("Deposit Unpaid"), tone: "red" };
	}
	return { label: __("No Deposit"), tone: "gray" };
}

function render_container_card_subtitle(c) {
	const parts = [];
	if (c.cargo_size || c.cargo_type) {
		parts.push(c.cargo_size || c.cargo_type);
	}
	if (c.seal_no) {
		parts.push(`${__("Seal")}: ${c.seal_no}`);
	}
	if (c.shipping_line && !c.free_days_start_date) {
		parts.push(c.shipping_line);
	}
	const depositBadge = container_deposit_badge_class(c);
	if (depositBadge.label !== __("No Deposit") || (c.deposit_arrangement || "").trim() === "Container Deposit") {
		parts.push(depositBadge.label);
	}
	return parts.join(" · ");
}

function container_allocation_detail(c) {
	if (!c.allocation) {
		return "";
	}
	const transporter = c.allocation_transporter || "";
	const status = c.assignment_status || __("Pending");
	let text = `${__("Allocated to")} ${transporter} (${status})`;
	if (c.allocation_pending_alert) {
		text += ` - ${__("Truck not assigned yet")}`;
	}
	return text;
}

function container_status_badge_class(status) {
	// Shared rule, defined once in public/js/cgm_container_tracking.js
	// (app_include_js). Guarded: that file is cached separately from this one,
	// and when the browser still holds an older copy an unguarded call throws
	// inside the card loop - blanking the whole Container Tracker tab instead of
	// just losing a colour.
	const status_color = window.cgm_shipping?.container_tracking?.status_color;
	return status_color ? status_color(status) : "gray";
}

function render_container_tracking_table(frm, dashboard) {
	const field = frm.get_field("custom_container_tracking_html");
	if (!field || !frm.doc.name) {
		return;
	}
	const rows = dashboard.containers || [];
	const ref = frappe.utils.escape_html(
		dashboard.project_reference || dashboard.cgm_ref_no || frm.doc.custom_project_reference || frm.doc.project_name || frm.doc.name
	);

	let cards = "";
	if (!rows.length) {
		cards = `<div class="text-muted cgm-container-empty">${__(
			"No containers yet. Use Actions → Confirm Shipment Arrival at the Port to create Container Trackers."
		)}</div>`;
	} else {
		cards = rows
			.map((c) => {
				const dot = container_status_dot(c.status, c.alert_status);
				const subtitle = render_container_card_subtitle(c);
				const alert = c.alert_status
					? `<div class="cgm-container-card-alert">${frappe.utils.escape_html(c.alert_status)}</div>`
					: "";
				const allocationLine = container_allocation_detail(c);
				const allocationHtml = allocationLine
					? `<div class="cgm-container-card-alert${
							c.allocation_pending_alert ? " cgm-rag-red" : ""
						}">${frappe.utils.escape_html(allocationLine)}${
							c.allocation
								? ` <button type="button" class="btn btn-xs btn-link cgm-open-allocation" data-allocation="${frappe.utils.escape_html(
										c.allocation
									)}">${__("View Allocation")}</button>`
								: ""
						}</div>`
					: "";
				const chargeBadge = container_has_active_charges(c)
					? `<span class="cgm-container-card-charge-badge">${__(
							"Incurring charges"
						)}</span>`
					: "";
				const depositBadge = container_deposit_badge_class(c);
				const depositBadgeHtml =
					depositBadge.label !== __("No Deposit") ||
					(c.deposit_arrangement || "").trim() === "Container Deposit"
						? `<span class="indicator-pill ${depositBadge.tone} ellipsis cgm-container-card-deposit-badge">${frappe.utils.escape_html(
								depositBadge.label
							)}</span>`
						: "";
				return `<div class="cgm-container-card${
					container_has_active_charges(c) ? " cgm-container-card--charges" : ""
				}">
					<div class="cgm-container-card-head">
						<span class="cgm-container-card-id">${dot} <b>${frappe.utils.escape_html(
							c.container_number || c.name
						)}</b>${
							subtitle
								? `<span class="text-muted cgm-container-card-subtitle">${frappe.utils.escape_html(
										subtitle
									)}</span>`
								: ""
						}${chargeBadge}${depositBadgeHtml}</span>
						<span class="indicator-pill ${container_status_badge_class(
							c.status
						)} cgm-container-card-status">${frappe.utils.escape_html(c.status || "")}</span>
					</div>
					<div class="cgm-container-card-body">${render_container_card_body(c)}</div>
					${alert}
					${allocationHtml}
					<div class="cgm-container-card-actions">
						<button type="button" class="btn btn-xs btn-default cgm-view-tracker" data-tracker="${frappe.utils.escape_html(
							c.name
						)}">${__("Open Container Tracker")}</button>
					</div>
				</div>`;
			})
			.join("");
	}

	const demurrageKpiClass = dashboard.containers_in_demurrage ? "cgm-rag-red" : "";
	const kpaKpiClass = dashboard.containers_in_kpa_charges ? "cgm-rag-red" : "";
	const demurrageAmountLabel = format_currency_totals_label(
		sum_amounts_by_currency(rows, "demurrage_amount", "demurrage_rate_currency")
	);
	const kpaAmountLabel = format_currency_totals_label(
		sum_amounts_by_currency(rows, "kpa_amount", "kpa_rate_currency")
	);
	const demurrageAmountKpi = demurrageAmountLabel
		? `<span>${__("Demurrage accrued")}: <b>${demurrageAmountLabel}</b></span>`
		: "";
	const kpaAmountKpi = kpaAmountLabel
		? `<span>${__("KPA port accrued")}: <b>${kpaAmountLabel}</b></span>`
		: "";

	field.$wrapper.html(`
		<div class="cgm-container-dashboard">
			<div class="cgm-container-dashboard-head">
				<div>
					<h4 class="cgm-container-dashboard-title">${__("Container Tracking")}</h4>
					<div class="text-muted">${ref}</div>
				</div>
				<div class="cgm-container-dashboard-actions">
					<button type="button" class="btn btn-default btn-xs cgm-resync-containers">${__(
						"Resync Status"
					)}</button>
					<button type="button" class="btn btn-default btn-xs cgm-open-tracking-report">${__(
						"Full Report"
					)}</button>
				</div>
			</div>
			<div class="cgm-container-kpis">
				<span>${__("Total")}: <b>${dashboard.container_total || 0}</b></span>
				<span>${__("Released")}: <b>${dashboard.containers_released || 0}</b></span>
				<span>${__("Warehouse")}: <b>${dashboard.containers_at_warehouse || 0}</b></span>
				<span>${__("Returned")}: <b>${dashboard.containers_returned || 0}</b></span>
				<span>${__("In demurrage")}: <b class="${demurrageKpiClass}">${
					dashboard.containers_in_demurrage || 0
				}</b> <span class="text-muted">(${dashboard.total_demurrage_days || 0} ${__("days")})</span></span>
				<span>${__("KPA chargeable")}: <b class="${kpaKpiClass}">${
					dashboard.containers_in_kpa_charges || 0
				}</b> <span class="text-muted">(${dashboard.total_kpa_days || 0} ${__("days")})</span></span>
				<span>${__("Alerts")}: <b class="${dashboard.containers_alerts ? "cgm-rag-red" : ""}">${
					dashboard.containers_alerts || 0
				}</b></span>
				<span>${__("Deposits unpaid")}: <b class="${dashboard.deposits_unpaid ? "cgm-rag-red" : ""}">${
					dashboard.deposits_unpaid || 0
				}</b></span>
				<span>${__("Deposits outstanding")}: <b>${
					dashboard.deposits_paid_outstanding || 0
				}</b></span>
				<span>${__("Refund pending")}: <b class="${dashboard.deposits_refund_pending ? "cgm-rag-orange" : ""}">${
					dashboard.deposits_refund_pending || 0
				}</b></span>
				${demurrageAmountKpi}
				${kpaAmountKpi}
			</div>
			<div class="cgm-container-cards">${cards}</div>
		</div>
	`);

	field.$wrapper.find(".cgm-view-tracker").on("click", function () {
		const tracker = $(this).data("tracker");
		if (tracker) {
			frappe.set_route("Form", "Container Tracker", tracker);
		}
	});

	field.$wrapper.find(".cgm-open-allocation").on("click", function () {
		const allocation = $(this).data("allocation");
		if (allocation) {
			frappe.set_route("Form", "Container Allocation", allocation);
		}
	});

	field.$wrapper.find(".cgm-resync-containers").on("click", () => {
		frappe.call({
			method:
				"cgm_shipping.cgm_worldwide_shipping.doctype.container_tracker.container_tracker.resync_project_container_child_rows",
			args: { project: frm.doc.name },
			callback() {
				render_shipment_progress_chart(frm, { force: true });
				frappe.show_alert({ message: __("Container statuses resynced"), indicator: "green" });
			},
		});
	});

	field.$wrapper.find(".cgm-open-tracking-report").on("click", () => {
		frappe.set_route("query-report", "Container Tracking Report", { project: frm.doc.name });
	});
}

function apply_project_costing_display_fields(frm, values) {
	// Display-only rollups — never mark the form dirty (that hides workflow Actions).
	Object.entries(values || {}).forEach(([fieldname, value]) => {
		if (!frm.fields_dict[fieldname]) {
			return;
		}
		const next = value || "";
		if ((frm.doc[fieldname] || "") === next) {
			return;
		}
		frm.set_value(fieldname, next, false, true);
	});
}

function refresh_project_costing_currency_display(frm) {
	if (frm.is_new() || !frm.doc.name) {
		return;
	}
	if (
		!frm.fields_dict.custom_demurrage_accrued_total_display &&
		!frm.fields_dict.custom_finance_cost_total_display
	) {
		return;
	}
	if (frm._cgm_costing_display_loaded === frm.doc.name) {
		return;
	}
	frappe.call({
		method:
			"cgm_shipping.cgm_worldwide_shipping.customizations.container_charges.refresh_project_costing_display",
		args: { project: frm.doc.name },
		callback(r) {
			if (r.exc || frm.doc.name !== frm.docname) {
				return;
			}
			frm._cgm_costing_display_loaded = frm.doc.name;
			apply_project_costing_display_fields(frm, r.message || {});
		},
	});
}

function manual_refresh_finance_costs(frm) {
	if (frm.is_new() || !frm.doc.name) {
		return;
	}
	frappe.call({
		method:
			"cgm_shipping.cgm_worldwide_shipping.customizations.container_charges.refresh_project_costing_display",
		args: { project: frm.doc.name },
		freeze: true,
		freeze_message: __("Refreshing billed amount..."),
		callback(r) {
			if (r.exc) {
				return;
			}
			frm._cgm_costing_display_loaded = frm.doc.name;
			apply_project_costing_display_fields(frm, r.message || {});
			frappe.show_alert({
				message: __("Billed amount refreshed from journal entries."),
				indicator: "green",
			});
		},
	});
}

function post_container_charge_accrual(frm) {
	if (frm.is_new()) {
		return;
	}
	frappe.confirm(
		__(
			"Post new demurrage and KPA port charge accruals to a Journal Entry for this project?"
		),
		() => {
			frappe.call({
				method:
					"cgm_shipping.cgm_worldwide_shipping.customizations.container_charges.post_container_charge_accrual",
				args: { project: frm.doc.name },
				freeze: true,
				freeze_message: __("Posting container charge accrual..."),
				callback(r) {
					const result = r.message || {};
					if (result.journal_entry) {
						frappe.show_alert({
							message: __("Accrual posted: {0}", [result.journal_entry]),
							indicator: "green",
						});
						frappe.set_route("Form", "Journal Entry", result.journal_entry);
					} else {
						frappe.msgprint(result.message || __("No new accrual amount to post."));
					}
					frm._cgm_costing_display_loaded = null;
					refresh_project_costing_currency_display(frm);
					render_shipment_progress_chart(frm, { force: true });
				},
			});
		}
	);
}

function open_project_finance_journal_entries(frm) {
	frappe.call({
		method:
			"cgm_shipping.cgm_worldwide_shipping.customizations.finance_cost_ledger.get_project_finance_journal_entry_names",
		args: { project: frm.doc.name },
		callback(r) {
			const names = r.message || [];
			if (!names.length) {
				frappe.msgprint(__("No submitted journal entries are linked to this project yet."));
				return;
			}
			frappe.route_options = { name: ["in", names], docstatus: 1 };
			frappe.set_route("List", "Journal Entry");
		},
	});
}

frappe.realtime.on("cgm_project_tracking_refresh", (data) => {
	if (
		cur_frm &&
		cur_frm.doctype === "Project" &&
		cur_frm.doc.name === data.project &&
		!cur_frm.is_new()
	) {
		render_shipment_progress_chart(cur_frm, { force: true });
	}
});

/**
 * `operational_updates_ui.js` ships via `app_include_js`, which the desk serves
 * as a plain unversioned path - a browser holding the previous build keeps
 * serving it, and the tab dead-ends on "refresh the page". Doctype JS like this
 * file is embedded in the DocType meta and so is always fresh, which makes it
 * the right place to force the stale asset past the cache.
 */
function cgm_with_updates_ui(on_ready, on_fail) {
	if (window.cgm && cgm.updates && cgm.updates.mountConversations) {
		on_ready();
		return;
	}
	frappe.require(
		`/assets/cgm_shipping/js/operational_updates_ui.js?v=${Date.now()}`,
		() => {
			if (window.cgm && cgm.updates && cgm.updates.mountConversations) {
				on_ready();
			} else {
				on_fail();
			}
		}
	);
}

// Files attached to this shipment's tasks, gathered for reading. Frappe keeps an
// attachment on the one document it was attached to, so without this the only way to
// find a receipt months later is to open every task in turn.
function render_project_task_attachments(frm) {
	const field = frm.get_field("custom_task_attachments_html");
	if (!field || !field.$wrapper) {
		return;
	}

	if (frm.is_new() || !frm.doc.name) {
		field.$wrapper.html(
			`<div class="text-muted small">${__("Save the shipment to see its task attachments.")}</div>`
		);
		return;
	}

	field.$wrapper.html(`<div class="text-muted small">${__("Loading attachments...")}</div>`);

	frappe.call({
		method:
			"cgm_shipping.cgm_worldwide_shipping.customizations.project_task_documents.get_project_task_documents",
		args: { project: frm.doc.name },
		callback(r) {
			const rows = (r.message && r.message.rows) || [];
			if (!rows.length) {
				field.$wrapper.html(
					`<div class="text-muted small">${__("No files are attached to this shipment's tasks yet.")}</div>`
				);
				return;
			}

			const body = rows
				.map((row) => {
					const when = frappe.datetime.str_to_user(row.uploaded_on);
					const task_link = `/app/task/${encodeURIComponent(row.task)}`;
					return `
						<tr>
							<td><a href="${frappe.utils.escape_html(row.file_url)}" target="_blank" rel="noopener">${frappe.utils.escape_html(row.file_name || row.file_url)}</a></td>
							<td><a href="${task_link}">${frappe.utils.escape_html(row.task_subject || row.task)}</a></td>
							<td>${frappe.utils.escape_html(row.uploaded_by || "")}</td>
							<td class="text-muted">${frappe.utils.escape_html(when || "")}</td>
						</tr>`;
				})
				.join("");

			field.$wrapper.html(`
				<div class="text-muted small" style="margin-bottom:6px;">
					${__("{0} file(s) attached to this shipment's tasks. The task remains the owner; this is a read-only view.", [rows.length])}
				</div>
				<div style="max-height:320px; overflow:auto;">
					<table class="table table-bordered table-sm" style="font-size:12px; margin-bottom:0;">
						<thead>
							<tr>
								<th>${__("File")}</th>
								<th>${__("Task")}</th>
								<th>${__("Uploaded By")}</th>
								<th>${__("Uploaded On")}</th>
							</tr>
						</thead>
						<tbody>${body}</tbody>
					</table>
				</div>`);
		},
	});
}

function render_project_operational_updates(frm) {
	const field = frm.get_field("custom_shipment_updates_html");
	if (!field || !field.$wrapper) {
		return;
	}

	if (frm.is_new() || !frm.doc.name) {
		field.$wrapper.html(
			`<div class="cgm-conv-empty">${__("Save the shipment to start a conversation.")}</div>`
		);
		return;
	}

	cgm_with_updates_ui(
		() => {
			cgm.updates.mountConversations(field.$wrapper, {
				method:
					"cgm_shipping.cgm_worldwide_shipping.customizations.operational_updates.get_project_conversations",
				args: { project: frm.doc.name },
				emptyText: __(
					"No shipment updates yet. Customer, transporter, and internal conversations on this shipment appear here."
				),
				postDefaults: { project: frm.doc.name },
				logRoute: `/app/shipment-update?project=${encodeURIComponent(frm.doc.name)}`,
				// The shipment is the scope, so repeating its reference on every
				// card is noise.
				listOptions: { hideShipment: true, hideCustomer: true },
			});
		},
		() => {
			field.$wrapper.html(
				`<div class="text-danger">${__("Updates UI failed to load. Refresh the page.")}</div>`
			);
		}
	);
}

function setup_company_deposit_invoice_button(frm) {
	if (!frm.doc.name || frm.is_new() || !user_can_record_project_sales_invoice(frm)) {
		return;
	}
	frappe.call({
		method:
			"cgm_shipping.cgm_worldwide_shipping.doctype.bill_of_lading.bill_of_lading.get_project_company_deposit_invoice_context",
		args: { project: frm.doc.name },
		callback(r) {
			if (r.exc || !r.message || cur_frm !== frm) {
				return;
			}
			const ctx = r.message;
			if (ctx.deposit_sales_invoice) {
				frm.add_custom_button(__("View Company Deposit Invoice"), () => {
					frappe.set_route("Form", "Sales Invoice", ctx.deposit_sales_invoice);
				}, CGM_PROJECT_ACTIONS);
				return;
			}
			if (cint(ctx.deposit_company_invoice_pending)) {
				frm.add_custom_button(__("Create Company Deposit Invoice"), () => {
					frappe.call({
						method:
							"cgm_shipping.cgm_worldwide_shipping.doctype.bill_of_lading.bill_of_lading.create_company_deposit_sales_invoice_for_project",
						args: { project: frm.doc.name },
						freeze: true,
						callback(si_r) {
							if (si_r.exc || !si_r.message) {
								return;
							}
							frappe.show_alert({
								message: __("Sales Invoice {0} created", [si_r.message]),
								indicator: "green",
							});
							frappe.set_route("Form", "Sales Invoice", si_r.message);
						},
					});
				}, CGM_PROJECT_ACTIONS);
			}
		},
	});
}

function user_can_record_project_sales_invoice(frm) {
	return frappe.model.can_create("Sales Invoice");
}

function refresh_project_deposit_refund_mirror(frm) {
	if (!frm.doc.name || frm.is_new() || !frm.doc.custom_bill_of_lading) {
		return;
	}
	if (!frm.fields_dict.custom_container_deposit_refund_status) {
		return;
	}
	frappe.call({
		method:
			"cgm_shipping.cgm_worldwide_shipping.doctype.bill_of_lading.bill_of_lading.get_project_deposit_refund_context",
		args: { project: frm.doc.name },
		callback(r) {
			if (r.exc || !r.message || cur_frm !== frm) {
				return;
			}
			const ctx = r.message;
			frm.set_value(
				"custom_container_deposit_refund_status",
				ctx.deposit_refund_status || ""
			);
			frm.set_value(
				"custom_container_deposit_refund_confirmed",
				cint(ctx.deposit_refund_confirmed)
			);
		},
	});
}

function setup_project_deposit_refund_buttons(frm) {
	if (!frm.doc.name || frm.is_new() || !frm.doc.custom_bill_of_lading) {
		return;
	}
	// Who may act is decided on the server from the configured finance roles; the
	// context's can_* flags stay false for everyone else, so no buttons appear.
	frappe.call({
		method:
			"cgm_shipping.cgm_worldwide_shipping.doctype.bill_of_lading.bill_of_lading.get_project_deposit_refund_context",
		args: { project: frm.doc.name },
		callback(r) {
			if (r.exc || !r.message || cur_frm !== frm) {
				return;
			}
			const ctx = r.message;
			refresh_project_deposit_refund_mirror(frm);

			if (ctx.deposit_refund_journal_entry) {
				frm.add_custom_button(__("View Deposit Refund JE"), () => {
					frappe.set_route("Form", "Journal Entry", ctx.deposit_refund_journal_entry);
				}, __("Finance"));
			}
			if (ctx.deposit_credit_note) {
				frm.add_custom_button(__("View Deposit Credit Note"), () => {
					frappe.set_route("Form", "Sales Invoice", ctx.deposit_credit_note);
				}, __("Finance"));
			}
			if (ctx.can_create_credit_note) {
				frm.add_custom_button(__("Create Deposit Credit Note"), () => {
					frappe.call({
						method:
							"cgm_shipping.cgm_worldwide_shipping.doctype.bill_of_lading.bill_of_lading.create_deposit_credit_note_for_project",
						args: { project: frm.doc.name },
						freeze: true,
						callback(cn_r) {
							if (cn_r.exc || !cn_r.message) {
								return;
							}
							frappe.show_alert({
								message: __("Deposit credit note {0} created", [cn_r.message]),
								indicator: "green",
							});
							frm.reload_doc();
							frappe.set_route("Form", "Sales Invoice", cn_r.message);
						},
					});
				}, __("Finance"));
			}
			if (ctx.can_record_refund_je) {
				frm.add_custom_button(__("Record Deposit Refund JE"), () => {
					open_project_deposit_refund_dialog(frm, ctx);
				}, __("Finance"));
			}
			if (ctx.can_confirm_refund) {
				frm.add_custom_button(
					__("Confirm Container Deposit Refund"),
					() => {
						frappe.confirm(
							__(
								"Confirm that the shipping line has returned the container deposit for BL {0}?",
								[ctx.bl_number || ctx.bill_of_lading]
							),
							() => {
								frappe.call({
									method:
										"cgm_shipping.cgm_worldwide_shipping.doctype.bill_of_lading.bill_of_lading.confirm_container_deposit_refund_for_project",
									args: { project: frm.doc.name },
									freeze: true,
									callback(c_r) {
										if (c_r.exc) {
											return;
										}
										frappe.show_alert({
											message: __("Container deposit refund confirmed."),
											indicator: "green",
										});
										frm.reload_doc();
									},
								});
							}
						);
					},
					__("Finance")
				).addClass("btn-primary");
			}
			if (ctx.can_mark_forfeited) {
				frm.add_custom_button(__("Mark Deposit Forfeited"), () => {
					frappe.confirm(__("Mark this deposit as forfeited (no refund expected)?"), () => {
						frappe.call({
							method:
								"cgm_shipping.cgm_worldwide_shipping.doctype.bill_of_lading.bill_of_lading.mark_container_deposit_refund_forfeited_for_project",
							args: { project: frm.doc.name },
							freeze: true,
							callback(f_r) {
								if (f_r.exc) {
									return;
								}
								frappe.show_alert({
									message: __("Deposit marked as forfeited."),
									indicator: "orange",
								});
								frm.reload_doc();
							},
						});
					});
				}, __("Finance"));
			}
		},
	});
}

function open_project_deposit_refund_dialog(frm, ctx) {
	frappe.call({
		method:
			"cgm_shipping.cgm_worldwide_shipping.doctype.bill_of_lading.bill_of_lading.get_project_deposit_refund_defaults",
		args: { project: frm.doc.name },
		callback(r) {
			if (r.exc) {
				return;
			}
			const deposit_account = r.message?.deposit_account;
			const default_amount = r.message?.amount || ctx.deposit_amount;
			const dialog = new frappe.ui.Dialog({
				title: __("Record Deposit Refund - Journal Entry"),
				size: "large",
				fields: [
					{
						fieldname: "posting_date",
						label: __("Posting Date"),
						fieldtype: "Date",
						default: frappe.datetime.get_today(),
						reqd: 1,
					},
					{
						fieldname: "amount",
						label: __("Amount"),
						fieldtype: "Currency",
						reqd: 1,
						default: default_amount || undefined,
					},
					{ fieldname: "cb1", fieldtype: "Column Break" },
					{ fieldname: "cheque_no", label: __("Reference No"), fieldtype: "Data" },
					{ fieldname: "cheque_date", label: __("Reference Date"), fieldtype: "Date" },
					{ fieldname: "sec_accounts", fieldtype: "Section Break", label: __("Accounts") },
					{
						fieldname: "pay_to_account",
						label: __("Pay To: Bank/Cash (Debit)"),
						fieldtype: "Link",
						options: "Account",
						reqd: 1,
						get_query: () => ({
							filters: {
								is_group: 0,
								...(frm.doc.company ? { company: frm.doc.company } : {}),
								account_type: ["in", ["Bank", "Cash"]],
							},
						}),
					},
					{ fieldname: "cb2", fieldtype: "Column Break" },
					{
						fieldname: "pay_from_account",
						label: __("Pay From: Container Deposit (Credit)"),
						fieldtype: "Link",
						options: "Account",
						reqd: 1,
						default: deposit_account || undefined,
						get_query: () => ({
							filters: {
								is_group: 0,
								...(frm.doc.company ? { company: frm.doc.company } : {}),
							},
						}),
					},
					{ fieldname: "sec_remark", fieldtype: "Section Break" },
					{ fieldname: "user_remark", label: __("Remark"), fieldtype: "Small Text" },
				],
				primary_action_label: __("Create Journal Entry"),
				primary_action(values) {
					frappe.call({
						method:
							"cgm_shipping.cgm_worldwide_shipping.doctype.bill_of_lading.bill_of_lading.create_deposit_refund_from_project",
						args: {
							project: frm.doc.name,
							amount: values.amount,
							pay_from_account: values.pay_from_account,
							pay_to_account: values.pay_to_account,
							posting_date: values.posting_date,
							cheque_no: values.cheque_no,
							cheque_date: values.cheque_date,
							user_remark: values.user_remark,
						},
						freeze: true,
						freeze_message: __("Creating Journal Entry…"),
						callback(je_r) {
							if (je_r.exc || !je_r.message) {
								return;
							}
							dialog.hide();
							frappe.show_alert({
								message: __("Draft Journal Entry {0} created", [je_r.message]),
								indicator: "green",
							});
							frm.reload_doc();
							frappe.set_route("Form", "Journal Entry", je_r.message);
						},
					});
				},
			});
			dialog.show();
		},
	});
}

// A template step marked "Confirmed From Shipment Actions" (air export arrival) is
// confirmed here by anyone who can open the shipment.
function setup_confirm_from_shipment_button(frm) {
	frappe.call({
		method: "cgm_shipping.cgm_worldwide_shipping.customizations.shipment_arrival.pending_confirmation",
		args: { project: frm.doc.name },
		callback: (r) => {
			const step = r.message;
			if (!step) {
				return;
			}
			frm.remove_custom_button(step.subject, CGM_PROJECT_ACTIONS);
			frm.add_custom_button(
				step.subject,
				() => {
					const dialog = new frappe.ui.Dialog({
						title: step.subject,
						fields: [
							{
								fieldname: "ata",
								fieldtype: "Date",
								label: __("Actual Time of Arrival (ATA)"),
								reqd: 1,
								default: frm.doc.custom_actual_time_of_arrival_ata || frappe.datetime.get_today(),
							},
							{
								fieldname: "ata_time",
								fieldtype: "Time",
								label: __("Arrival Time"),
								reqd: 1,
								default: frm.doc.custom_actual_arrival_time || frappe.datetime.now_time(),
							},
						],
						primary_action_label: __("Confirm Arrival"),
						primary_action: ({ ata, ata_time }) => {
							dialog.hide();
							frappe.call({
								method: "cgm_shipping.cgm_worldwide_shipping.customizations.shipment_arrival.confirm_from_shipment",
								args: { project: frm.doc.name, ata, ata_time },
								freeze: true,
								callback: () => frm.reload_doc(),
							});
						},
					});
					dialog.show();
				},
				CGM_PROJECT_ACTIONS
			);
		},
	});
}

function setup_project_toolbar_buttons(frm) {
	if (!frm.doc.name || frm.is_new()) {
		return;
	}

	setup_port_arrival_confirmation_button(frm);
	setup_confirm_from_shipment_button(frm);
	setup_cancel_project_button(frm);
	setup_create_container_allocation_button(frm);
	setup_add_bill_of_lading_button(frm);
	setup_company_deposit_invoice_button(frm);
	setup_project_deposit_refund_buttons(frm);

	frm.add_custom_button(__("Clearance Tasks"), () => open_project_clearance_tasks(frm)).addClass(
		"btn-primary"
	);
	frm.add_custom_button(__("Container Tracker"), () => {
		frappe.set_route("List", "Container Tracker", { project: frm.doc.name });
	}, __("View"));
	frm.add_custom_button(__("Container Tracking Report"), () => {
		frappe.set_route("query-report", "Container Tracking Detail", {
			project: frm.doc.name,
		});
	}, __("View"));
	frm.add_custom_button(__("Container Ops Board"), () => {
		frappe.route_options = { project: frm.doc.name };
		frappe.set_route("container-ops-board");
	}, __("View"));
	frm.add_custom_button(__("Post Container Charge Accrual"), () => {
		post_container_charge_accrual(frm);
	}, CGM_PROJECT_ACTIONS);
	frm.add_custom_button(__("Material Requests"), () => {
		frappe.set_route("List", "Material Request", { custom_project: frm.doc.name });
	}, __("View"));
	frm.add_custom_button(__("Material Request Funding"), () => {
		frappe.set_route("query-report", "Material Request Funding", {
			project: frm.doc.name,
		});
	}, __("View"));
	frm.add_custom_button(__("Project Expense Summary"), () => {
		frappe.set_route("query-report", "Project Expense Summary", {
			project: frm.doc.name,
		});
	}, __("View"));
	frm.add_custom_button(__("View Journal Entries"), () => {
		open_project_finance_journal_entries(frm);
	}, __("View"));
	frm.add_custom_button(__("Daily Status"), () => {
		frappe.new_doc("Daily Status Update");
	}, __("View"));
	frm.add_custom_button(__("Seal Record"), () => {
		frappe.new_doc("Seal Record", { project: frm.doc.name });
	}, __("View"));
	frm.page.set_inner_btn_group_as_primary(__("View"));
	schedule_project_inner_actions_menu(frm);
}

frappe.ui.form.on("Project", {
	onload(frm) {
		try {
			if (frm.is_new() && frm.fields_dict.custom_opened_date && !frm.doc.custom_opened_date) {
				frm.set_value("custom_opened_date", frappe.datetime.get_today());
			}
			if (frm.doc.customer && !frm.doc.custom_consignee) {
				sync_consignee_from_customer(frm);
			}
		} catch (err) {
			console.error("CGM Project onload failed", err);
		}
	},

	onload_post_render(frm) {
		ensure_project_form_layout_visible(frm);
		setTimeout(() => ensure_project_form_layout_visible(frm), 0);
	},

	customer(frm) {
		sync_consignee_from_customer(frm);
		setup_customer_batch_autocomplete(frm);
	},

	refresh(frm) {
		// Toolbar buttons first — other setup must not prevent these from appearing.
		try {
			setup_project_toolbar_buttons(frm);
		} catch (err) {
			console.error("CGM Project toolbar setup failed", err);
		}

		try {
			toggle_project_transport_reference_fields(frm);
			setup_customer_batch_autocomplete(frm);

			if (frm.doc.custom_shipment_status) {
				const indicator = project_clearance_indicator(frm.doc);
				if (indicator) {
					frm.page.set_indicator(indicator[0], indicator[1]);
				}
			}

			render_shipment_progress_chart(frm);
			refresh_project_costing_currency_display(frm);
			configure_project_document_grid(frm);
			configure_project_status_fields(frm);
			configure_project_container_grid(frm);
			refresh_project_deposit_refund_mirror(frm);
			render_project_operational_updates(frm);
			render_project_task_attachments(frm);

			// Sync auto business name to Project Reference only — never CGM Ref No
			// (company-entered, independent of project_name).
			if (
				frm.is_new() &&
				frm.doc.project_name &&
				frm.fields_dict.custom_project_reference &&
				!frm.doc.custom_project_reference
			) {
				frm.set_value("custom_project_reference", frm.doc.project_name);
			}

			ensure_project_form_layout_visible(frm);
			setTimeout(() => ensure_project_form_layout_visible(frm), 0);
		} catch (err) {
			console.error("CGM Project refresh failed", err);
			ensure_project_form_layout_visible(frm);
		}
	},

	after_workflow_action(frm) {
		schedule_project_inner_actions_menu(frm);
	},

	workflow_state(frm) {
		schedule_project_inner_actions_menu(frm);
	},

	project_name(frm) {
		if (
			frm.fields_dict.custom_project_reference &&
			frm.doc.project_name &&
			!frm.doc.custom_project_reference
		) {
			frm.set_value("custom_project_reference", frm.doc.project_name);
		}
	},

	custom_mode_of_transport(frm) {
		toggle_project_transport_reference_fields(frm);
	},

	custom_shipment_type(frm) {
		toggle_project_transport_reference_fields(frm);
	},

	custom_cargo_type(frm) {
		toggle_project_transport_reference_fields(frm);
	},

	custom_booking_confirmation(frm) {
		toggle_project_transport_reference_fields(frm);
	},

	custom_bill_of_lading(frm) {
		toggle_project_transport_reference_fields(frm);
		setup_add_bill_of_lading_button(frm);
	},

	custom_shipment_status(frm) {
		cgm_configure_project_status_fields(frm);
	},

	custom_inspection_notification_status(frm) {
		cgm_configure_project_status_fields(frm);
	},
});
