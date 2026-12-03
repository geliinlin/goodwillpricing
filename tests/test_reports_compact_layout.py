"""Reports presentation contract: compact toolbar and visuals without data changes."""
from __future__ import annotations

from unittest.mock import patch

from _goodwill_test_helpers import FakeStreamlit, ensure_streamlit_importable
ensure_streamlit_importable()
from goodwill.ui import reports_page as page
from test_reports_page import ADMIN, sample_report


def _render(ui: FakeStreamlit):
    with patch.object(page, 'st', ui), \
         patch.object(page, 'load_styles'), \
         patch.object(page, 'build_reports_pdf', return_value=b'%PDF') as pdf, \
         patch.object(page, 'get_report_filter_options', return_value={
             'branches': [{'branch_id': 1, 'branch_name': 'Mount Pleasant'}],
             'staff': [{'staff_id': 8, 'staff_name': 'Ashley Brennan', 'is_active': True}],
             'categories': [{'category_id': 4, 'category_name': 'Jeans'}],
             'item_types': [{'item_type_id': 3, 'item_type_name': 'Clothing'}],
         }), \
         patch.object(page, 'get_report_snapshot', return_value=sample_report()) as query:
        page.show_admin_reports(ADMIN)
    return query, pdf


def test_six_report_filters_share_one_row_without_expander():
    ui = FakeStreamlit()
    with patch.object(ui, 'expander', wraps=ui.expander) as expander, \
         patch.object(ui, 'selectbox', wraps=ui.selectbox) as selects:
        query, pdf = _render(ui)
    toolbar = [spec for spec, kw in ui.column_specs if isinstance(spec, (tuple, list)) and len(spec) == 6]
    assert len(toolbar) == 1
    labels = {call.args[0] for call in selects.call_args_list}
    assert labels == {'Branch', 'Store Staff', 'Time range', 'Category', 'Item Type', 'Price adjustment'}
    expander.assert_not_called()
    assert query.call_count == 1
    pdf.assert_called_once()


def test_custom_dates_preserved_with_six_filter_row():
    from datetime import date
    ui = FakeStreamlit(session={
        'gw_reports_days': 'custom', 'gw_reports_category': 4,
        'gw_reports_adjustment': 'overrides',
        'gw_reports_start_date': date(2026, 11, 1),
        'gw_reports_end_date': date(2026, 11, 30),
    })
    query, _ = _render(ui)
    assert query.call_args.kwargs['start_date'] == date(2026, 11, 1)
    assert query.call_args.kwargs['end_date'] == date(2026, 11, 30)
    assert query.call_args.kwargs['category_id'] == 4
    assert query.call_args.kwargs['adjustment'] == 'overrides'
    assert any(isinstance(spec, (tuple, list)) and len(spec) == 6 for spec, _ in ui.column_specs)
    html = ''.join(ui.styles)
    assert 'Dates: ET' in html
    assert 'All branches' in html
    assert 'Jeans' in html
    assert 'Overrides only' in html


def test_compact_report_css_is_scoped_to_reports():
    from pathlib import Path
    css = Path(__file__).resolve().parents[1] / 'styles' / 'reports.css'
    text = css.read_text()
    assert '.st-key-gw_reports_filters' in text
    assert '.st-key-gw_reports_staff_panel' in text
    assert 'min-height: 88px' in text
    assert 'height:13px' in text
    assert 'padding:8px 11px' in text
    assert 'min-height: 306px' not in text
