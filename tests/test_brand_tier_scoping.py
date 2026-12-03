"""Offline checks for type-scoped Brand Tiers and staged status controls.

These checks do not assert that live MySQL has been migrated. Run migration
009 on a database backup and perform an E2E browser regression separately.
"""
import ast
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]

def get(path):
    return (ROOT / path).read_text(encoding='utf-8')

class TypeScopedBrandTests(unittest.TestCase):
    def test_python_files_compile(self):
        for name in ('goodwill/services/configuration_service.py','goodwill/ui/configuration_page.py',
                     'goodwill/services/guidelines.py','goodwill/ui/guideline_page.py','goodwill/services/item_search.py',
                     'goodwill/ui/item_search_page.py','goodwill/services/staff_guidelines_service.py',
                     'goodwill/ui/staff_guidelines_page.py','goodwill/data/dashboard_data.py',
                     'goodwill/ui/dashboard_page.py','goodwill/ui/users_page.py','goodwill/data/reports_data.py','goodwill/ui/reports_page.py'):
            with self.subTest(name=name):
                ast.parse(get(name))
    def test_brand_parent_required_for_creation_and_update(self):
        s=get('goodwill/services/configuration_service.py')
        self.assertIn("if spec.kind in ('categories', 'brands'):", s)
        self.assertIn("_ensure_brand_unreferenced(cur, entity_id)", s)
        self.assertIn("'Item_Type_Id'", s)
        self.assertIn("fk_brand_item_type", get('migrations/009_brand_tier_item_type.sql'))
    def test_master_directory_shows_parent_and_filter(self):
        s=get('goodwill/ui/configuration_page.py')
        self.assertIn("if kind in ('categories', 'brands'):",s)
        self.assertIn("entry['Item Type'] = row.get('Item_Type_Name'",s)
        self.assertIn("if spec.kind in ('categories', 'brands'):",s)
    def test_guidelines_and_staff_match_parent_type(self):
        self.assertIn("'BRAND') else ''",get('goodwill/services/guidelines.py'))
        self.assertIn('b.Item_Type_Id = g.Item_Type_Id',get('goodwill/services/guidelines.py'))
        self.assertIn('br.Item_Type_Id = g.Item_Type_Id',get('goodwill/services/item_search.py'))
        self.assertIn("'Brand_Item_Type'",get('goodwill/ui/item_search_page.py'))
        self.assertIn('b.Item_Type_Id = g.Item_Type_Id',get('goodwill/services/staff_guidelines_service.py'))
    def test_migration_preserves_history_and_uses_composite_fks(self):
        s=get('migrations/009_brand_tier_item_type.sql')
        self.assertIn('INSERT INTO BRAND',s)
        self.assertIn('UPDATE PRICING_GUIDELINE SET Brand_Id=v_new',s)
        self.assertIn('UPDATE ITEM SET Brand_Id=v_new',s)
        self.assertIn('fk_item_type_brand_pair',s)
        self.assertIn('fk_guideline_type_brand_pair',s)
        self.assertIn('BACK UP',s)
    def test_status_controls_staged_and_explicit_save(self):
        g=get('goodwill/ui/guideline_page.py');u=get('goodwill/ui/users_page.py')
        self.assertIn("st.segmented_control(",g)
        self.assertIn("st.segmented_control(",u)
        self.assertNotIn('key=f"gw_toggle_',g)
        self.assertIn('save_guideline(',g)
        self.assertIn('set_account_active(',u)
        self.assertIn('Unsaved change',g)
        self.assertIn('disabled=not status_changed',u)
        self.assertNotIn('Saved status:',u)
    def test_dashboards_have_no_recent_activity_section(self):
        s=get('goodwill/ui/dashboard_page.py')
        self.assertNotIn('_section("Recent Pricing Activity")',s)
        self.assertNotIn('_section("Recent Pricing Decisions")',s)
        self.assertIn('show_pricing_history(',s)
    def test_branch_provenance_is_never_guessed_from_current_staff(self):
        s=get('goodwill/data/reports_data.py')
        self.assertIn("d.Decision_Branch_Id IS NULL THEN 'Not recorded (legacy)'",s)
        self.assertIn('b.Branch_Id = d.Decision_Branch_Id',s)
        self.assertNotIn('b.Branch_Id = ss.Branch_Id',s)
    def test_sort_header_shield_and_server_priorities(self):
        self.assertIn('sort_rows(filter_rows(rows, selected, status=status_filter), sorts)',get('goodwill/ui/guideline_page.py'))
        css=get('styles/guidelines.css')
        self.assertIn('[data-testid="stDataFrame"]::after',css)
        self.assertIn('height: 39px',css)

if __name__=='__main__':
    unittest.main()
