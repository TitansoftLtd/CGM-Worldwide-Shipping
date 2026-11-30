// Copyright (c) 2026, CGM Worldwide Shipping and contributors
// For license information, please see license.txt

// The Access tab, built like Role's Users tab: a list of people with an Add User
// dialog and a Remove on each row.
//
// It works before the record exists. On a new document the rows are held on the form
// and saved with it, so access can be set before anyone could ever open it. Once the
// document is saved each change is written on its own, with no save to remember.

const METHODS = "cgm_shipping.cgm_worldwide_shipping.doctype.document_register.document_register";
const ACCESS_FIELD = "access_users";
const ACCESS_DOCTYPE = "Document Register Access";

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

// Who and when, filled as soon as the file lands rather than on save. The server
// fills either one if it arrives empty, so this is display, not the record of truth.
frappe.ui.form.on("Document Register File", {
	file(frm, cdt, cdn) {
		const row = locals[cdt][cdn];
		if (!row.file) return;
		if (!row.uploaded_by) {
			frappe.model.set_value(cdt, cdn, "uploaded_by", frappe.session.user);
		}
		if (!row.uploaded_on) {
			frappe.model.set_value(cdt, cdn, "uploaded_on", frappe.datetime.now_datetime());
		}
	},
});

class AccessTab {
	constructor(frm) {
		this.frm = frm;
	}

	get unsaved() {
		return this.frm.is_new();
	}

	get can_manage() {
		// On a new document the person filling it in is the creator-to-be.
		return (
			this.unsaved ||
			this.frm.doc.owner === frappe.session.user ||
			frappe.user.has_role("System Manager")
		);
	}

	get rows() {
		return this.frm.doc[ACCESS_FIELD] || [];
	}

	get wrapper() {
		const field = this.frm.fields_dict.access_html;
		return field ? field.$wrapper : null;
	}

	build() {
		const wrapper = this.wrapper && this.wrapper.empty();
		if (!wrapper) return;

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
		if (!this.unsaved) {
			return frappe
				.xcall(`${METHODS}.get_access_users`, { name: this.frm.doc.name })
				.then((rows) => rows || []);
		}

		// Not saved yet, so the names live on the form. Look up who they are to show.
		const rows = this.rows;
		if (!rows.length) return Promise.resolve([]);

		return frappe.db
			.get_list("User", {
				filters: { name: ["in", rows.map((row) => row.user)] },
				fields: ["name", "full_name", "email"],
				limit: 0,
			})
			.then((users) => {
				const known = {};
				(users || []).forEach((user) => (known[user.name] = user));
				return rows.map((row) => {
					const user = known[row.user] || {};
					return {
						name: row.user,
						full_name: user.full_name || row.user,
						email: user.email || row.user,
						can_edit: row.can_edit,
					};
				});
			});
	}

	// A saved document is written one change at a time, and the reload that follows
	// would roll back anything else left unsaved on the form.
	guard_unsaved() {
		if (this.unsaved || !this.frm.is_dirty()) return true;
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
		const exclude = listed.concat([this.frm.doc.owner || frappe.session.user]);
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
				const can_edit = values.can_edit ? 1 : 0;
				if (this.unsaved) {
					this.add_locally(values.user, can_edit);
					dialog.hide();
					return;
				}
				this.write("add_access_user", { user: values.user, can_edit }).then(() =>
					dialog.hide()
				);
			},
		});
		dialog.show();
	}

	toggle_edit(row) {
		if (!this.guard_unsaved()) return;

		if (this.unsaved) {
			const local = this.rows.find((r) => r.user === row.name);
			if (local) local.can_edit = local.can_edit ? 0 : 1;
			this.after_local_change();
			return;
		}
		this.write("set_can_edit", { user: row.name, can_edit: row.can_edit ? 0 : 1 });
	}

	remove(row) {
		if (!this.guard_unsaved()) return;

		const label = frappe.utils.escape_html(row.full_name || row.name);
		frappe.confirm(
			__("Remove {0}? They will no longer be able to open this document.", [label]),
			() => {
				if (this.unsaved) {
					this.frm.doc[ACCESS_FIELD] = this.rows.filter((r) => r.user !== row.name);
					this.after_local_change();
					return;
				}
				this.write("remove_access_user", { user: row.name });
			}
		);
	}

	add_locally(user, can_edit) {
		const row = frappe.model.add_child(this.frm.doc, ACCESS_DOCTYPE, ACCESS_FIELD);
		row.user = user;
		row.can_edit = can_edit;
		this.after_local_change();
	}

	after_local_change() {
		this.rows.forEach((row, index) => (row.idx = index + 1));
		this.frm.refresh_field(ACCESS_FIELD);
		this.frm.dirty();
		this.refresh();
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
