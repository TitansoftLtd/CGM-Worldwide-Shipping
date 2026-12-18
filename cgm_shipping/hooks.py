app_name = "cgm_shipping"
app_title = "CGM Worldwide Shipping"
app_publisher = "Titansoft Limited"
app_description = "CGM Customizations"
app_email = "nkubitudouglas@gmail.com"
app_license = "mit"

naming_series_variables = {
	"MMYY": [
		"cgm_shipping.cgm_worldwide_shipping.customizations.sales_invoice.parse_mmyy_naming_series_variable"
	],
}

# Apps
# ------------------

# required_apps = []

# Each item in the list will be shown as an app in the apps page
# add_to_apps_screen = [
# 	{
# 		"name": "cgm_shipping",
# 		"logo": "/assets/cgm_shipping/logo.png",
# 		"title": "CGM Worldwide Shipping",
# 		"route": "/cgm_shipping",
# 		"has_permission": "cgm_shipping.api.permission.has_app_permission"
# 	}
# ]

# Includes in <head>
# ------------------

# include js, css files in header of desk.html
app_include_css = [
	"/assets/cgm_shipping/css/project_tracking.css",
	"/assets/cgm_shipping/css/operational_updates.css",
	"/assets/cgm_shipping/css/opportunity_intake_wizard.css",
	"/assets/cgm_shipping/css/cgm_shipping_workspace.css",
	"/assets/cgm_shipping/css/desktop_tiles.css",
	"/assets/cgm_shipping/css/cgm_form_toolbar.css",
]
app_include_js = [
	# Must load before cgm_status_field.js - status grids call attach helpers from this file.
	"/assets/cgm_shipping/js/shipment_document_grid.js",
	"/assets/cgm_shipping/js/field_rules.js",
	"/assets/cgm_shipping/js/cgm_status_field.js",
	"/assets/cgm_shipping/js/cgm_container_tracking.js",
	"/assets/cgm_shipping/js/operational_updates_ui.js",
	"/assets/cgm_shipping/js/cgm_shipping_workspace.js",
	"/assets/cgm_shipping/js/desktop_icon_fallback.js",
	"/assets/cgm_shipping/js/supplier_link_filters.js",
	"/assets/cgm_shipping/js/item_link_display.js",
]

# include js, css files in header of web template
# Customer portal: shared design-system CSS + browser-side timezone
# localization for the /portal, /my-shipments, /shipment and /documents pages.
web_include_css = [
	"/assets/cgm_shipping/css/customer_portal.css",
	"/assets/cgm_shipping/css/operational_updates.css",
	"/assets/cgm_shipping/css/login.css",
]
web_include_js = [
	"/assets/cgm_shipping/js/portal_localize_time.js",
	"/assets/cgm_shipping/js/operational_updates_ui.js",
	"/assets/cgm_shipping/js/portal_conversation.js",
]

# include custom scss in every website theme (without file extension ".scss")
# website_theme_scss = "cgm_shipping/public/scss/website"

# include js, css files in header of web form
# webform_include_js = {"doctype": "public/js/doctype.js"}
# webform_include_css = {"doctype": "public/css/doctype.css"}

# include js in page
# page_js = {"page" : "public/js/file.js"}

