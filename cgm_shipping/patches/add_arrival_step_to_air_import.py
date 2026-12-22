"""Air Import also has Confirm shipment arrival, confirmed from the shipment's Actions menu.

Rewrites the air templates from the seed and carries live shipments along (renumbering
what follows, adding the new step), through the helpers of
rebuild_air_plans_from_client_notes. Idempotent.
"""

from cgm_shipping.patches import rebuild_air_plans_from_client_notes


def execute():
	rebuild_air_plans_from_client_notes.execute()
