"""Pricing History layout regression tests (offline; no database connection)."""
import unittest
from unittest.mock import Mock, patch

from _goodwill_test_helpers import FakeStreamlit, ensure_streamlit_importable

ensure_streamlit_importable()
from goodwill.ui import dashboard_page as page


class CaptionUI(FakeStreamlit):
    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.captions = []

    def caption(self, value, *args, **kwargs):
        self.captions.append(value)


class HistoryFilterLayoutTests(unittest.TestCase):
    STAFF = {'user_id': 5, 'user_type': 'Store Staff'}
    ADMIN = {'user_id': 1, 'user_type': 'Administrator'}

    def render(self, user, ui):
        opts = {'categories': [{'id': 2, 'name': 'Accessories'}],
                'branches': [{'id': 3, 'name': 'Mount Pleasant'}],
                'staff': [{'id': 5, 'first_name': 'A', 'last_name': 'B'}]}
        with patch.object(page, 'st', ui), \
             patch.object(page, 'get_history_filter_options', return_value=opts), \
             patch.object(page, 'get_filtered_history', return_value=[{}] * 14) as lookup, \
             patch.object(page, '_activity'):
            page.show_pricing_history(user, Mock())
        return lookup

    def test_staff_four_filters_fit_in_single_columns_row(self):
        ui = CaptionUI(selects={'gw_history_staff_search': 'jackets',
                                'gw_history_staff_category': 2,
                                'gw_history_staff_change': 'Override'})
        lookup = self.render(self.STAFF, ui)
        self.assertEqual(len(ui.column_specs), 1)
        self.assertEqual(ui.column_specs[0][0], [2.2, 1.05, 1.15, 1.35])
        self.assertEqual(lookup.call_args.kwargs['keyword'], 'jackets')
        self.assertEqual(lookup.call_args.kwargs['category_id'], 2)
        self.assertEqual(lookup.call_args.kwargs['price_change'], 'Override')
        self.assertEqual(ui.captions, ['14 decisions shown · Max 200 · Your decisions only'])
        self.assertIn('Reset history filters', [label for label, _ in ui.button_calls])

    def test_admin_six_filters_fit_in_single_columns_row(self):
        ui = CaptionUI(selects={'gw_history_admin_branch': 3,
                                'gw_history_admin_staff': 5})
        lookup = self.render(self.ADMIN, ui)
        self.assertEqual(len(ui.column_specs), 1)
        self.assertEqual(ui.column_specs[0][0], [2.2, 1.05, 1.15, 1.25, 1.15, 1.25])
        self.assertEqual(lookup.call_args.kwargs['branch_id'], 3)
        self.assertEqual(lookup.call_args.kwargs['staff_id'], 5)
        self.assertEqual(ui.captions, ['14 decisions shown · Max 200 · Older store records may show Unknown'])

    def test_custom_date_range_keeps_a_second_row_when_selected(self):
        ui = CaptionUI(selects={'gw_history_staff_date': 'Custom range'})
        self.render(self.STAFF, ui)
        self.assertEqual(ui.column_specs[0][0], [2.2, 1.05, 1.15, 1.35])
        self.assertEqual(ui.column_specs[1][0], 2)


if __name__ == '__main__':
    unittest.main()
