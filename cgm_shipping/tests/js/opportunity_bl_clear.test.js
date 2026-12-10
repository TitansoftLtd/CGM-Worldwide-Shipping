// Saving an Opportunity wiped the Client Reference No the user had just typed.
//
// The form refresh that follows every save called sync_bl_from_clients_documents,
// which found no Bill of Lading and called clear_bl_derived_opportunity_fields on
// the whole "BL-derived" set. Before the first save frm.is_new() held that branch
// back, so the damage only appeared the moment you pressed Save. The reference is
// mandatory, so the form then blanked it and demanded it again.
//
// Two things are pinned here: the client reference is not BL-derived at all, and a
// refresh never clears. Dropping the BL still does.
//
// Run by cgm_shipping/tests/test_opportunity_bl_clear.py, or directly:
//     node cgm_shipping/tests/js/opportunity_bl_clear.test.js
const fs = require("fs");
const vm = require("vm");
const path = require("path");

const SRC =
	process.env.CGM_OPPORTUNITY_JS ||
	path.join(__dirname, "..", "..", "public", "js", "crm_opportunity.js");

const noop = () => {};

function load() {
	const ctx = {
		console,
		locals: {},
		__: (s) => s,
		setTimeout,
		clearTimeout,
		frappe: {
			ui: { form: { on: noop, ControlData: function () {} } },
			model: { set_value: noop, get_value: noop, with_doc: noop },
			meta: { get_docfield: () => null, has_field: () => false, get_docfields: () => [] },
			utils: { escape_html: (s) => s },
			datetime: { str_to_user: (s) => s, now_datetime: () => "", get_today: () => "" },
			provide: noop, call: noop, msgprint: noop, show_alert: noop, throw: noop,
			db: { get_value: () => Promise.resolve({}), get_list: () => Promise.resolve([]) },
			user: { has_role: () => false },
			session: { user: "x" },
			realtime: { on: noop },
			router: {}, set_route: noop, confirm: noop, warn: noop, prompt: noop,
			dom: {}, views: {},
		},
		cint: (v) => parseInt(v || 0, 10),
		flt: (v) => parseFloat(v || 0),
		erpnext: { utils: {} },
		cgm_shipping: {
			opportunity_shipment: {
				init_intake_wizard: noop,
				refresh_wizard_ui: () => Promise.resolve(),
				_ensure_clearance_station_fields_visible: noop,
				on_after_save: noop,
				apply_pending_awb_from_submit: noop,
				apply_pending_booking_from_submit: noop,
				sync_from_linked_booking: noop,
				sync_from_linked_awb: noop,
			},
		},
		cur_frm: null,
		$: Object.assign(() => ({ on: noop, find: () => ({ on: noop }), appendTo: noop }), {
			extend: Object.assign,
		}),
	};
	vm.createContext(ctx);
	vm.runInContext(fs.readFileSync(SRC, "utf8"), ctx);
	return ctx;
}

const ctx = load();

// These four read the doctype meta, which a stub cannot answer. The clearing logic
// is what regressed, so pin the field names and let the test drive that directly.
ctx.get_opportunity_bl_link_field = () => "custom_bill_of_lading";
ctx.get_container_table_field = () => "custom_containers";
ctx.get_quantity_field = () => "custom_quantity";
ctx.find_bl_clients_document_row = (frm) => (frm.doc.custom_clients_documents || [])[0] || null;

function makeFrm(overrides = {}) {
	return {
		doc: Object.assign(
			{
				docstatus: 0,
				custom_client_refrence_no: "6363",
				custom_batch_no: "BATCH-1",
				custom_quantity: "5",
				custom_containers: [{ container_number: "ABCU1234567" }],
				custom_bill_of_lading: null,
				custom_clients_documents: [],
			},
			overrides
		),
		fields_dict: {
			custom_client_refrence_no: {},
			custom_batch_no: {},
			custom_quantity: {},
		},
		sets: [],
		cleared: [],
		set_value(fieldname, value) {
			this.doc[fieldname] = value;
			this.sets.push(fieldname);
		},
		clear_table(fieldname) {
			this.doc[fieldname] = [];
			this.cleared.push(fieldname);
		},
		refresh_field: noop,
		is_new: () => false,
	};
}

let failures = 0;
function check(label, condition) {
	if (condition) {
		console.log("  ok  " + label);
	} else {
		failures += 1;
		console.log("  FAIL  " + label);
	}
}

// 1. The reference is not BL-derived, so a deliberate clear must leave it alone.
let frm = makeFrm();
ctx.clear_bl_derived_opportunity_fields(frm);
check("the client reference survives a deliberate clear", frm.doc.custom_client_refrence_no === "6363");
check("the batch number is still cleared", frm.doc.custom_batch_no === "");
check("the container table is still cleared", frm.cleared.includes("custom_containers"));
check("the quantity is still cleared", frm.doc.custom_quantity === "");

// 2. The reported bug: the refresh after a save must not clear anything.
frm = makeFrm();
ctx.sync_bl_from_clients_documents(frm, { silent: true });
check("a refresh with no BL writes nothing at all", frm.sets.length === 0 && frm.cleared.length === 0);
check("the client reference is intact after a refresh", frm.doc.custom_client_refrence_no === "6363");
check("the batch number is intact after a refresh", frm.doc.custom_batch_no === "BATCH-1");
check("the containers are intact after a refresh", frm.doc.custom_containers.length === 1);

// 3. Dropping the BL still retires its data.
frm = makeFrm();
ctx.clear_bl_derived_opportunity_fields_if_unlinked(frm);
check("unlinking clears the batch number", frm.doc.custom_batch_no === "");
check("unlinking clears the containers", frm.cleared.includes("custom_containers"));
check("unlinking keeps the client reference", frm.doc.custom_client_refrence_no === "6363");

// 4. A BL that is still attached keeps its data.
frm = makeFrm({ custom_bill_of_lading: "BL-0001" });
ctx.clear_bl_derived_opportunity_fields_if_unlinked(frm);
check("a linked BL is left untouched", frm.sets.length === 0 && frm.cleared.length === 0);

frm = makeFrm({ custom_clients_documents: [{ document_type: "Bill of Lading" }] });
ctx.clear_bl_derived_opportunity_fields_if_unlinked(frm);
check("a BL still in the documents table is left untouched", frm.sets.length === 0 && frm.cleared.length === 0);

// 5. A submitted Opportunity is never rewritten.
frm = makeFrm({ docstatus: 1 });
ctx.clear_bl_derived_opportunity_fields_if_unlinked(frm);
check("a submitted Opportunity is never cleared", frm.sets.length === 0 && frm.cleared.length === 0);

console.log(failures ? `\nFAIL (${failures})` : "\nPASS");
process.exit(failures ? 1 : 0);
