"""Search history UI and isolation tests, without MySQL or a Streamlit server."""
import unittest
from _goodwill_test_helpers import FakeStreamlit, ensure_streamlit_importable

ensure_streamlit_importable()
from goodwill.ui.search_history import (
    MAX_RECENT_SEARCHES, clear_all_search_history, clear_search_history,
    recent_searches, remember_search, search_input,
)


class SearchHistoryStateTests(unittest.TestCase):
    def setUp(self):
        self.state = {}

    def test_confirmation_and_newest_first_deduplication(self):
        remember_search(self.state, 12, 'users', '  Shoes  ')
        remember_search(self.state, 12, 'users', 'furniture')
        remember_search(self.state, 12, 'users', 'shoes')
        self.assertEqual(recent_searches(self.state, 12, 'users'), ('shoes', 'furniture'))

    def test_blank_not_saved_and_history_is_bounded(self):
        remember_search(self.state, 12, 'users', '  ')
        remember_search(self.state, 12, 'users', '')
        for number in range(18):
            remember_search(self.state, 12, 'users', f'query-{number}')
        self.assertEqual(len(recent_searches(self.state, 12, 'users')), MAX_RECENT_SEARCHES)
        self.assertEqual(recent_searches(self.state, 12, 'users')[0], 'query-17')
        self.assertEqual(recent_searches(self.state, 12, 'users')[-1], 'query-10')

    def test_user_and_field_separation(self):
        remember_search(self.state, 12, 'gw_users_search', 'jane@example.com')
        self.assertEqual(recent_searches(self.state, 12, 'gw_users_search'), ('jane@example.com',))
        self.assertEqual(recent_searches(self.state, 13, 'gw_users_search'), ())
        self.assertEqual(recent_searches(self.state, 12, 'gw_config_find_brands'), ())

    def test_clear_only_selected_history_does_not_change_widget_input(self):
        remember_search(self.state, 12, 'users', 'jacket')
        remember_search(self.state, 12, 'tags', 'GW-1234')
        self.state['users'] = 'current search'
        clear_search_history(self.state, 12, 'users')
        self.assertEqual(self.state['users'], 'current search')
        self.assertEqual(recent_searches(self.state, 12, 'users'), ())
        self.assertEqual(recent_searches(self.state, 12, 'tags'), ('GW-1234',))

    def test_switching_account_clears_all_history_without_other_filter_state(self):
        remember_search(self.state, 12, 'users', 'jacket')
        remember_search(self.state, 13, 'users', 'table')
        self.state['gw_page'] = 'history'
        clear_all_search_history(self.state)
        self.assertEqual(recent_searches(self.state, 12, 'users'), ())
        self.assertEqual(recent_searches(self.state, 13, 'users'), ())
        self.assertEqual(self.state['gw_page'], 'history')


