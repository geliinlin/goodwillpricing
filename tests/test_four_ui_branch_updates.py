"""Regression checks for 2026-11-30 user requests; all offline."""
from pathlib import Path
import unittest
from unittest.mock import patch
from _goodwill_test_helpers import FakeStreamlit, ensure_streamlit_importable
ensure_streamlit_importable()
from goodwill.ui import item_search_page as pricing
from goodwill.ui import dashboard_page as dash

ROOT = Path(__file__).resolve().parents[1]

class FourUpdatesTests(unittest.TestCase):
    def setUp(self):
        self.ui = FakeStreamlit()
        self.patcher = patch.object(pricing, 'st', self.ui)
        self.patcher.start()
        self.addCleanup(self.patcher.stop)

    def test_item_type_change_resets_three_dependents(self):
        self.ui.session_state.update({
            'module3_Item_Type_Id': 2,
            'module3_Category_Id': 7,
            'module3_Brand_Id': 12,
            'module3_Condition_Id': 4,
            pricing.DRAFT_KEY: {'id': 5},
        })
        pricing._type_changed()
        self.assertEqual(self.ui.session_state['module3_Item_Type_Id'], 2)
        for key in ('module3_Category_Id','module3_Brand_Id','module3_Condition_Id',pricing.DRAFT_KEY):
            self.assertNotIn(key, self.ui.session_state)

    def test_type_change_creates_fresh_empty_widget_ids(self):
        old = {
            'Item_Type_Id': {1:'Clothing', 2:'Books'},
            'Category_Id': {7:'Jeans', 8:'Novels'},
            'Category_Item_Type': {7:1, 8:2},
            'Brand_Id': {12:'Designer', 13:'Paperback'},
            'Brand_Item_Type': {12:1, 13:2},
            'Condition_Id': {4:'Good'},
        }
        self.ui.selects.update(module3_Item_Type_Id=1, module3_Category_Id=7,
                               module3_Brand_Id=12, module3_Condition_Id=4)
        self.assertEqual(pricing._select('Item_Type_Id','Item Type',old), 1)
        self.assertEqual(pricing._select('Category_Id','Category',old,1), 7)
        self.assertEqual(pricing._select('Brand_Id','Brand Tier',old,1), 12)
        self.assertEqual(pricing._select('Condition_Id','Condition',old), 4)
        self.ui.selects['module3_Item_Type_Id'] = 2  # simulate user changing Item Type
        self.assertEqual(pricing._select('Item_Type_Id','Item Type',old), 2)
        with patch.object(self.ui, 'selectbox', wraps=self.ui.selectbox) as spy:
            self.assertIsNone(pricing._select('Category_Id','Category',old,2))
            self.assertEqual(spy.call_args.kwargs['options'], [8])
            self.assertIsNone(spy.call_args.kwargs['index'])
            self.assertEqual(spy.call_args.kwargs['placeholder'],'Choose an option')
            self.assertIn('_type_v1',spy.call_args.kwargs['key'])
            self.assertIsNone(pricing._select('Brand_Id','Brand Tier',old,2))
            self.assertEqual(spy.call_args.kwargs['options'], [13])
            self.assertIsNone(pricing._select('Condition_Id','Condition',old))
            self.assertEqual(spy.call_args.kwargs['options'], [4])
        self.assertNotIn('module3_Category_Id',self.ui.session_state)
        self.assertNotIn('module3_Brand_Id',self.ui.session_state)
        self.assertNotIn('module3_Condition_Id',self.ui.session_state)
        # Switching back to Clothing must not resurrect old selections.
        self.ui.selects['module3_Item_Type_Id'] = 1
        self.assertEqual(pricing._select('Item_Type_Id','Item Type',old), 1)
        self.assertIsNone(pricing._select('Category_Id','Category',old,1))
        self.assertIsNone(pricing._select('Brand_Id','Brand Tier',old,1))
        self.assertIsNone(pricing._select('Condition_Id','Condition',old))

    def test_type_callback_also_changes_widget_version(self):
        self.ui.session_state.update({
            'module3_Item_Type_Id':2,
            'module3_Category_Id':7,
            'module3_Brand_Id':12,
            'module3_Condition_Id':4,
            pricing.DRAFT_KEY: {'id':5},
        })
        pricing._type_changed()
        self.assertEqual(self.ui.session_state[pricing.TYPE_VERSION_KEY],1)
        self.assertEqual(self.ui.session_state[pricing.LAST_TYPE_KEY],2)
        self.assertNotIn(pricing.DRAFT_KEY,self.ui.session_state)
        self.assertIsNone(pricing._select('Category_Id','Category',{'Category_Id':{8:'Novels'},'Category_Item_Type':{8:2}},2))

    def test_select_uses_native_empty_placeholder_without_fake_choice(self):
        with patch.object(self.ui, 'selectbox', wraps=self.ui.selectbox) as select:
            self.assertIsNone(pricing._select('Item_Type_Id','Item Type',{'Item_Type_Id': {1:'Clothing',2:'Books'}}))
        kw=select.call_args.kwargs
        self.assertEqual(kw['options'], [1,2])
        self.assertIsNone(kw['index'])
        self.assertEqual(kw['placeholder'],'Choose an option')
        self.assertEqual(kw['format_func'](1), 'Clothing')
        self.assertNotIn(None,kw['options'])

    def test_helper_captions_are_removed(self):
        source=(ROOT/'goodwill/ui/item_search_page.py').read_text()
        self.assertNotIn("st.caption('No-label, Generic, Name brand or Designer')", source)
        self.assertNotIn("st.caption('Assess wear, damage and overall quality before pricing.')",source)

    def test_dashboard_pricing_button_shares_hero_card_with_steps(self):
        source=(ROOT/'goodwill/ui/dashboard_page.py').read_text()
        self.assertIn('details, action = st.columns([4.6, 1]',source)
        self.assertIn('with action:',source)
        css=(ROOT/'styles/dashboard.css').read_text()
        self.assertIn('width: 100%;',css)
        self.assertIn('background: var(--gw-accent-soft)',css)
        self.assertNotIn('max-width: 1120px',css)

    def test_sql_backfill_is_opt_in_and_preserves_originals(self):
        sql=(ROOT/'migrations/010_backfill_legacy_decision_branches.sql').read_text()
        self.assertIn('SET @gw_enable_legacy_branch_backfill = 0', sql)
        self.assertIn('GW_LEGACY_BRANCH_BACKFILL_AUDIT',sql)
        self.assertIn('JOIN STORE_STAFF ss ON ss.Staff_Id=d.Staff_Id',sql)
        self.assertIn('WHERE d.Decision_Branch_Id IS NULL',sql)
        self.assertIn('COMMIT;',sql)

if __name__=='__main__':
    unittest.main()
