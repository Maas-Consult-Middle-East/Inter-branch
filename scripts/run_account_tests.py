"""Run isolated accounting tests without database writes or a live Redis server.

From the bench root: env/bin/python apps/inter_branch/scripts/run_account_tests.py
"""
import unittest
from unittest.mock import patch

import frappe

frappe.local.lang = "en"
frappe.local.flags = frappe._dict(mute_messages=True)
frappe.local.message_log = []
with patch("frappe.get_system_settings", return_value="Banker's Rounding (legacy)"), \
	patch("frappe.translate.get_all_translations", return_value={}):
	suite = unittest.defaultTestLoader.loadTestsFromNames([
		"inter_branch.tests.test_company_accounts",
		"inter_branch.tests.test_inter_company",
		"inter_branch.tests.test_dimension",
		"inter_branch.tests.test_posting_logic",
	])
	result = unittest.TextTestRunner(verbosity=2).run(suite)
raise SystemExit(not result.wasSuccessful())
