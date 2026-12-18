// CGM Task Template — Required Document Types picker.
//
// The field is stored as a comma-separated Data field. It cannot be a Table
// MultiSelect: CGM Task Template Item is itself a child table and Frappe does
// not support a table inside a table (see fix_cgm_task_template_item_nested_table).
// MultiSelectList is a client-only control, so it is applied here at runtime.
//
// This uses grid.update_docfield_property rather than layout.replace_field: it
// writes the property onto every row's docfield and the grid's own before any
// row form is built, so there is no control to swap after render and no retry
// timers. The previous approach replaced the control post-render and passed no
// `render` flag, so replace_field built the control without its input and the
// row kept showing a plain text box with no Document Type list.

// Frappe's MultiSelectList was written for filters, not form fields: it never reads the
// value a document already holds (so a saved "CI, PKL" showed as an empty box) and it
// hands back a list. This version stores and reads the comma-separated text this Data
// field has always held, and shows the selected codes instead of "2 values selected".
function csv_to_list(value) {
	if (Array.isArray(value)) {
		return value.map((v) => String(v).trim()).filter(Boolean);
	}
	return String(value || "")
		.split(",")
		.map((v) => v.trim())
		.filter(Boolean);
}

frappe.ui.form.ControlCgmCsvMultiSelectList = class ControlCgmCsvMultiSelectList extends (
	frappe.ui.form.ControlMultiSelectList
) {
	get_value() {
		return (this.values || []).join(", ");
	}

	// The parent calls this with "" and relies on callers reading get_value() (it was
	// built for filters). Inside a form that wrote "" to the document on every pick,
	// so pass the real value.
	parse_validate_and_set_in_model(_value, e) {
		return super.parse_validate_and_set_in_model(this.get_value(), e);
	}

	set_value(value) {
		return super.set_value(csv_to_list(value));
	}

	// Called on every refresh with what the document holds. Show it without writing
	// it back, so opening a row never marks the template Not Saved.
	set_input(value) {
		this.last_value = this.value;
		this.value = value;
		const was_inside = this.inside_change_event;
		this.inside_change_event = true;
		try {
			super.set_value(csv_to_list(value));
		} finally {
			// Restore, not clear: Frappe may be in the middle of its own change event.
			this.inside_change_event = was_inside;
		}
	}

	update_status() {
		const values = this.values || [];
		this.set_status(values.length ? frappe.utils.escape_html(values.join(", ")) : this.get_placeholder_text());
	}
};

let _document_type_names_promise = null;

function load_document_type_names() {
	if (!_document_type_names_promise) {
		_document_type_names_promise = frappe.db
			.get_list("Document Type", {
				fields: ["name"],
				limit: 500,
				order_by: "name asc",
			})
			.then((rows) => {
				const names = (rows || []).map((r) => r.name).filter(Boolean);
				// Never cache an empty result: one transient failure would otherwise
				// leave the picker empty for the rest of the desk session.
				if (!names.length) {
					_document_type_names_promise = null;
				}
				return names;
			})
			.catch((err) => {
				_document_type_names_promise = null;
				// eslint-disable-next-line no-console
				console.error("CGM: could not load the Document Type list", err);
				return [];
			});
	}
	return _document_type_names_promise;
}

function document_type_options(txt) {
	return load_document_type_names().then((names) => {
		const query = (txt || "").trim().toLowerCase();
		return names
			.filter((name) => !query || name.toLowerCase().includes(query))
			.map((name) => ({
				value: name,
				label: name,
				description: __("Document Type"),
			}));
	});
}

function apply_document_type_picker(frm) {
	const grid = frm.fields_dict.tasks?.grid;
	if (!grid || grid._cgm_document_type_picker) {
		return;
	}
	// update_docfield_property is a no-op until the rows exist. Claiming the picker
	// was applied here would leave a plain text box until the page was reloaded.
	if (!grid.grid_rows) {
		return;
	}
	try {
		grid.update_docfield_property("required_document_types", "fieldtype", "CgmCsvMultiSelectList");
		grid.update_docfield_property("required_document_types", "get_data", document_type_options);
		// Values are validated server-side in CGMTaskTemplate.validate.
		grid.update_docfield_property("required_document_types", "ignore_validation", 1);
		grid._cgm_document_type_picker = true;
	} catch (err) {
		// update_docfield_property throws if the field is missing (e.g. an older
		// site before migrate). Leave the plain Data control rather than break the form.
		// eslint-disable-next-line no-console
		console.error("CGM: could not apply the Document Type picker", err);
	}
}

frappe.ui.form.on("CGM Task Template", {
	refresh(frm) {
		apply_document_type_picker(frm);
	},
});
