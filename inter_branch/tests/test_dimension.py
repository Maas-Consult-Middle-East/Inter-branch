"""Per-company Branch requirements can be enabled and cleared without a site."""
import unittest
from unittest.mock import MagicMock, patch

import frappe

from inter_branch.setup.dimension import ensure_branch_dimension


class TestBranchDimension(unittest.TestCase):
	def test_optional_clears_existing_requirements_and_opt_in_preserves_them(self):
		for mandatory in (0, 1):
			with self.subTest(mandatory=mandatory):
				row = frappe._dict(company="Acme", mandatory_for_bs=1, mandatory_for_pl=1)
				dimension = MagicMock(disabled=0, dimension_defaults=[row])
				settings = frappe._dict(enabled=1, companies=[frappe._dict(
					company="Acme", enabled=1, enforce_branch_dimension=mandatory)])
				with patch("inter_branch.setup.dimension.ib_config.get_settings", return_value=settings), \
					patch("inter_branch.setup.dimension.frappe.db", new=MagicMock()) as db, \
					patch("inter_branch.setup.dimension.frappe.get_doc", return_value=dimension), \
					patch("inter_branch.setup.dimension._ensure_dimension_fields"):
					db.get_value.return_value = "Branch"
					ensure_branch_dimension()
				self.assertEqual(row.mandatory_for_bs, mandatory)
				self.assertEqual(row.mandatory_for_pl, mandatory)
				dimension.save.assert_called_once_with(ignore_permissions=True)
