"""A task that should have auto-completed must still be closable by hand.

The sea templates' first two steps complete themselves when the task plan is built,
but only when client documents are already attached at that moment. A shipment opened
before its paperwork arrives leaves both Open, and nothing re-checks afterwards. The
form then hid "Mark Completed" for every Auto Complete task whatever its status, so
there was no action left but "View". PROJ-0034 sat that way from August to December.

The button already refuses to draw on a Completed task, so the role never needed to be
in the hide rule at all. Only running the script shows which roles still hide it, which
is the part that mattered: the application and finance steps close through their own
flows and must keep hiding it.
"""

import shutil
import subprocess
import unittest
from pathlib import Path

import frappe


class TestMarkCompleteButton(unittest.TestCase):
	def test_the_javascript_behaves(self):
		node = shutil.which("node")
		if not node:
			self.skipTest("node is not available")
		script = (
			Path(frappe.get_app_path("cgm_shipping"))
			/ "tests"
			/ "js"
			/ "task_mark_complete_button.test.js"
		)
		result = subprocess.run([node, str(script)], capture_output=True, text=True, timeout=120)
		self.assertEqual(
			result.returncode,
			0,
			f"mark complete button test failed:\n{result.stdout}\n{result.stderr}",
		)
		self.assertIn("PASS", result.stdout)
		self.assertNotIn("FAIL", result.stdout)
