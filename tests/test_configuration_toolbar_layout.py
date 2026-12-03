"""Configuration toolbar placement checks; no database or browser required."""
from __future__ import annotations

from contextlib import contextmanager
import unittest
from unittest.mock import patch

from _goodwill_test_helpers import FakeStreamlit, ensure_streamlit_importable

ensure_streamlit_importable()
from goodwill.ui import configuration_page as page


ADMIN = {'user_id': 7, 'user_type': 'Administrator', 'can_manage_users_config': True}


class ToolbarUI(FakeStreamlit):
    """Track which columns own rendered widgets, including nested columns."""
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.scope = []
        self.widgets = []

    def columns(self, spec, *args, **kwargs):
        group_index = len(self.column_specs)
        self.column_specs.append((spec, kwargs))
        if group_index == 0:
            names = ('configuration_section', 'toolbar_filters')
        elif len(spec) == 3:
            names = ('search', 'item_type', 'status')
        else:
            names = ('search', 'status')

        @contextmanager
        def scoped(name):
            self.scope.append(name)
            try:
                yield
            finally:
                self.scope.pop()

        return [scoped(name) for name in names]

    def selectbox(self, label, options, *args, **kwargs):
        self.widgets.append((label, tuple(self.scope), kwargs.get('key')))
        return super().selectbox(label, options, *args, **kwargs)

    def segmented_control(self, label, options, *args, **kwargs):
        self.widgets.append((label, tuple(self.scope), kwargs.get('key')))
        return super().segmented_control(label, options, *args, **kwargs)


class ConfigurationToolbarLayoutTests(unittest.TestCase):
    def render(self, section, ui=None):
        ui = ui or ToolbarUI(selects={'gw_config_section': section})
        def lookup(_user, kind):
            if kind == 'item_types':
                return [{'Item_Type_Id': 4, 'Item_Type_Name': 'Clothing',
                         'Item_Type_Is_Active': 1, 'Item_Type_Description': '',
                         'category_count': 0, 'guideline_count': 0, 'item_count': 0}]
            return []
        with patch.object(page, 'st', ui), \
             patch.object(page, 'has_management_access', return_value=True), \
             patch.object(page, 'load_styles'), \
             patch.object(page, 'load_master_data', side_effect=lookup) as load, \
             patch.object(page, 'load_audit', return_value=[]) as audit:
            page.show_configuration(ADMIN)
        return ui, load, audit

    def test_search_and_status_appear_to_right_of_section_tabs(self):
        ui, _, _ = self.render('Item Types')
        self.assertEqual(ui.column_specs[0],
                         ([1.1, 1.2], {'gap': 'medium', 'vertical_alignment': 'bottom'}))
        self.assertEqual(ui.column_specs[1],
                         ([2.3, .85], {'gap': 'small'}))
        self.assertIn(('Configuration section', ('configuration_section',), 'gw_config_section'), ui.widgets)
        self.assertIn(('Search', ('toolbar_filters', 'search'), 'gw_config_find_item_types'), ui.widgets)
        self.assertIn(('Status', ('toolbar_filters', 'status'), 'gw_config_status_item_types'), ui.widgets)

    def test_categories_and_brands_keep_item_type_filter_inside_toolbar(self):
        for section, kind in [('Categories', 'categories'), ('Brand Tiers', 'brands')]:
            with self.subTest(section=section):
                ui, _, _ = self.render(section)
                self.assertEqual(ui.column_specs[1], ([2.3, 1.5, .9], {'gap': 'small'}))
                self.assertIn(('Search', ('toolbar_filters', 'search'), f'gw_config_find_{kind}'), ui.widgets)
                self.assertIn(('Item Type', ('toolbar_filters', 'item_type'),
                               f'gw_config_{kind}_type_filter'), ui.widgets)
                self.assertIn(('Status', ('toolbar_filters', 'status'),
                               f'gw_config_status_{kind}'), ui.widgets)

    def test_change_history_has_no_search_or_status_filters(self):
        ui, load, audit = self.render('Change History')
        self.assertEqual(len(ui.column_specs), 1)
        self.assertEqual([w[0] for w in ui.widgets], ['Configuration section'])
        load.assert_not_called()
        audit.assert_called_once_with(ADMIN)

    def test_existing_search_and_status_filter_values_still_apply(self):
        ui = ToolbarUI(selects={
            'gw_config_section': 'Item Types',
            'gw_config_find_item_types': 'no match',
            'gw_config_status_item_types': 'Inactive',
        })
        ui, _, _ = self.render('Item Types', ui)
        self.assertIn('No matching master-data entries.', ui.infos)
        self.assertIn(('Search', ('toolbar_filters', 'search'), 'gw_config_find_item_types'), ui.widgets)
        self.assertIn(('Status', ('toolbar_filters', 'status'), 'gw_config_status_item_types'), ui.widgets)


if __name__ == '__main__':
    unittest.main()