class SearchHistoryWidgetTests(unittest.TestCase):
    class RecordingUI(FakeStreamlit):
        def __init__(self, **kwargs):
            super().__init__(**kwargs)
            self.recorded_inputs = []

        def selectbox(self, label, options, *args, **kwargs):
            self.recorded_inputs.append((label, list(options), kwargs))
            return super().selectbox(label, options, *args, **kwargs)

    def test_one_editable_field_without_adjacent_recent_button(self):
        ui = self.RecordingUI()
        value = search_input('Search', key='search', actor_id=7, ui=ui)
        self.assertEqual(value, '')
        label, options, settings = ui.recorded_inputs[0]
        self.assertEqual(label, 'Search')
        self.assertEqual(options, [])
        self.assertTrue(settings['accept_new_options'])
        self.assertEqual(settings['index'], None)
        self.assertEqual(settings['filter_mode'], 'contains')
        self.assertEqual(settings['key'], 'search')
        self.assertEqual(ui.column_specs, [])
        self.assertEqual(ui.button_calls, [])

    def test_new_query_saved_only_after_confirming(self):
        ui = self.RecordingUI(selects={'search': 'Hat'})
        value = search_input('Search', key='search', actor_id=7, ui=ui)
        self.assertEqual(value, 'Hat')
        self.assertEqual(recent_searches(ui.session_state, 7, 'search'), ())
        ui.session_state['search'] = 'Hat'
        ui.recorded_inputs[0][2]['on_change']()
        self.assertEqual(recent_searches(ui.session_state, 7, 'search'), ('Hat',))
        self.assertEqual(ui.session_state['search'], 'Hat')
        after = self.RecordingUI(session=ui.session_state)
        search_input('Search', key='search', actor_id=7, ui=after)
        self.assertEqual(after.recorded_inputs[0][1], ['Hat', '🗑 Clear recent searches'])

    def test_select_existing_history_applies_and_reorders(self):
        ui = self.RecordingUI(session={'search': 'New'})
        remember_search(ui.session_state, 7, 'search', 'Old')
        remember_search(ui.session_state, 7, 'search', 'New')
        search_input('Search', key='search', actor_id=7, ui=ui)
        self.assertEqual(ui.recorded_inputs[0][1][:2], ['New', 'Old'])
        ui.session_state['search'] = 'Old'
        ui.recorded_inputs[0][2]['on_change']()
        self.assertEqual(ui.session_state['search'], 'Old')
        self.assertEqual(recent_searches(ui.session_state, 7, 'search'), ('Old', 'New'))

    def test_clear_history_from_dropdown_keeps_current_query(self):
        ui = self.RecordingUI(session={'search': 'Active'})
        remember_search(ui.session_state, 7, 'search', 'Old')
        search_input('Search', key='search', actor_id=7, ui=ui)
        self.assertEqual(ui.recorded_inputs[0][1][-1], '🗑 Clear recent searches')
        ui.session_state['search'] = '🗑 Clear recent searches'
        ui.recorded_inputs[0][2]['on_change']()
        self.assertEqual(recent_searches(ui.session_state, 7, 'search'), ())
        self.assertEqual(ui.session_state['search'], 'Active')

    def test_empty_search_clears_existing_filter(self):
        ui = self.RecordingUI(session={'search': 'Active'})
        search_input('Search', key='search', actor_id=7, ui=ui)
        ui.session_state['search'] = None
        ui.recorded_inputs[0][2]['on_change']()
        self.assertIsNone(ui.session_state['search'])
        self.assertEqual(recent_searches(ui.session_state, 7, 'search'), ())
        self.assertEqual(ui.session_state['gw_previous_search__7__search'], '')

    def test_max_chars_applies_to_unrestricted_custom_selectbox_input(self):
        ui = self.RecordingUI(session={'tag': 'X' * 30})
        search_input('Existing Tag ID', key='tag', actor_id=7, ui=ui,
                     record_on_change=False, max_chars=20)
        ui.recorded_inputs[0][2]['on_change']()
        self.assertEqual(ui.session_state['tag'], 'X' * 20)
        self.assertEqual(recent_searches(ui.session_state, 7, 'tag'), ())

    def test_explicit_lookup_does_not_add_unconfirmed_search(self):
        ui = self.RecordingUI(session={'tag': 'invalid-tag'})
        search_input('Existing Tag ID', key='tag', actor_id=7, ui=ui,
                     record_on_change=False, max_chars=20)
        self.assertIn('on_change', ui.recorded_inputs[0][2])
        ui.recorded_inputs[0][2]['on_change']()
        self.assertEqual(recent_searches(ui.session_state, 7, 'tag'), ())

    def test_selecting_known_tag_does_not_add_new_failed_tag(self):
        ui = self.RecordingUI(session={'tag': 'new-invalid-tag'})
        remember_search(ui.session_state, 7, 'tag', 'TN26-100002')
        search_input('Existing Tag ID', key='tag', actor_id=7, ui=ui,
                     record_on_change=False)
        ui.recorded_inputs[0][2]['on_change']()
        self.assertEqual(recent_searches(ui.session_state, 7, 'tag'), ('TN26-100002',))
        ui.session_state['tag'] = 'TN26-100002'
        ui.recorded_inputs[0][2]['on_change']()
        self.assertEqual(recent_searches(ui.session_state, 7, 'tag'), ('TN26-100002',))

    def test_clear_all_on_account_switch_forgets_previous_query_state(self):
        ui = self.RecordingUI(session={'search': 'test'})
        search_input('Search', key='search', actor_id=7, ui=ui)
        self.assertIn('gw_previous_search__7__search', ui.session_state)
        clear_all_search_history(ui.session_state)
        self.assertNotIn('gw_previous_search__7__search', ui.session_state)