# include js in doctype views
doctype_js = {
	"CGM Task Template": "public/js/cgm_task_template.js",
	"CGM Task Template Item": "public/js/cgm_task_template.js",
	"Task": [
		"public/js/cgm_status_field.js",
		"public/js/shipment_document_grid.js",
		"public/js/attachment_approval_workflow.js",
		"public/js/task.js",
	],
	"Purchase Invoice": "public/js/purchase_invoice.js",
	"Project": [
		"public/js/shipment_document_grid.js",
		"public/js/attachment_approval_workflow.js",
		"public/js/cgm_transport_reference.js",
		"public/js/cgm_bl_containers.js",
		"public/js/package_field_visibility.js",
		"public/js/project.js",
	],
	"Customer": "public/js/crm_customer.js",
	"Item": [
		"public/js/item_pricing_rule.js",
		"public/js/item_default_accounts.js",
	],
	"Opportunity": [
		"public/js/package_field_visibility.js",
		"public/js/opportunity_shipment.js",
		"public/js/cgm_transport_reference.js",
		"public/js/cgm_bl_containers.js",
		"public/js/shipment_document_grid.js",
		"public/js/crm_opportunity.js",
		"public/js/opportunity.js",
	],
	"Quotation": "public/js/quotation.js",
	"Sales Invoice": "public/js/sales_invoice.js",
	"Supplier": "public/js/supplier.js",
	"Leave Application": "public/js/leave_application.js",
	"Bill of Lading": "public/js/cgm_transport_reference.js",
	"Container Tracker": "public/js/portal_engagement.js",
	"Material Request": "public/js/material_request.js",
	"Item Group": "public/js/item_default_accounts.js",
	"Employee Advance": "public/js/employee_advance.js",
	"Expense Claim": "public/js/expense_claim.js",
	"Job Applicant": "public/js/job_applicant.js",
	"Salary Component": "public/js/salary_component.js",
}
# doctype_list_js = {"doctype" : "public/js/doctype_list.js"}
doctype_list_js = {
	"Task": "public/js/task_list.js",
	"Material Request": "public/js/material_request_list.js",
	# `status` is a Data field, so the list draws no indicator without this.
	"Container Tracker": "public/js/container_tracker_list.js",
}
# doctype_tree_js = {"doctype" : "public/js/doctype_tree.js"}
# doctype_calendar_js = {"doctype" : "public/js/doctype_calendar.js"}

# Svg Icons
# ------------------
# include app icons in desk
# app_include_icons = "cgm_shipping/public/icons.svg"

# Home Pages
# ----------

# application home page (will override Website Settings)
# home_page = "login"

# website user home page (by Role)
# Customers (Website Users) land on the branded shipment portal.
role_home_page = {
    "Customer": "portal",
    "Transporter": "transporter",
}

get_website_user_home_page = (
    "cgm_shipping.cgm_worldwide_shipping.customizations.website.get_cgm_website_user_home_page"
)

on_session_creation = [
    "cgm_shipping.cgm_worldwide_shipping.customizations.website.route_cgm_portal_after_login",
]

# Generators
# ----------

# automatically create page for each record of this doctype
# website_generators = ["Web Page"]

# automatically load and sync documents of this doctype from downstream apps
# importable_doctypes = [doctype_1]

# Jinja
# ----------

# add methods and filters to jinja environment
# `local_datetime_iso` powers the timezone-aware <time> macros used across
# the customer portal templates.
jinja = {
    "methods": [
        "cgm_shipping.cgm_worldwide_shipping.customizations.portal_localize.local_datetime_iso",
 	    "cgm_shipping.cgm_worldwide_shipping.customizations.doc_qr.get_doc_qr_code",
   ],
}

# Installation
# ------------

# before_install = "cgm_shipping.install.before_install"
after_install = "cgm_shipping.install.after_install"
before_migrate = ["cgm_shipping.install.before_migrate"]
after_migrate = ["cgm_shipping.install.after_migrate"]

# Desk boot: package-field visibility lists from CGM Shipping Settings.
extend_bootinfo = "cgm_shipping.boot.extend_bootinfo"

# Uninstallation
# ------------

# before_uninstall = "cgm_shipping.uninstall.before_uninstall"
# after_uninstall = "cgm_shipping.uninstall.after_uninstall"

# Integration Setup
# ------------------
# To set up dependencies/integrations with other apps
# Name of the app being installed is passed as an argument

# before_app_install = "cgm_shipping.utils.before_app_install"
# after_app_install = "cgm_shipping.utils.after_app_install"

# Integration Cleanup
# -------------------
# To clean up dependencies/integrations with other apps
# Name of the app being uninstalled is passed as an argument

# before_app_uninstall = "cgm_shipping.utils.before_app_uninstall"
# after_app_uninstall = "cgm_shipping.utils.after_app_uninstall"

# Desk Notifications
# ------------------
# See frappe.core.notifications.get_notification_config

# notification_config = "cgm_shipping.notifications.get_notification_config"

# Permissions
# -----------
# Permissions evaluated in scripted ways

