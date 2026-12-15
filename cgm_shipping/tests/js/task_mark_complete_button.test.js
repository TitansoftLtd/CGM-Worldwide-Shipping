// An Auto Complete task that never auto-completed had no way to be closed.
//
// Steps 1 and 2 of the sea templates complete themselves when the task plan is built,
// but only if client documents are already attached at that instant. Open a shipment
// before the paperwork arrives and the automation returns early, leaving both steps
// Open forever: nothing re-checks afterwards. The form then hid "Mark Completed" for
// every Auto Complete task whatever its status, so the only action left was "View".
// PROJ-0034 sat like that from August to December.
//
// The button already refuses to draw on a Completed task, so the role never needed to
// be in the hide rule. These cases pin that, and that the genuinely automated roles
// (application and finance steps, which close through their own flows) still hide it.
//
// Run by cgm_shipping/tests/test_task_mark_complete_button.py, or directly:
//     node cgm_shipping/tests/js/task_mark_complete_button.test.js
const fs = require("fs");
const vm = require("vm");
const path = require("path");

const SRC =
	process.env.CGM_TASK_JS ||
	path.join(__dirname, "..", "..", "public", "js", "task.js");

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

function ui(role, status = "Open", extra = {}) {
	return ctx.ui_from_task_role({
		doc: Object.assign({ custom_task_role: role, status, docstatus: 0 }, extra),
	});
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

// The reported case: a stuck intake task must offer a way to close it.
const stuck = ui("Auto Complete", "Open");
check("a stuck Auto Complete task keeps Mark Completed", stuck.hide_mark_complete === false);
check("nothing else suppresses the button on it", !stuck.show_payments && !stuck.show_permits);

// The button's own guard, not the role, is what hides it once the step is done.
check(
	"the role alone no longer hides the button once Completed",
	ui("Auto Complete", "Completed").hide_mark_complete === false
);
check(
	"a completed Auto Complete task still shows its intake note",
	ui("Auto Complete", "Completed").auto_intake_intro === true
);
check(
	"an open one shows no intake note",
	ui("Auto Complete", "Open").auto_intake_intro === false
);

// Steps that close through their own application / finance flow keep hiding it.
for (const role of ["Application", "Finance Payment", "Permit Application", "Permit Finance"]) {
	check(`${role} still hides Mark Completed`, ui(role).hide_mark_complete === true);
}

// Ordinary steps are unaffected.
for (const role of ["Standard", "Document", "Document Checkpoint"]) {
	check(`${role} still offers Mark Completed`, ui(role).hide_mark_complete === false);
}

console.log(failures ? `\nFAIL (${failures})` : "\nPASS");
process.exit(failures ? 1 : 0);
