"""No-database layout and status-save behavior checks for matching admin editors."""
import unittest
from pathlib import Path
from unittest.mock import patch

from _goodwill_test_helpers import FakeStreamlit
from goodwill.ui import guideline_page
from goodwill.ui import users_page


class StatusSaveRowTests(unittest.TestCase):
    def test_guidelines_status_selection_is_separate_from_bottom_actions(self):
        ui = FakeStreamlit()
        lookups = {
            'Item_Type_Id': {4: 'Clothing'},
            'Category_Id': {1: 'Tops'}, 'Category_Item_Type': {1: 4},
            'Brand_Id': {2: 'Designer'}, 'Brand_Item_Type': {2: 4},
            'Condition_Id': {3: 'Good'},
        }
        row = {'Item_Type_Id': 4, 'Category_Id': 1, 'Brand_Id': 2,
               'Condition_Id': 3, 'Guideline_Is_Active': True,
               'Guideline_Suggested_Price': '12.99'}
        with patch.object(guideline_page, 'st', ui):
            attributes, price, active = guideline_page._fields(
                lookups, 'test_status', row, compact=True)
        self.assertEqual(attributes['Item_Type_Id'], 4)
        self.assertEqual(price, '12.99')
        self.assertTrue(active)
        self.assertIn('gw_guideline_status_actions', ui.containers)
        self.assertFalse(any(label == 'Save Guideline' for label, _ in ui.button_calls))

    def test_guidelines_bottom_save_cancel_row_and_equal_height(self):
        from _goodwill_test_helpers import FakeStreamlit
        ui = FakeStreamlit()
        lookups = {
            'Item_Type_Id': {4: 'Clothing'},
            'Category_Id': {1: 'Tops'}, 'Category_Item_Type': {1: 4},
            'Brand_Id': {2: 'Designer'}, 'Brand_Item_Type': {2: 4},
            'Condition_Id': {3: 'Good'},
        }
        row = {'Item_Type_Id': 4, 'Category_Id': 1, 'Brand_Id': 2,
               'Condition_Id': 3, 'Guideline_Is_Active': True,
               'Guideline_Suggested_Price': '12.99', 'Guideline_Id': 8}
        ui.session_state['gw_guideline_editor'] = 'new'
        ui.selects.update({
            'gw_form_new_0_Item_Type_Id': 4,
            'gw_form_new_0_Category_Id_4': 1,
            'gw_form_new_0_Brand_Id_4': 2,
            'gw_form_new_0_Condition_Id': 3,
        })
        with patch.object(guideline_page, 'st', ui):
            guideline_page._editor({'user_type':'Administrator'}, lookups, [row])
        self.assertIn('gw_guideline_editor_actions', ui.containers)
        self.assertIn(([1.45, 1.0, 1.1], {'gap':'small', 'vertical_alignment':'center'}), ui.column_specs)
        actions = [(label, kwargs) for label, kwargs in ui.button_calls
                   if label in ('Save Guideline', 'Cancel')]
        self.assertEqual([label for label, _ in actions], ['Save Guideline', 'Cancel'])
        self.assertEqual(actions[0][1]['type'], 'primary')
        self.assertEqual(actions[1][1]['type'], 'secondary')
        self.assertEqual(actions[0][1]['width'], 'stretch')
        self.assertEqual(actions[1][1]['width'], 'stretch')
        css = (Path(__file__).resolve().parents[1] / 'styles/guidelines.css').read_text()
        self.assertIn('.st-key-gw_guideline_editor_actions button', css)
        self.assertIn('height: 44px !important', css)

    def test_user_status_save_shares_row_and_requires_change(self):
        ui = FakeStreamlit()
        account = {
            'User_Id': 10, 'User_First_Name': 'Alex', 'User_Last_Name': 'Brown',
            'User_Username': 'alex', 'User_Email': 'alex@example.org',
            'User_Type': 'Store Staff', 'User_Is_Active': 1,
            'Branch_Name': 'Mount Pleasant', 'Can_Manage_Users_Config': 0,
        }
        admin = {'user_id': 1, 'user_type': 'Administrator',
                 'can_manage_users_config': True}
        directory = {'users': [account], 'branches': [], 'can_grant_access': True}
        ui.grid_rows = [0]
        ui.selects['gw_users_status_10_1'] = 'Inactive'
        with patch.object(users_page, 'st', ui), \
             patch.object(users_page, '_edit_profile_panel'), \
             patch.object(users_page, 'set_account_active') as write:
            users_page._directory(admin, directory)
        write.assert_not_called()
        self.assertIn('gw_users_status_actions', ui.containers)
        self.assertIn(([1.65, 1.15], {'gap':'medium', 'vertical_alignment':'bottom'}), ui.column_specs)
        actions = [kwargs for label, kwargs in ui.button_calls if label == 'Save status']
        self.assertEqual(len(actions), 1)
        self.assertEqual(actions[0]['type'], 'primary')
        self.assertEqual(actions[0]['width'], 'content')
        self.assertFalse(actions[0]['disabled'])

    def test_save_hidden_when_status_unchanged(self):
        ui = FakeStreamlit()
        account = {
            'User_Id': 10, 'User_First_Name': 'Alex', 'User_Last_Name': 'Brown',
            'User_Username': 'alex', 'User_Email': 'alex@example.org',
            'User_Type': 'Store Staff', 'User_Is_Active': 1,
            'Branch_Name': 'Mount Pleasant', 'Can_Manage_Users_Config': 0,
        }
        admin = {'user_id': 1, 'user_type': 'Administrator',
                 'can_manage_users_config': True}
        directory = {'users': [account], 'branches': [], 'can_grant_access': True}
        ui.grid_rows = [0]
        with patch.object(users_page, 'st', ui), \
             patch.object(users_page, '_edit_profile_panel'), \
             patch.object(users_page, 'set_account_active') as write:
            users_page._directory(admin, directory)
        write.assert_not_called()
        self.assertTrue(any(label == 'Save status' and kw.get('disabled') for label, kw in ui.button_calls))
        self.assertNotIn('Saved status:', ''.join(ui.markdowns))

    def test_status_change_is_saved_only_after_click(self):
        ui = FakeStreamlit()
        account = {
            'User_Id': 10, 'User_First_Name': 'Alex', 'User_Last_Name': 'Brown',
            'User_Username': 'alex', 'User_Email': 'alex@example.org',
            'User_Type': 'Store Staff', 'User_Is_Active': 1,
            'Branch_Name': 'Mount Pleasant', 'Can_Manage_Users_Config': 0,
        }
        admin = {'user_id': 1, 'user_type': 'Administrator',
                 'can_manage_users_config': True}
        directory = {'users': [account], 'branches': [], 'can_grant_access': True}
        ui.grid_rows = [0]
        ui.selects['gw_users_status_10_1'] = 'Inactive'
        ui.buttons['gw_users_save_status_10'] = True
        with patch.object(users_page, 'st', ui), \
             patch.object(users_page, '_edit_profile_panel'), \
             patch.object(users_page, 'set_account_active') as write:
            users_page._directory(admin, directory)
        write.assert_called_once_with(admin, 10, False)
        self.assertEqual(ui.reruns, 1)

    def test_both_pages_use_same_primary_button_size(self):
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        users_css = (root/'styles/users.css').read_text()
        self.assertIn('min-height: 36px !important', users_css)
        self.assertIn('font-size: 13px !important', users_css)
        self.assertIn('border-radius: 8px !important', users_css)
        guideline_css = (root/'styles/guidelines.css').read_text()
        self.assertIn('min-height: 44px !important', guideline_css)
        self.assertIn('font-size: 14px !important', guideline_css)