permission_query_conditions = {
    "Task": ("cgm_shipping.cgm_worldwide_shipping.customizations.permissions"
            ".get_permission_query_conditions"),
    "Material Request": ("cgm_shipping.cgm_worldwide_shipping.customizations.request_visibility"
            ".material_request_query_conditions"),
    "Document Register": ("cgm_shipping.cgm_worldwide_shipping.doctype.document_register"
            ".document_register.get_permission_query_conditions"),
}

has_permission = {
    "Task":
    ("cgm_shipping.cgm_worldwide_shipping.customizations.permissions.has_permission"
    ),
    "Material Request":
    ("cgm_shipping.cgm_worldwide_shipping.customizations.request_visibility"
     ".material_request_has_permission"),
    "Document Register":
    ("cgm_shipping.cgm_worldwide_shipping.doctype.document_register"
     ".document_register.has_permission"),
}

# Document class overrides
# ------------------------

override_doctype_class = {
    "Task":
    ["cgm_shipping.cgm_worldwide_shipping.customizations.task.CGMTask"],
    "Quotation":
    "cgm_shipping.cgm_worldwide_shipping.customizations.quotation.CGMQuotation",
    "Salary Slip":
    "cgm_shipping.cgm_worldwide_shipping.overrides.salary_slip.CGMSalarySlip",
    "Notification":
    "cgm_shipping.cgm_worldwide_shipping.customizations.notification_routing.CGMNotification",
    "Leave Application":
    "cgm_shipping.cgm_worldwide_shipping.overrides.leave_application.CGMLeaveApplication",
}

# Document Events
# ---------------
# Hook on document methods and events

