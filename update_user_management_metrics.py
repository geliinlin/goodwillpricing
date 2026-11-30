#!/usr/bin/env python3
"""Safely update only Goodwill User Management's five summary metrics.

Usage (run in goodwillpricing project root):
    python update_user_management_metrics.py

Preserves all other user_page.py changes (including Save Status button).
Does not open MySQL, run migrations, or modify user data.
"""
from __future__ import annotations

import ast
from pathlib import Path
import shutil
import sys

START = "    active_users = sum(bool(r['User_Is_Active']) for r in users)"
END = "    term_col, role_col, status_col = st.columns([2, 1, 1], gap='small')"
MARKER = 'gw-users-metrics-grid'

REPLACEMENT = '''    # All counts are computed from the complete directory, before filters.
    # Keep the two user roles distinct from the separate access permission.
    metrics = [
        (len(users), 'Users in your scope'),
        (sum(bool(r['User_Is_Active']) for r in users), 'Active accounts'),
        (sum(r.get('User_Type') == ROLE_STAFF for r in users), 'Store Staff'),
        (sum(r.get('User_Type') == ROLE_ADMIN for r in users), 'Administrators'),
        (sum(bool(r.get('Can_Manage_Users_Config')) for r in users),
         'Users + Configuration access'),
    ]
    _html('<div class="gw-users-metrics-grid" aria-label="User account summary">'
          + ''.join(
              f'<div class="gw-users-metric"><strong>{count}</strong>'
              f'<span>{_safe(label)}</span></div>'
              for count, label in metrics
          )
          + '</div>')
'''

CSS = '''
/* Five User Management summary metrics: equal cards, responsive wrapping. */
.gw-users-metrics-grid {
    display: grid;
    grid-template-columns: repeat(5, minmax(0, 1fr));
    gap: 16px;
    margin-bottom: 22px;
}
.gw-users-metrics-grid > .gw-users-metric {
    box-sizing: border-box;
    display: flex;
    flex-direction: column;
    justify-content: center;
    align-items: flex-start;
    gap: 5px;
    min-width: 0;
    min-height: 104px;
    margin: 0;
    padding: 16px 18px;
}
.gw-users-metrics-grid .gw-users-metric strong {
    font-size: 28px;
    line-height: 1.12;
}
.gw-users-metrics-grid .gw-users-metric span {
    font-size: 13px;
    line-height: 1.35;
    overflow-wrap: anywhere;
}
@media (max-width: 1300px) {
    .gw-users-metrics-grid { grid-template-columns: repeat(3, minmax(0, 1fr)); }
}
@media (max-width: 850px) {
    .gw-users-metrics-grid { grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 12px; }
    .gw-users-metrics-grid > .gw-users-metric { min-height: 92px; padding: 14px 16px; }
}
@media (max-width: 480px) {
    .gw-users-metrics-grid { grid-template-columns: minmax(0, 1fr); }
}
'''


def patch(project: Path) -> None:
    py = project / 'users_page.py'
    css = project / 'styles' / 'users.css'
    if not py.is_file() or not css.is_file():
        raise SystemExit('Error: Run this script in the goodwillpricing project root; expected users_page.py and styles/users.css.')
    original_py = py.read_text(encoding='utf-8')
    original_css = css.read_text(encoding='utf-8')
    if MARKER in original_py and 'Store Staff' in original_py and 'Administrators' in original_py:
        print('User Management counts are already updated; no source changes needed.')
        if MARKER not in original_css:
            raise SystemExit('The summary HTML is updated, but CSS is missing. Add the CSS rules or restore from backup.')
        return
    if START not in original_py or END not in original_py:
        raise SystemExit('The User Management statistics block differs from the expected version. No files changed; please share current users_page.py.')
    start = original_py.index(START)
    end = original_py.index(END, start)
    section = original_py[start:end]
    if "cols = st.columns(3, gap='medium')" not in section:
        raise SystemExit('Unexpected metric layout. No files changed; please share current users_page.py.')
    changed_py = original_py[:start] + REPLACEMENT + original_py[end:]
    ast.parse(changed_py, filename=str(py))
    changed_css = original_css if MARKER in original_css else original_css.rstrip() + '\n' + CSS
    # Only make backups after all validation succeeds; do not overwrite an existing backup.
    for source in (py, css):
        backup = source.with_name(source.name + '.metrics.bak')
        if not backup.exists():
            shutil.copy2(source, backup)
    py.write_text(changed_py, encoding='utf-8')
    css.write_text(changed_css, encoding='utf-8')
    print('Updated:', py.relative_to(project), 'and', css.relative_to(project))
    print('Summary cards: Total Users, Active Accounts, Store Staff, Administrators, Users + Configuration access.')
    print('All other page code, including Save Status text and behavior, was preserved.')
    print('Backups: users_page.py.metrics.bak and styles/users.css.metrics.bak')


if __name__ == '__main__':
    patch(Path.cwd().resolve())
