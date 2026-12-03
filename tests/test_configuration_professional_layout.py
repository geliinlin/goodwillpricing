"""Configuration visual-density regressions; no live Streamlit or database."""
from __future__ import annotations

import unittest
from unittest.mock import patch

from _goodwill_test_helpers import FakeStreamlit, ensure_streamlit_importable

ensure_streamlit_importable()
from goodwill.ui import configuration_page as page

ADMIN = {'user_id': 7, 'user_type': 'Administrator', 'can_manage_users_config': True}


def item_row(idx: int, description: str = '') -> dict:
    return {
        'Item_Type_Id': idx, 'Item_Type_Name': f'Item type {idx}',
        'Item_Type_Is_Active': 1, 'Item_Type_Description': description,
        'category_count': 0, 'guideline_count': 0, 'item_count': 0,
    }


class ConfigurationPolishTests(unittest.TestCase):
    def render(self, rows, *, selected=()):
        ui = FakeStreamlit()
        ui.grid_rows = list(selected)
        with patch.object(page, 'st', ui), \
             patch.object(page, 'load_master_data', return_value=rows):
            if selected:
                # These tests concern layout; the underlying editor is tested
                # separately in the service and page suites.
                with patch.object(page, '_editing_fields', return_value={'Item_Type_Name': 'Item type 1', 'Item_Type_Description': ''}), \
                     patch.object(page, 'snapshot_for_row', return_value='12345'):
                    page._show_section(ADMIN, 'item_types')
            else:
                page._show_section(ADMIN, 'item_types')
        return ui

    def test_eight_row_directory_compact_with_empty_descriptions_hidden(self):
        ui = self.render([item_row(i) for i in range(1, 9)])
        frame, opts = ui.grid_events[0]
        self.assertEqual(opts['height'], 440)
        self.assertNotIn('Description', frame.columns)
        self.assertIn('Categories', frame.columns)
        self.assertEqual(opts['selection_mode'], 'single-row')
        self.assertEqual(opts['on_select'], 'rerun')
        self.assertEqual(opts['column_config']['No.'][0], ('ID',))
        self.assertTrue(any('8 of 8 entries' in html for html in ui.markdowns))
        self.assertTrue(any('Choose a row to start editing' in html for html in ui.markdowns))
        self.assertTrue(any('Add Item Type' in label for label, _ in ui.button_calls))

    def test_populated_descriptions_remain_visible(self):
        ui = self.render([item_row(1, 'Valid description')])
        frame, opts = ui.grid_events[0]
        self.assertIn('Description', frame.columns)
        self.assertEqual(frame.iloc[0]['Description'], 'Valid description')
        self.assertEqual(opts['height'], 440)

    def test_many_rows_stay_scrollable(self):
        ui = self.render([item_row(i) for i in range(1, 40)])
        _, opts = ui.grid_events[0]
        self.assertEqual(opts['height'], 540)

    def test_empty_filter_keeps_no_results_message_and_add(self):
        ui = self.render([])
        self.assertIn('No matching master-data entries.', ui.infos)
        self.assertTrue(any('Add Item Type' in label for label, _ in ui.button_calls))

    def test_selected_row_keeps_editor_and_save_controls(self):
        ui = self.render([item_row(1)], selected=(0,))
        self.assertTrue(any('Save Changes' == label for label, _ in ui.button_calls))
        self.assertFalse(any('Choose a row to start editing' in html for html in ui.markdowns))


if __name__ == '__main__':
    unittest.main()