doc_events = {
	# Nothing the system sends reaches a login that has been disabled. Skipped for a
	# human-composed Communication, which must go where the sender addressed it.
	# Re-uploading the same document to a task replaces it, never stacks.
	"File": {
		"after_insert": [
			"cgm_shipping.cgm_worldwide_shipping.customizations.task_attachments.drop_superseded_task_attachment"
		],
	},
	"Email Queue": {
		"before_insert": [
			"cgm_shipping.cgm_worldwide_shipping.customizations.notification_recipients.drop_disabled_from_email_queue"
		],
	},
	"Salary Component": {
		"validate": [
			"cgm_shipping.cgm_worldwide_shipping.overrides.salary_component.validate_net_pay_only_component"
		],
		"on_update": [
			"cgm_shipping.cgm_worldwide_shipping.overrides.salary_component.clear_net_pay_only_cache"
		],
		"on_trash": [
			"cgm_shipping.cgm_worldwide_shipping.overrides.salary_component.clear_net_pay_only_cache"
		],
	},
	"Project": {
		"before_insert": "cgm_shipping.cgm_worldwide_shipping.customizations.project.assign_project_reference_on_insert",
		"after_insert": "cgm_shipping.cgm_worldwide_shipping.task_engine.on_project_after_insert",
		"onload": "cgm_shipping.cgm_worldwide_shipping.customizations.project.on_project_onload",
		"on_update": [
			"cgm_shipping.cgm_worldwide_shipping.task_engine.on_project_update",
			"cgm_shipping.cgm_worldwide_shipping.customizations.container_tracker.sync_project_dates_to_trackers",
			"cgm_shipping.cgm_worldwide_shipping.customizations.assignment_lifecycle.on_project_update",
			"cgm_shipping.cgm_worldwide_shipping.customizations.project_completion.set_completion_date_on_update",
		],
		"before_save": [
			"cgm_shipping.cgm_worldwide_shipping.customizations.air_field_visibility.clear_sea_only_fields_on_air",
			"cgm_shipping.cgm_worldwide_shipping.customizations.project.sync_consignee_from_customer",
			"cgm_shipping.cgm_worldwide_shipping.customizations.project.sync_project_reference_on_save",
			"cgm_shipping.cgm_worldwide_shipping.customizations.project.sync_project_ata_fields",
			"cgm_shipping.cgm_worldwide_shipping.customizations.project.apply_shipment_document_automation",
			"cgm_shipping.cgm_worldwide_shipping.customizations.shipment.sync_preshipment_containers_from_bl",
			"cgm_shipping.cgm_worldwide_shipping.customizations.project.protect_finance_cost_ledger_from_manual_edit",
		],
	},
	"Purchase Invoice": {
		"validate": [
			"cgm_shipping.cgm_worldwide_shipping.customizations.task.purchase_invoice_validate_from_task",
			"cgm_shipping.cgm_worldwide_shipping.customizations.transporter_invoice_share.validate_share_with_transporter",
		],
		"on_submit": "cgm_shipping.cgm_worldwide_shipping.customizations.task.purchase_invoice_on_submit",
	},
	"Payment Entry": {
		"validate": [
			"cgm_shipping.cgm_worldwide_shipping.overrides.payment_entry.validate_shipment_link",
		],
		"on_submit": "cgm_shipping.cgm_worldwide_shipping.customizations.funding.on_payment_entry_on_submit",
		"on_cancel": "cgm_shipping.cgm_worldwide_shipping.customizations.funding.on_payment_entry_on_cancel",
	},
	"Sales Invoice": {
		"before_insert": "cgm_shipping.cgm_worldwide_shipping.customizations.sales_invoice.before_insert_sales_invoice",
		"validate": "cgm_shipping.cgm_worldwide_shipping.customizations.sales_invoice.validate_sales_invoice",
		"after_insert": "cgm_shipping.cgm_worldwide_shipping.customizations.sales_invoice.after_insert_sales_invoice",
		"before_submit": "cgm_shipping.cgm_worldwide_shipping.customizations.sales_invoice.before_submit_sales_invoice",
		"on_cancel": "cgm_shipping.cgm_worldwide_shipping.customizations.sales_invoice.on_sales_invoice_cancel",
		"on_update": [
			"cgm_shipping.cgm_worldwide_shipping.customizations.sales_invoice.on_update_sales_invoice_workflow",
			"cgm_shipping.cgm_worldwide_shipping.customizations.sales_invoice.on_sales_invoice_update",
		],
	},
	"Journal Entry": {
		"after_delete": "cgm_shipping.cgm_worldwide_shipping.customizations.funding.on_journal_entry_after_delete",
		"after_insert": [
			"cgm_shipping.cgm_worldwide_shipping.customizations.finance_cost_ledger.sync_journal_entry_finance_cost",
			"cgm_shipping.cgm_worldwide_shipping.customizations.funding.on_journal_entry_after_insert",
		],
		"on_update": [
			"cgm_shipping.cgm_worldwide_shipping.customizations.finance_cost_ledger.sync_journal_entry_finance_cost"
		],
		"on_submit": [
			"cgm_shipping.cgm_worldwide_shipping.customizations.task.journal_entry_on_submit",
			"cgm_shipping.cgm_worldwide_shipping.customizations.finance_cost_ledger.sync_journal_entry_finance_cost",
			"cgm_shipping.cgm_worldwide_shipping.customizations.funding.on_journal_entry_on_submit",
			"cgm_shipping.cgm_worldwide_shipping.doctype.bill_of_lading.bill_of_lading.sync_deposit_status_from_journal_entry",
		],
		"on_cancel": [
			"cgm_shipping.cgm_worldwide_shipping.customizations.task.journal_entry_on_cancel",
			"cgm_shipping.cgm_worldwide_shipping.customizations.finance_cost_ledger.sync_journal_entry_finance_cost",
			"cgm_shipping.cgm_worldwide_shipping.customizations.funding.on_journal_entry_on_cancel",
			"cgm_shipping.cgm_worldwide_shipping.doctype.bill_of_lading.bill_of_lading.sync_deposit_status_from_journal_entry",
		],
		"on_update_after_submit": [
			"cgm_shipping.cgm_worldwide_shipping.customizations.finance_cost_ledger.sync_journal_entry_finance_cost",
			"cgm_shipping.cgm_worldwide_shipping.doctype.bill_of_lading.bill_of_lading.sync_deposit_status_from_journal_entry",
		],
	},
	"Customer": {
		"on_update": "cgm_shipping.cgm_worldwide_shipping.customizations.shipment.on_customer_update",
	},
	"Supplier": {
		"on_update": "cgm_shipping.cgm_worldwide_shipping.customizations.transporter_supplier.sync_transporter_supplier_portal_users",
	},
	"Item": {
		"validate": "cgm_shipping.cgm_worldwide_shipping.customizations.item_pricing.validate_item_pricing_rules",
	},
	"Leave Application": {
		"validate": [
			"cgm_shipping.cgm_worldwide_shipping.customizations.leave_application.validate_required_attachment",
			# Before any workflow action, so the routing condition reads a current flag.
			"cgm_shipping.cgm_worldwide_shipping.customizations.leave_hr_approval.set_applicant_is_hr",
			# Likewise: the watch notifications address the field this stamps.
			"cgm_shipping.cgm_worldwide_shipping.customizations.leave_watch_notification.set_leave_watcher_emails",
		],
		"on_change": "cgm_shipping.cgm_worldwide_shipping.customizations.workflow_sms.notify_leave_approved_sms",
	},
	"Employee Grade": {
		"validate": "cgm_shipping.cgm_worldwide_shipping.customizations.per_diem.validate_job_group_designations",
	},
	# before_validate, not validate: the amounts these derive have to be in place
	# before the HRMS controllers total the document.
	"Expense Claim": {
		"before_validate": "cgm_shipping.cgm_worldwide_shipping.customizations.per_diem.validate_expense_claim_per_diem",
	},
	"Employee Advance": {
		"before_validate": "cgm_shipping.cgm_worldwide_shipping.customizations.per_diem.validate_employee_advance_per_diem",
	},
	"Job Applicant": {
		"validate": [
			"cgm_shipping.cgm_worldwide_shipping.customizations.recruitment.validate_job_applicant_territory",
			"cgm_shipping.cgm_worldwide_shipping.customizations.recruitment.validate_job_applicant_opening",
		],
	},
	"Material Request": {
		"validate": "cgm_shipping.cgm_worldwide_shipping.customizations.funding.on_material_request_validate",
		"on_submit": "cgm_shipping.cgm_worldwide_shipping.customizations.funding.on_material_request_on_submit",
	},
	"Purchase Order": {
		"after_insert": [
			"cgm_shipping.cgm_worldwide_shipping.customizations.funding.on_purchase_order_after_insert"
		],
		"on_submit": "cgm_shipping.cgm_worldwide_shipping.customizations.funding.on_purchase_order_change",
		"on_cancel": "cgm_shipping.cgm_worldwide_shipping.customizations.funding.on_purchase_order_change",
		"after_delete": "cgm_shipping.cgm_worldwide_shipping.customizations.funding.on_purchase_order_change",
		"validate": "cgm_shipping.cgm_worldwide_shipping.customizations.funding.on_purchase_document_validate",
	},
	"Request for Quotation": {
		"validate": "cgm_shipping.cgm_worldwide_shipping.customizations.funding.on_purchase_document_validate",
	},
	"Supplier Quotation": {
		"validate": "cgm_shipping.cgm_worldwide_shipping.customizations.funding.on_purchase_document_validate",
	},
	"Stock Entry": {
		"validate": "cgm_shipping.cgm_worldwide_shipping.customizations.funding.copy_project_to_stock_entry",
	},
	"Opportunity": {
		"onload": "cgm_shipping.cgm_worldwide_shipping.customizations.documents.on_opportunity_onload",
		"before_insert": [
			"cgm_shipping.cgm_worldwide_shipping.customizations.opportunity_intake_wizard.prepare_opportunity_intake",
			"cgm_shipping.cgm_worldwide_shipping.customizations.opportunity_shipment.assign_opportunity_batch_on_insert",
		],
		"validate": [
			"cgm_shipping.cgm_worldwide_shipping.customizations.opportunity_intake_wizard.validate_opportunity_intake",
			# Runs after ERPNext's own validate, so it has the last word on the title.
			"cgm_shipping.cgm_worldwide_shipping.customizations.opportunity_shipment.keep_customer_in_opportunity_title",
		],
		"before_save": [
			"cgm_shipping.cgm_worldwide_shipping.customizations.opportunity_intake_wizard.sync_opportunity_intake_on_save",
			"cgm_shipping.cgm_worldwide_shipping.customizations.opportunity_shipment.sync_opportunity_batch_from_transport_doc",
			"cgm_shipping.cgm_worldwide_shipping.customizations.documents.normalize_opportunity_clients_documents",
			"cgm_shipping.cgm_worldwide_shipping.customizations.opportunity_shipment.seed_required_documents_on_opportunity",
			"cgm_shipping.cgm_worldwide_shipping.customizations.shipment.sync_opportunity_bl_from_clients_documents",
			"cgm_shipping.cgm_worldwide_shipping.customizations.shipment.sync_opportunity_from_linked_awb",
			"cgm_shipping.cgm_worldwide_shipping.customizations.shipment.sync_preshipment_containers_from_bl",
			"cgm_shipping.cgm_worldwide_shipping.customizations.shipment.stamp_verified_documents_on_approval",
			"cgm_shipping.cgm_worldwide_shipping.customizations.project.sync_linked_project_from_opportunity",
		],
		"before_submit": "cgm_shipping.cgm_worldwide_shipping.customizations.shipment.stamp_verified_documents_on_approval",
		"before_update_after_submit": "cgm_shipping.cgm_worldwide_shipping.customizations.shipment.stamp_verified_documents_on_approval",
		"on_update": "cgm_shipping.cgm_worldwide_shipping.customizations.workflow_sms.notify_opportunity_approval_sms",
		"on_trash": "cgm_shipping.cgm_worldwide_shipping.customizations.shipment.clear_back_links_on_trash",
	},
	"Task": {
		"onload": "cgm_shipping.cgm_worldwide_shipping.customizations.task.on_task_onload",
		"before_save": [
			"cgm_shipping.cgm_worldwide_shipping.customizations.task.before_task_save",
			"cgm_shipping.cgm_worldwide_shipping.customizations.task.validate_task_completion_requirements",
		],
		"on_update": [
			"cgm_shipping.cgm_worldwide_shipping.customizations.task.on_task_update",
			"cgm_shipping.cgm_worldwide_shipping.customizations.assignment_lifecycle.on_task_update",
		],
	},
	"CGM Task Template": {
		"on_update": "cgm_shipping.cgm_worldwide_shipping.doctype.cgm_task_template.cgm_task_template.sync_open_tasks_from_template",
	},
}

