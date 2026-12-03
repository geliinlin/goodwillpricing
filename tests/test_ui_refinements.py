"""No-database regression checks for six November 2026 UI refinements.

These source-structure checks are supplemental to the live browser/E2E suite.
They deliberately don't use real credentials or access MySQL.
"""
from pathlib import Path
import ast
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


def source(name):
    return (ROOT / name).read_text(encoding='utf-8')


class UIRefinementTests(unittest.TestCase):
    def test_configuration_add_resets_selection_and_existing_row_wins(self):
        s = source('goodwill/ui/configuration_page.py')
        self.assertIn("st.session_state[f'gw_config_grid_epoch_{kind}']", s)
        self.assertIn('grid_epoch = st.session_state.get(', s)
        self.assertIn('if selected_id is not None:', s)
        self.assertIn("st.session_state[f'gw_config_add_mode_{kind}'] = False", s)
        self.assertLess(s.index('if selected_id is not None:'),
                        s.index("add_mode = bool(st.session_state.get(f'gw_config_add_mode_{kind}', False))"))
        self.assertIn('st.rerun()', s)

    def test_clear_all_icons_are_hidden_only_within_filtered_pages(self):
        for name in ['styles/guidelines.css', 'styles/configuration.css']:
            s = source(name)
            self.assertIn('stMultiSelectClearIcon', s)
            self.assertIn('display: none !important', s)
            self.assertNotIn('div[data-baseweb="tag"]', s)  # keep removing individual chips

    def test_compact_pricing_steps_and_all_staff_cards_same_base(self):
        s = source('styles/dashboard.css')
        # Verify the current reference layout, independently of CSS whitespace.
        steps = re.findall(r'^\s*\.gw-step-dot\s*\{([^{}]*)\}', s, re.MULTILINE)
        self.assertEqual(len(steps), 2)  # desktop and responsive override
        desktop, responsive = steps
        for rule, size, font in ((desktop, 40, 18), (responsive, 34, 15)):
            self.assertRegex(rule, rf'\bwidth:\s*{size}px\s*;')
            self.assertRegex(rule, rf'\bheight:\s*{size}px\s*;')
            self.assertRegex(rule, rf'\bfont-size:\s*{font}px\s*;')
        self.assertRegex(desktop, r'border-radius:\s*50%\s*;')
        self.assertRegex(s, r'\.gw-step::before\s*\{\s*display:\s*none\s*;')
        cta = re.search(r'\.st-key-gw_staff_start button\s*\{([^{}]*)\}', s)
        self.assertIsNotNone(cta)
        self.assertRegex(cta.group(1), r'font-size:\s*17px\s*!important')
        keys = ['staff_guidelines', 'staff_history', 'staff_reprint']
        shared = r':is\(\s*' + r',\s*'.join(
            r'\.st-key-gw_action_' + key for key in keys) + r'\s*\)'
        cards = re.search(shared + r'\s*\{([^{}]*)\}', s)
        self.assertIsNotNone(cards)
        self.assertRegex(cards.group(1), r'background:\s*var\(--gw-surface\)')
        self.assertRegex(cards.group(1), r'min-height:\s*190px\s*;')
        buttons = re.search(shared + r'\s*\[data-testid="stButton"\]\s*\{([^{}]*)\}', s)
        self.assertIsNotNone(buttons)
        self.assertRegex(buttons.group(1), r'margin-top:\s*auto\s*;')

    def test_status_review_warns_before_saving_and_preserves_db_ownership(self):
        s = source('goodwill/ui/users_page.py')
        self.assertIn('original_active = bool(selected[\'User_Is_Active\'])', s)
        self.assertIn('status_changed = valid_status and active != original_active', s)
        self.assertIn('disabled=not status_changed', s)
        self.assertIn("type='primary', width='content'", s)
        self.assertNotIn('No pending changes', s)
        self.assertIn('set_account_active(user, int(selected[\'User_Id\']), active)', s)
        css = source('styles/users.css')
        self.assertNotIn('gw-users-status-note', css)
        self.assertIn('min-height: 36px !important', css)

    def test_guideline_native_sort_disabled_and_custom_priority_preserved(self):
        s = source('goodwill/ui/guideline_page.py')
        self.assertIn("selection_mode='single-row'", s)
        css = source('styles/guidelines.css')
        self.assertIn('[data-testid="stDataFrame"]::after', css)
        self.assertIn('pointer-events: auto', css)
        self.assertIn('sort_rows(filter_rows(rows, selected, status=status_filter), sorts)', s)
        self.assertIn('next_sort(sorts, key)', s)
        self.assertIn('selection = event.selection.rows', s)

    def test_all_changed_python_sources_parse(self):
        for name in ('goodwill/ui/configuration_page.py', 'goodwill/ui/users_page.py', 'goodwill/ui/guideline_page.py'):
            with self.subTest(name=name):
                ast.parse(source(name), filename=name)


