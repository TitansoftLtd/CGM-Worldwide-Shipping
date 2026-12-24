"""Air Import and Air Export lose the steps the client does outside the system.

Air Import: Release and entry settlement. Air Export: Generate airwaybill number,
Weigh package and confirm actual weight, Upload final airwaybill, Upload delivery note.

Rewrites both templates from the seed and brings live shipments along through the
helpers of rebuild_air_plans_from_client_notes: an open step the plan no longer has is
deleted, a Completed one stays as history, and the steps that remain are renumbered.
Idempotent.
"""

from cgm_shipping.patches import rebuild_air_plans_from_client_notes


def execute():
	rebuild_air_plans_from_client_notes.execute()
