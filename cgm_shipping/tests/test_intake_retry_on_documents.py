"""The intake steps close themselves when the client documents arrive late.

Steps 1 and 2 of the sea templates complete as the task plan is built, and only when a
client document is attached by then. Open a shipment before the paperwork and both stay
Open for good: the check ran once and nothing looked again. PROJ-0034 was created on
5 August, its documents were uploaded on 5 and 23 November, and the two steps were still
Open in December with no button to close them.

check_auto_completable_tasks already runs on every Project save but skips these, because
it only acts on rows carrying a completion_condition and the intake rows use
completes_on_intake instead. So the retry is its own step.
"""

import unittest
from unittest.mock import patch

import frappe

from cgm_shipping.cgm_worldwide_shipping import task_engine


class _Project:
	def __init__(self, name="PROJ-TEST"):
		self.name = name


def _run(open_tasks, intake_seqs, ready, template="Sea Import Workflow"):
	"""Returns (result, completed_for) where completed_for is the project handed to the
	real completer, or None when it was never reached."""
	called = {}

	def auto_complete(project):
		called["project"] = project
		return ["TASK-1", "TASK-2"]

	project = _Project()
	with (
		patch.object(frappe, "get_all", return_value=list(open_tasks)),
		patch.object(task_engine, "intake_sequences", return_value=list(intake_seqs)),
		patch(
			"cgm_shipping.cgm_worldwide_shipping.customizations.workflow_tasks"
			".get_workflow_template_name",
			return_value=template,
		),
		patch(
			"cgm_shipping.cgm_worldwide_shipping.customizations.project"
			".project_ready_for_documents_received",
			return_value=ready,
		),
		patch(
			"cgm_shipping.cgm_worldwide_shipping.customizations.sea_clearance"
			".auto_complete_initial_sea_tasks",
			side_effect=auto_complete,
		),
	):
		result = task_engine.retry_intake_auto_complete(project)
	return result, called.get("project")


class TestRetryIntakeAutoComplete(unittest.TestCase):
	def test_a_late_upload_closes_the_intake_steps(self):
		"""The reported case: documents arrive months after the shipment was opened."""
		result, completed_for = _run(open_tasks=[1, 2], intake_seqs=[1, 2], ready=True)
		self.assertEqual(result, ["TASK-1", "TASK-2"])
		self.assertEqual(completed_for, "PROJ-TEST")

	def test_nothing_happens_while_the_documents_are_still_missing(self):
		"""Completing these would claim documents were received when none exist."""
		result, completed_for = _run(open_tasks=[1, 2], intake_seqs=[1, 2], ready=False)
		self.assertEqual(result, [])
		self.assertIsNone(completed_for)

	def test_a_shipment_with_nothing_open_is_left_alone(self):
		result, completed_for = _run(open_tasks=[], intake_seqs=[1, 2], ready=True)
		self.assertEqual(result, [])
		self.assertIsNone(completed_for)

	def test_open_steps_that_are_not_intake_steps_are_left_alone(self):
		"""Air Import's auto steps sit at 6 and 9 and fire on their own events."""
		result, completed_for = _run(open_tasks=[6, 9], intake_seqs=[1, 2], ready=True)
		self.assertEqual(result, [])
		self.assertIsNone(completed_for)

	def test_a_template_without_intake_rows_is_left_alone(self):
		result, completed_for = _run(open_tasks=[1, 2], intake_seqs=[], ready=True)
		self.assertEqual(result, [])
		self.assertIsNone(completed_for)

	def test_only_one_of_the_intake_steps_still_open_is_enough(self):
		"""Step 1 completed by hand, step 2 still Open: the retry must still run."""
		result, completed_for = _run(open_tasks=[2], intake_seqs=[1, 2], ready=True)
		self.assertEqual(result, ["TASK-1", "TASK-2"])
		self.assertEqual(completed_for, "PROJ-TEST")
