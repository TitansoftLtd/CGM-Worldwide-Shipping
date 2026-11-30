// Copyright (c) 2026, CGM Worldwide Shipping and contributors
// For license information, please see license.txt

// The Access tab, built like Role's Users tab: a list of people with an Add User
// dialog, writing straight away rather than waiting on a form save.

const METHODS = "cgm_shipping.cgm_worldwide_shipping.doctype.document_register.document_register";

frappe.ui.form.on("Document Register", {
	refresh(frm) {
		frm.access_tab = new AccessTab(frm);
		frm.access_tab.build();
	},

	on_tab_change(frm) {
		const active = frm.get_active_tab && frm.get_active_tab();
		const fieldname = active && active.df && active.df.fieldname;
		if (fieldname === "access_tab" && frm.access_tab) frm.access_tab.refresh();
	},
});

class AccessTab {
	constructor(frm) {
		this.frm = frm;
	}

	get can_manage() {
		return (
			this.frm.doc.owner === frappe.session.user || frappe.user.has_role("System Manager")
		);
	}

	get wrapper() {
		const field = this.frm.fields_dict.access_html;
		return field ? field.$wrapper : null;
	}

	build() {
		const wrapper = this.wrapper && this.wrapper.empty();
		if (!wrapper) return;

		if (this.frm.is_new()) {
			wrapper.html(
				`<div class="text-muted">${__(
					"Save this document first to choose who can open it."
				)}</div>`
			);
			return;
		}

		// EmbeddedList is lazy (not in the desk bundle).
		frappe
			.require("embedded_list.bundle.js")
			.then(() => {
				this.list = new frappe.ui.EmbeddedList(
					Object.assign({ wrapper, show_index: true, show_search: false }, this.config())
				);
				this.list.refresh();
			})
			.catch((e) => {
				// a failed lazy load must not leave the tab silently blank
				console.error("Document Register: failed to load embedded_list.bundle.js", e);
				wrapper.html(
					`<div class="text-danger">${__(
						"Could not load this section. Please refresh the page."
					)}</div>`
				);
			});
	}

	refresh() {
		this.list ? this.list.refresh() : this.build();
	}

	config() {
		return {
			description: __(
				"Listing nobody leaves this document open to everyone who can use the Document Register. Name even one person and only they, plus you, can open it."
			),
			empty_message: __("Open to everyone who can use the Document Register."),
			empty_icon: "users",
			no_match_message: __("No matching users."),
			add_button: this.can_manage ? { label: __("Add User"), action: () => this.add() } : null,
			columns: this.columns(),
			get_data: () => this.get_data(),
		};
	}

	columns() {
		const columns = [
			{
				label: __("Full Name"),
				fieldname: "full_name",
				type: "link",
				text: (row) => row.full_name || row.name,
				route: (row) => ["Form", "User", row.name],
			},
			{ label: __("Email"), fieldname: "email" },
			{ label: __("Can Edit"), fieldname: "can_edit", type: "check", align: "center" },
		];

		if (this.can_manage) {
			columns.push({
				type: "actions",
				actions: [
					{
						label: __("Allow or stop editing"),
						icon: "edit",
						action: (row) => this.toggle_edit(row),
					},
					{
						label: __("Remove"),
						icon: "x",
						danger: true,
						action: (row) => this.remove(row),
					},
				],
			});
		}
		return columns;
	}

	get_data() {
		return frappe
			.xcall(`${METHODS}.get_access_users`, { name: this.frm.doc.name })
			.then((rows) => rows || []);
	}

	// Each write saves the record, so an unsaved form would be rolled back by the
	// reload that follows.
	guard_unsaved() {
		if (!this.frm.is_dirty()) return true;
		frappe.msgprint({
			title: __("Unsaved Changes"),
			message: __("Save this document before changing who can open it."),
			indicator: "orange",
		});
		return false;
	}

	add() {
		if (!this.guard_unsaved()) return;

		const listed = (this.list.data || []).map((row) => row.name);
		const exclude = listed.concat([this.frm.doc.owner]);
		const dialog = new frappe.ui.Dialog({
			title: __("Add User"),
			fields: [
				{
					label: __("User"),
					fieldname: "user",
					fieldtype: "Link",
					options: "User",
					reqd: 1,
					get_query: () => ({
						filters: { enabled: 1, name: ["not in", exclude.length ? exclude : [""]] },
					}),
				},
				{
					label: __("Can edit this document"),
					fieldname: "can_edit",
					fieldtype: "Check",
					default: 0,
					description: __("Leave off to let them read and download only."),
				},
			],
			primary_action_label: __("Add"),
			primary_action: (values) => {
				this.write("add_access_user", {
					user: values.user,
					can_edit: values.can_edit ? 1 : 0,
				}).then(() => dialog.hide());
			},
		});
		dialog.show();
	}

	toggle_edit(row) {
		if (!this.guard_unsaved()) return;
		this.write("set_can_edit", { user: row.name, can_edit: row.can_edit ? 0 : 1 });
	}

	remove(row) {
		if (!this.guard_unsaved()) return;
		frappe.confirm(
			__("Remove {0}? They will no longer be able to open this document.", [
				frappe.utils.escape_html(row.full_name || row.name),
			]),
			() => this.write("remove_access_user", { user: row.name })
		);
	}

	write(method, args) {
		return frappe
			.xcall(`${METHODS}.${method}`, Object.assign({ name: this.frm.doc.name }, args))
			.then(() => this.frm.reload_doc())
			.catch((e) => {
				frappe.show_alert({
					message: e.message || __("Could not change access."),
					indicator: "red",
				});
				throw e;
			});
	}
}