if __name__ == '__main__':
    unittest.main()


class UIInteractionRegressionTests(unittest.TestCase):
    """Exercise the new state transitions through FakeStreamlit with no DB calls."""

    def test_configuration_add_then_click_existing_row_opens_edit(self):
        from unittest.mock import patch
        from _goodwill_test_helpers import FakeStreamlit
        from goodwill.ui import configuration_page as page

        admin = {'user_id': 7, 'user_type': 'Administrator', 'can_manage_users_config': True}
        row = {'Item_Type_Id': 12, 'Item_Type_Name': 'Shoes',
               'Item_Type_Description': '', 'Item_Type_Is_Active': 1,
               'category_count': 0, 'guideline_count': 0, 'item_count': 0}
        ui = FakeStreamlit()
        ui.buttons['gw_config_add_item_types'] = True
        class Rerun(Exception):
            pass
        def halt_on_rerun():
            ui.reruns += 1
            raise Rerun
        with patch.object(page, 'st', ui), \
             patch.object(page, 'load_master_data', return_value=[row]), \
             patch.object(page, '_editing_fields', return_value={'Item_Type_Name': 'Shoes'}), \
             patch.object(page, 'create_master_data') as create, \
             patch.object(page, 'update_master_data') as update:
            # The initial grid key is associated with any earlier row selection.
            ui.rerun = halt_on_rerun
            with self.assertRaises(Rerun):
                page._show_section(admin, 'item_types')
            self.assertTrue(ui.session_state['gw_config_add_mode_item_types'])
            first_key = ui.grid_events[-1][1]['key']

            # New rerun clears old selection while keeping Add mode active.
            ui.rerun = lambda: None
            ui.buttons.clear()
            page._show_section(admin, 'item_types')
            second_key = ui.grid_events[-1][1]['key']
            self.assertNotEqual(first_key, second_key)
            self.assertTrue(ui.session_state['gw_config_add_mode_item_types'])
            self.assertIn('**Add New Item Type**', ''.join(ui.markdowns))

            # Selecting an existing record must leave Add mode and show Edit.
            ui.grid_rows = [0]
            page._show_section(admin, 'item_types')
            self.assertFalse(ui.session_state['gw_config_add_mode_item_types'])
            self.assertIn('**Edit Item Type**', ''.join(ui.markdowns))
            create.assert_not_called()
            update.assert_not_called()

    def test_user_status_pending_diff_is_visible_before_db_update(self):
        from unittest.mock import patch
        from _goodwill_test_helpers import FakeStreamlit
        from goodwill.ui import users_page as page

        admin = {'user_id': 1, 'user_type': 'Administrator',
                 'can_manage_users_config': True}
        account = {'User_Id': 10, 'User_First_Name': 'Alex', 'User_Last_Name': 'Brown',
                   'User_Username': 'alex', 'User_Email': 'alex@example.org',
                   'User_Type': 'Store Staff', 'User_Is_Active': 1,
                   'Branch_Name': 'Mount Pleasant', 'Can_Manage_Users_Config': 0}
        directory = {'users': [account], 'branches': [], 'can_grant_access': True}
        ui = FakeStreamlit()
        ui.grid_rows = [0]
        ui.selects['gw_users_status_10_1'] = 'Inactive'
        with patch.object(page, 'st', ui), \
             patch.object(page, '_edit_profile_panel'), \
             patch.object(page, 'set_account_active') as save:
            page._directory(admin, directory)
            text = ''.join(ui.markdowns)
            self.assertNotIn('Saved status:', text)
            self.assertNotIn('Pending:', text)
            save.assert_not_called()
            opts = [kw for label, kw in ui.button_calls
                    if label == 'Save status']
            self.assertEqual(len(opts), 1)
            self.assertEqual(opts[0]['width'], 'content')
            self.assertEqual(opts[0]['type'], 'primary')
            self.assertFalse(opts[0]['disabled'])

            # No change: Save stays visible but is disabled.
            ui.markdowns.clear()
            ui.button_calls.clear()
            ui.selects['gw_users_status_10_1'] = 'Active'
            page._directory(admin, directory)
            self.assertNotIn('Saved status:', ''.join(ui.markdowns))
            opts = [kw for label, kw in ui.button_calls
                    if label == 'Save status']
            self.assertEqual(len(opts), 1)
            self.assertEqual(opts[0]['width'], 'content')
            self.assertEqual(opts[0]['type'], 'primary')
            self.assertTrue(opts[0]['disabled'])
            save.assert_not_called()