class SearchPageIntegrationTests(unittest.TestCase):
    def test_ten_text_search_sites_plus_successful_reprint_are_wired(self):
        from pathlib import Path
        root = Path(__file__).resolve().parents[1]
        pages = {
            'users_page.py': ('gw_users_search',),
            'configuration_page.py': ('gw_config_find_{kind}',),  # Five sections.
            'staff_guidelines_page.py': ('gw_learn_search', 'gw_attribute_reference_search'),
            'dashboard_page.py': ("{prefix}_search", 'gw_reprint_tag_input'),
        }
        for name, keys in pages.items():
            source = (root / 'goodwill/ui' / name).read_text(encoding='utf-8')
            self.assertIn('search_input(', source)
            for key in keys:
                with self.subTest(file=name, key=key):
                    self.assertIn(key, source)
        dashboard = (root / 'goodwill/ui/dashboard_page.py').read_text(encoding='utf-8')
        self.assertIn('record_on_change=False', dashboard)
        self.assertIn('remember_search(st.session_state, user["user_id"], "gw_reprint_tag_input", selected_tag)', dashboard)

    def test_reprint_history_only_after_successful_lookup(self):
        from unittest.mock import Mock, patch
        from goodwill.ui import dashboard_page
        actor = {'user_id': 4, 'user_type': 'Store Staff'}
        receipt = {'tag_number': 'TN26-100002', 'description': 'Jacket',
                   'category': 'Clothing', 'final_price': '14.50',
                   'brand': 'Standard', 'condition': 'Good', 'branch_name': 'North'}
        fake = FakeStreamlit(selects={'gw_reprint_tag_input': 'TN26-100002'},
                            buttons={'gw_lookup_tag': True})
        with patch.object(dashboard_page, 'st', fake), \
             patch.object(dashboard_page, 'get_reprint_receipt', return_value=None):
            dashboard_page.show_reprint_tag(actor, Mock())
        self.assertEqual(recent_searches(fake.session_state, 4, 'gw_reprint_tag_input'), ())
        with patch.object(dashboard_page, 'st', fake), \
             patch.object(dashboard_page, 'get_reprint_receipt', return_value=receipt), \
             patch('goodwill.services.pricing_decision.printable_label_pdf', return_value=b'%PDF-test'):
            dashboard_page.show_reprint_tag(actor, Mock())
        self.assertEqual(recent_searches(fake.session_state, 4, 'gw_reprint_tag_input'), ('TN26-100002',))
        self.assertEqual(len(fake.downloads), 1)

    def test_router_account_switch_clears_prior_account_history(self):
        from unittest.mock import patch
        from goodwill.ui import dashboard_router
        actor = {'user_id': 9, 'user_type': 'Store Staff'}
        fake = FakeStreamlit(session={'gw_nav_owner_id': 7, 'gw_page': 'history'})
        remember_search(fake.session_state, 7, 'gw_users_search', 'private email')
        with patch.object(dashboard_router, 'st', fake), \
             patch.object(dashboard_router, 'render_nav_header'), \
             patch.object(dashboard_router, 'show_staff_dashboard'):
            dashboard_router.render_authenticated_app(actor)
        self.assertEqual(recent_searches(fake.session_state, 7, 'gw_users_search'), ())
        self.assertEqual(fake.session_state['gw_page'], 'staff_dashboard')


if __name__ == '__main__':
    unittest.main()
