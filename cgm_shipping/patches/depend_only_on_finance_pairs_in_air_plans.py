"""Air plans: only a Finance step waits for the step it pays for.

Every other step can be worked in any order. Rewrites the two air templates from the
seed and carries live shipments along, as rebuild_air_plans_from_client_notes does, so
that patch's helpers do the work. Idempotent.
"""

from cgm_shipping.patches import rebuild_air_plans_from_client_notes


def execute():
	rebuild_air_plans_from_client_notes.execute()
