"""Offline regression checks for User Management's five responsive summary cards."""
import ast
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


def metrics_from_source(users):
    source = (ROOT / 'goodwill/ui/users_page.py').read_text(encoding='utf-8')
    tree = ast.parse(source)
    directory = next(node for node in tree.body if isinstance(node, ast.FunctionDef)
                     and node.name == '_directory')
    assignment = next(node for node in directory.body if isinstance(node, ast.Assign)
                      and any(isinstance(target, ast.Name) and target.id == 'metrics'
                              for target in node.targets))
    expr = ast.Expression(body=assignment.value)
    ast.fix_missing_locations(expr)
    return eval(compile(expr, str(ROOT / 'goodwill/ui/users_page.py'), 'eval'),
                {'ROLE_STAFF': 'Store Staff', 'ROLE_ADMIN': 'Administrator'},
                {'users': users})


class UserSummaryMetricsTests(unittest.TestCase):
    def test_counts_are_by_role_and_not_only_active(self):
        rows = [
            {'User_Type': 'Store Staff', 'User_Is_Active': 1, 'Can_Manage_Users_Config': 0},
            {'User_Type': 'Store Staff', 'User_Is_Active': 0, 'Can_Manage_Users_Config': 0},
            {'User_Type': 'Administrator', 'User_Is_Active': 1, 'Can_Manage_Users_Config': 1},
            {'User_Type': 'Administrator', 'User_Is_Active': 1, 'Can_Manage_Users_Config': 0},
        ]
        self.assertEqual(metrics_from_source(rows), [
            (4, 'Users in your scope'),
            (3, 'Active accounts'),
            (2, 'Store Staff'),
            (2, 'Administrators'),
            (1, 'Users + Configuration access'),
        ])

    def test_zero_records(self):
        self.assertEqual([n for n, _ in metrics_from_source([])], [0, 0, 0, 0, 0])

    def test_grid_responsive_and_separate_from_existing_controls(self):
        css = (ROOT / 'styles/users.css').read_text(encoding='utf-8')
        py = (ROOT / 'goodwill/ui/users_page.py').read_text(encoding='utf-8')
        self.assertIn('gw-users-metrics-grid', css)
        self.assertIn('repeat(5, minmax(0, 1fr))', css)
        self.assertIn('max-width: 850px', css)
        self.assertIn('gw-users-metrics-grid', py)
        self.assertIn('gw_users_status_actions', py)
        self.assertIn("key='gw_users_add_open'", py)

if __name__ == '__main__':
    unittest.main()