# Scheduled Tasks
# ---------------

scheduler_events = {
    "daily": [
        "cgm_shipping.cgm_worldwide_shipping.doctype.container_tracker.container_tracker.refresh_open_container_metrics",
        "cgm_shipping.cgm_worldwide_shipping.customizations.container_charges.post_all_container_charge_accruals",
        # Licence & permit expiry reminders. Periods and recipients live in License Settings.
        "cgm_shipping.cgm_worldwide_shipping.customizations.license_reminders.send_license_expiry_reminders",
    ],
    "hourly": [
        # Hourly only: the repeat interval can be in hours, and each BL is throttled by
        # deposit_refund_last_reminded_on. A daily entry as well ran it twice at midnight.
        "cgm_shipping.cgm_worldwide_shipping.doctype.bill_of_lading.bill_of_lading.send_deposit_refund_reminders",
    ],
}

# scheduler_events = {
# 	"all": [
# 		"cgm_shipping.tasks.all"
# 	],
# 	"daily": [
# 		"cgm_shipping.tasks.daily"
# 	],
# 	"hourly": [
# 		"cgm_shipping.tasks.hourly"
# 	],
# 	"weekly": [
# 		"cgm_shipping.tasks.weekly"
# 	],
# 	"monthly": [
# 		"cgm_shipping.tasks.monthly"
# 	],
# }

