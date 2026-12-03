"""Offline regression checks: Save is always rendered, disabled without changes."""
from __future__ import annotations

import unittest
from unittest.mock import patch

from _goodwill_test_helpers import FakeStreamlit
from goodwill.ui import users_page
from goodwill.ui import guideline_page
from goodwill.ui import configuration_page


ADMIN = {'user_id': 1, 'user_type': 'Administrator', 'can_manage_users_config': True}
ACCOUNT = {
    'User_Id': 10, 'User_First_Name': 'Alex', 'User_Last_Name': 'Brown',
    'User_Username': 'alex', 'User_Email': 'alex@example.org',
    'User_Type': 'Store Staff', 'User_Is_Active': 1,
    'Branch_Id': 3, 'Branch_Name': 'Mount Pleasant',
    'Can_Manage_Users_Config': 0,
}


class SaveChangeStateTests(unittest.TestCase):
    def _user_status(self, *, pending=None):
        ui = FakeStreamlit()
        ui.grid_rows = [0]
        if pending:
            ui.selects['gw_users_status_10_1'] = pending
        directory = {'users': [dict(ACCOUNT)], 'branches': [], 'can_grant_access': True}
        with patch.object(users_page, 'st', ui), \
             patch.object(users_page, '_edit_profile_panel'), \
             patch.object(users_page, 'set_account_active') as write:
            users_page._directory(ADMIN, directory)
        write.assert_not_called()
        actions = [kw for label, kw in ui.button_calls if label == 'Save status']
        self.assertEqual(len(actions), 1)
        return actions[0]

    def test_status_without_changes_is_visible_and_disabled(self):
        self.assertTrue(self._user_status()['disabled'])

    def test_status_change_enables_save_without_auto_write(self):
        self.assertFalse(self._user_status(pending='Inactive')['disabled'])

    def test_profile_save_disabled_until_field_changes(self):
        account = dict(ACCOUNT)
        for changed in (False, True):
            ui = FakeStreamlit(session={
                'gw_users_edit_profile_id': 10,
                'gw_users_edit_profile_original': users_page._profile_snapshot(account),
                'gw_users_edit_profile_nonce': 1,
            })
            if changed:
                ui.inputs['gw_users_edit_first_10_1'] = 'Alexa'
            with patch.object(users_page, 'st', ui), \
                 patch.object(users_page, '_show_duplicate_status', return_value=True), \
                 patch.object(users_page, 'update_user_profile') as write:
                users_page._edit_profile_panel(ADMIN, account,
                    [{'Branch_Id': 3, 'Branch_Name': 'Mount Pleasant'}], [account])
            write.assert_not_called()
            actions = [kw for label, kw in ui.button_calls if label == 'Save Profile Changes']
            self.assertEqual(len(actions), 1)
            self.assertEqual(actions[0]['disabled'], not changed)

    def test_configuration_save_changes_disabled_until_modified(self):
        row = {
            'Item_Type_Id': 12, 'Item_Type_Name': 'Shoes',
            'Item_Type_Description': '', 'Item_Type_Is_Active': 1,
            'category_count': 0, 'guideline_count': 0, 'item_count': 0,
        }
        for changed in (False, True):
            ui = FakeStreamlit()
            ui.grid_rows = [0]
            fields = {'Item_Type_Name': 'Boots' if changed else 'Shoes',
                      'Item_Type_Description': ''}
            with patch.object(configuration_page, 'st', ui), \
                 patch.object(configuration_page, 'load_master_data', return_value=[row]), \
                 patch.object(configuration_page, '_editing_fields', return_value=fields), \
                 patch.object(configuration_page, 'update_master_data') as write:
                configuration_page._show_section(ADMIN, 'item_types')
            write.assert_not_called()
            actions = [kw for label, kw in ui.button_calls if label == 'Save Changes']
            self.assertEqual(len(actions), 1)
            self.assertEqual(actions[0]['disabled'], not changed)

    def test_guideline_existing_save_disabled_until_price_changed(self):
        row = {
            'Guideline_Id': 8, 'Item_Type_Id': 4, 'Category_Id': 1,
            'Brand_Id': 2, 'Condition_Id': 3,
            'Guideline_Is_Active': 1, 'Guideline_Suggested_Price': '12.99',
            'Guideline_Last_Updated': '2026-11-01T10:00:00', 'Admin_Id': 1,
        }
        lookups = {
            'Item_Type_Id': {4: 'Clothing'},
            'Category_Id': {1: 'Tops'}, 'Category_Item_Type': {1: 4},
            'Brand_Id': {2: 'Designer'}, 'Brand_Item_Type': {2: 4},
            'Condition_Id': {3: 'Good'},
        }
        for price_text, should_disable in [('12.990', True), ('14.50', False)]:
            ui = FakeStreamlit(session={
                'gw_guideline_editor': 8, 'gw_guideline_snapshot': dict(row),
            })
            ui.inputs['gw_form_8_0_price'] = price_text
            with patch.object(guideline_page, 'st', ui), \
                 patch.object(guideline_page, 'save_guideline') as write:
                guideline_page._editor(ADMIN, lookups, [row])
            write.assert_not_called()
            actions = [kw for label, kw in ui.button_calls if label == 'Save Guideline']
            self.assertEqual(len(actions), 1)
            self.assertEqual(actions[0]['disabled'], should_disable)

    def test_common_disabled_color_is_present(self):
        from pathlib import Path
        css = (Path(__file__).resolve().parents[1] / 'styles/global.css').read_text()
        self.assertIn('GW_SAVE_RULES_20261130', css)
        self.assertIn('button[kind="primary"]:disabled', css)
        self.assertIn('#94A3B8', css)


if __name__ == '__main__':
    unittest.main()
