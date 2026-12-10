"""Saving an Opportunity wiped the Client Reference No that had just been typed.

The refresh Frappe runs after every save called sync_bl_from_clients_documents,
which found no Bill of Lading and cleared everything it treated as BL-derived.
Before the first save frm.is_new() held that branch back, so it only bit the
moment Save was pressed. The reference is mandatory, so the form blanked it and
then demanded it again, which is what staff reported as the field repeating.

The behaviour lives in the browser: the record saved correctly every time, so
only running the script shows it. cgm_shipping/tests/js/opportunity_bl_clear.test.js
drives the real source against a form stub.
"""

import shutil
import subprocess
import unittest
from pathlib import Path

import frappe


class TestTheClientReferenceSurvivesASave(unittest.TestCase):
	def test_the_javascript_behaves(self):
		node = shutil.which("node")
		if not node:
			self.skipTest("node is not available")
		script = Path(frappe.get_app_path("cgm_shipping")) / "tests" / "js" / "opportunity_bl_clear.test.js"
		result = subprocess.run([node, str(script)], capture_output=True, text=True, timeout=120)
		self.assertEqual(
			result.returncode,
			0,
			f"opportunity BL clearing test failed:\n{result.stdout}\n{result.stderr}",
		)
		self.assertIn("PASS", result.stdout)
		self.assertNotIn("FAIL", result.stdout)