# Testing
# -------

# before_tests = "cgm_shipping.install.before_tests"

# Extend DocType Class
# ------------------------------
#
# Specify custom mixins to extend the standard doctype controller.
# extend_doctype_class = {
# 	"Task": "cgm_shipping.custom.task.CustomTaskMixin"
# }

# Overriding Methods
# ------------------------------
#
override_whitelisted_methods = {
    "erpnext.selling.doctype.quotation.quotation.make_sales_invoice":
    ("cgm_shipping.cgm_worldwide_shipping.customizations.quotation.make_sales_invoice"
     ),
    "erpnext.stock.doctype.material_request.material_request.make_purchase_order":
    "cgm_shipping.cgm_worldwide_shipping.customizations.funding.make_purchase_order",
    "erpnext.stock.doctype.material_request.material_request.make_request_for_quotation":
    "cgm_shipping.cgm_worldwide_shipping.customizations.funding.make_request_for_quotation",
    "erpnext.stock.doctype.material_request.material_request.make_supplier_quotation":
    "cgm_shipping.cgm_worldwide_shipping.customizations.funding.make_supplier_quotation",
    "erpnext.stock.doctype.material_request.material_request.make_purchase_order_based_on_supplier":
    "cgm_shipping.cgm_worldwide_shipping.customizations.funding.make_purchase_order_based_on_supplier",
    "erpnext.projects.doctype.project.project.set_project_status":
    "cgm_shipping.cgm_worldwide_shipping.customizations.project.set_project_status",
}
#
# each overriding function accepts a `data` argument;
# generated from the base implementation of the doctype dashboard,
# along with any modifications made in other Frappe apps
# override_doctype_dashboards = {
# 	"Task": "cgm_shipping.task.get_dashboard_data"
# }
override_doctype_dashboards = {
    "Opportunity":
    "cgm_shipping.cgm_worldwide_shipping.customizations.shipment.get_dashboard_data",
    "Project":
    "cgm_shipping.cgm_worldwide_shipping.customizations.funding.get_project_dashboard_data",
    "Material Request":
    "cgm_shipping.cgm_worldwide_shipping.customizations.funding.get_material_request_dashboard_data",
}

