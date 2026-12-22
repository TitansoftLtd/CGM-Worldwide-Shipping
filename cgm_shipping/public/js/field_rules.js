// Shipment Type > Field Visibility rules.
//
// Each Shipment Type can list fields per document (Opportunity, Project, Booking Confirmation,
// Bill of Lading, Air Waybill) to Hide, Show or make Read Only. Nothing here names a
// shipment type or a field: edit the rows on the Shipment Type and it takes effect.

frappe.provide("cgm_shipping.field_rules");

(function () {
	const RULE_METHOD =
		"cgm_shipping.cgm_worldwide_shipping.doctype.shipment_type.shipment_type.get_field_rules";
	const cache = {};
	// Rules already fetched, so a refresh can apply them in the same tick it changes fields
	// instead of 300ms later (which showed as a field appearing, then vanishing).
	const resolved = {};

	// Opportunity keeps its shipment type in a custom field.
	const SHIPMENT_TYPE_FIELD = {
		Opportunity: "custom_shipment_type",
		Project: "custom_shipment_type",
		"Booking Confirmation": "shipment_type",
		"Bill of Lading": "shipment_type",
		"Air Waybill": "shipment_type",
	};

	cgm_shipping.field_rules.load = function (shipment_type) {
		if (!shipment_type) {
			return Promise.resolve({});
		}
		if (!cache[shipment_type]) {
			cache[shipment_type] = frappe
				.xcall(RULE_METHOD, { shipment_type })
				.catch(() => ({}))
				.then((all) => {
					resolved[shipment_type] = all || {};
					return all;
				});
		}
		return cache[shipment_type];
	};

	cgm_shipping.field_rules.clear_cache = function () {
		Object.keys(cache).forEach((key) => delete cache[key]);
		Object.keys(resolved).forEach((key) => delete resolved[key]);
	};

	// Only touch a property that differs, and redraw a field only when something changed,
	// so repeated calls (the Opportunity form refreshes often) cause no flicker.
	function set_prop(frm, fieldname, prop, value) {
		const df = frm.fields_dict[fieldname].df;
		if ((df[prop] || 0) === (value || 0) && (df[prop] || "") === (value || "")) {
			return false;
		}
		df[prop] = value;
		return true;
	}

	cgm_shipping.field_rules.apply = function (frm) {
		const type_field = SHIPMENT_TYPE_FIELD[frm.doctype];
		if (!type_field) {
			return Promise.resolve();
		}
		const shipment_type = frm.doc[type_field];
		return cgm_shipping.field_rules.load(shipment_type).then((all) => {
			if (cur_frm !== frm || frm.doc[type_field] !== shipment_type) {
				return;
			}
			apply_rules(frm, all);
		});
	};

	function apply_rules(frm, all) {
		{
			const rules = (all || {})[frm.doctype] || {};
			// Put back any field this form's previous Shipment Type had changed but the
			// current one does not mention, so switching type never leaves fields stuck.
			const originals = (frm._cgm_rule_originals = frm._cgm_rule_originals || {});
			Object.keys(originals).forEach((fieldname) => {
				if (rules[fieldname] || !frm.fields_dict[fieldname]) {
					return;
				}
				let restored = false;
				Object.keys(originals[fieldname]).forEach((prop) => {
					restored = set_prop(frm, fieldname, prop, originals[fieldname][prop]) || restored;
				});
				delete originals[fieldname];
				if (restored) {
					frm.refresh_field(fieldname);
				}
			});
			Object.keys(rules).forEach((fieldname) => {
				const field = frm.fields_dict[fieldname];
				if (!field) {
					return;
				}
				const behaviour = rules[fieldname];
				if (!originals[fieldname]) {
					const df = field.df;
					originals[fieldname] = {
						hidden: df.hidden || 0,
						reqd: df.reqd || 0,
						read_only: df.read_only || 0,
						depends_on: df.depends_on || "",
					};
				}
				let changed = false;
				if (behaviour === "Hide") {
					changed = set_prop(frm, fieldname, "hidden", 1) || changed;
					changed = set_prop(frm, fieldname, "reqd", 0) || changed;
				} else if (behaviour === "Read Only") {
					// Lock only; the form's own rules still decide when it appears.
					changed = set_prop(frm, fieldname, "read_only", 1) || changed;
				} else {
					// Show: reveal the field even when the form hides it by default.
					changed = set_prop(frm, fieldname, "depends_on", "") || changed;
					changed = set_prop(frm, fieldname, "hidden", 0) || changed;
				}
				if (changed) {
					frm.refresh_field(fieldname);
				}
			});
		}
	}

	// Other scripts re-show fields while a form refreshes, so apply the rules after they
	// settle. One pending run per form, however many times this is asked for.
	function apply_later(frm) {
		const type_field = SHIPMENT_TYPE_FIELD[frm.doctype];
		const known = type_field && resolved[frm.doc[type_field]];
		if (known && cur_frm === frm) {
			// Rules are already here: apply now, so a field the form just hid or showed
			// is corrected before the screen paints. The delayed pass below still wins
			// over scripts that re-show fields as the form settles.
			apply_rules(frm, known);
		}
		clearTimeout(frm._cgm_field_rules_timer);
		frm._cgm_field_rules_timer = setTimeout(() => cgm_shipping.field_rules.apply(frm), 300);
	}

	cgm_shipping.field_rules.apply_later = apply_later;

	Object.keys(SHIPMENT_TYPE_FIELD).forEach((doctype) => {
		// Fetch the rules before the first refresh so that refresh can apply them at once.
		const handlers = {
			refresh: apply_later,
			onload: (frm) => cgm_shipping.field_rules.load(frm.doc[SHIPMENT_TYPE_FIELD[frm.doctype]]),
		};
		handlers[SHIPMENT_TYPE_FIELD[doctype]] = apply_later;
		frappe.ui.form.on(doctype, handlers);
	});
})();