# exempt linked doctypes from being automatically cancelled
#
# auto_cancel_exempted_doctypes = ["Auto Repeat"]

# Ignore links to specified DocTypes when deleting documents
# -----------------------------------------------------------

# ignore_links_on_delete = ["Communication", "ToDo"]

# Request Events
# ----------------
# before_request = ["cgm_shipping.utils.before_request"]
before_request = [
	"cgm_shipping.cgm_worldwide_shipping.customizations.website.redirect_transporter_portal_users_from_desk",
	"cgm_shipping.cgm_worldwide_shipping.customizations.login_code_sms.ensure_login_code_sms",
	# Frappe 16.60 link search crashes for select-only users. Remove once fixed upstream.
	"cgm_shipping.cgm_worldwide_shipping.customizations.link_search_images.ensure_link_search_images_guard",
]
# after_request = ["cgm_shipping.utils.after_request"]
after_request = [
	"cgm_shipping.cgm_worldwide_shipping.customizations.wiki_docs.add_table_style_to_wiki_app",
]

# Job Events
# ----------
# before_job = ["cgm_shipping.utils.before_job"]
# after_job = ["cgm_shipping.utils.after_job"]

# User Data Protection
# --------------------

# user_data_fields = [
# 	{
# 		"doctype": "{doctype_1}",
# 		"filter_by": "{filter_by}",
# 		"redact_fields": ["{field_1}", "{field_2}"],
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_2}",
# 		"filter_by": "{filter_by}",
# 		"partial": 1,
# 	},
# 	{
# 		"doctype": "{doctype_3}",
# 		"strict": False,
# 	},
# 	{
# 		"doctype": "{doctype_4}"
# 	}
# ]

# Authentication and authorization
# --------------------------------

# auth_hooks = [
# 	"cgm_shipping.auth.validate"
# ]

# Automatically update python controller files with type annotations for this app.
# export_python_type_annotations = True

# default_log_clearing_doctypes = {
# 	"Logging DocType Name": 30  # days to retain logs
# }

# Fixtures loaded on migrate.
# CGM Task Template is intentionally NOT listed: company admins edit templates in
# the browser; seeding only creates missing defaults (see task_template_seed_data).
# Deliberately empty, and `cgm_shipping/fixtures/` is deliberately absent.
#
# Two things to know before adding either back. A fixture is re-imported and
# **overwritten** on every migrate, so whatever production has done to those
# records is silently reverted. And `sync_fixtures` walks the *directory*, not
# this list - emptying the list alone changes nothing, the file has to go.
#
# Container Tracker Mode lived here and was rewritten on every deploy. It is now
# seeded create-if-missing from `customizations/container_tracker_modes.py`.
fixtures = []

# Translation
# ------------
# List of apps whose translatable strings should be excluded from this app's translations.
# ignore_translatable_strings_from = []
