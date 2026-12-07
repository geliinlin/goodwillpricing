"""Offline regression tests for report metrics and direct saved-tag navigation."""
from datetime import datetime
from decimal import Decimal
from unittest.mock import Mock, patch

from _goodwill_test_helpers import FakeStreamlit, ensure_streamlit_importable
ensure_streamlit_importable()
from goodwill.ui import dashboard_page as history, reports_page as reports
from test_reports_page import ADMIN, sample_report

STAFF = {'user_id': 5, 'user_type': 'Store Staff'}
ROW = {'decision_id': 100, 'tag_number': 'MP26-100100',
       'description': 'Jacket', 'category': 'Jackets',
       'branch_name': 'Mount Pleasant', 'decision_time': datetime(2026,12,5,10,2),
       'suggested_price': Decimal('10.99'), 'final_price': Decimal('8.99'),
       'override_reason': 'Visible Wear'}
OPTIONS = {'categories': [], 'branches': [], 'staff': []}


def test_second_report_render_uses_new_snapshot_and_same_pdf_data():
    ui = FakeStreamlit()
    first, second = sample_report(), sample_report()
    second['metrics']['items_priced'] = 6
    second['staff'][0]['items_priced'] = 6
    opts = {'branches': [], 'categories': [], 'item_types': [], 'staff': []}
    with patch.object(reports, 'st', ui), patch.object(reports, 'load_styles'), \
         patch.object(reports, 'get_report_filter_options', return_value=opts), \
         patch.object(reports, 'get_report_snapshot', side_effect=[first, second]) as fetch, \
         patch.object(reports, 'build_reports_pdf', return_value=b'%PDF') as pdf:
        reports.show_admin_reports(ADMIN)
        ui.styles.clear()
        reports.show_admin_reports(ADMIN)
    assert fetch.call_count == 2
    assert pdf.call_args.args[0] is second
    assert '<td class="numeric">6</td>' in ''.join(ui.styles)


def test_history_clicks_exact_tag_and_opens_existing_reprint_route():
    ui = FakeStreamlit(buttons={'gw_history_open_tag_100': True})
    navigate = Mock()
    with patch.object(history, 'st', ui), \
         patch.object(history, 'get_history_filter_options', return_value=OPTIONS), \
         patch.object(history, 'get_filtered_history', return_value=[ROW]):
        history.show_pricing_history(STAFF, navigate)
    navigate.assert_called_once_with('reprint')
    assert ui.session_state['gw_reprint_search'] == ROW['tag_number']
    assert ui.session_state['gw_reprint_tag_input'] == ROW['tag_number']
    buttons = [label for label, _ in ui.button_calls]
    assert buttons.index('Reprint an Existing Tag') < buttons.index('Tag MP26-100100')


def test_manual_reprint_clears_old_selection_and_still_opens_route():
    ui = FakeStreamlit(session={'gw_reprint_search':'old','gw_reprint_tag_input':'old'},
                       buttons={'gw_history_reprint': True})
    navigate = Mock()
    with patch.object(history, 'st', ui), \
         patch.object(history, 'get_history_filter_options', return_value=OPTIONS), \
         patch.object(history, 'get_filtered_history', return_value=[ROW]):
        history.show_pricing_history(STAFF, navigate)
    assert ui.session_state['gw_reprint_search'] == ''
    assert ui.session_state['gw_reprint_tag_input'] is None
    navigate.assert_called_once_with('reprint')


def test_admin_history_keeps_read_only_table():
    ui = FakeStreamlit()
    with patch.object(history, 'st', ui), \
         patch.object(history, 'get_history_filter_options', return_value=OPTIONS), \
         patch.object(history, 'get_filtered_history', return_value=[ROW]):
        history.show_pricing_history(ADMIN, Mock())
    assert not any(label.startswith(('Tag ', 'Reprint an Existing Tag')) for label, _ in ui.button_calls)
    assert 'MP26-100100' in ''.join(ui.markdowns)


def test_direct_tag_revalidates_ownership_before_pdf():
    ui = FakeStreamlit(session={'gw_reprint_search':ROW['tag_number'],
                               'gw_reprint_tag_input':ROW['tag_number']})
    with patch.object(history, 'st', ui), \
         patch.object(history, 'get_reprint_receipt', return_value=None) as lookup:
        history.show_reprint_tag(STAFF, Mock())
    lookup.assert_called_once_with(STAFF, ROW['tag_number'])
    assert ui.warnings and not ui.downloads


def test_staff_activity_counts_and_filtered_override_rate():
    ui = FakeStreamlit()
    row = dict(sample_report()['staff'][0], items_priced=8, override_count=2,
               increase_count=0, decrease_count=2)
    assert reports._staff_counts(row) == (8, 6, 2, 0, 2, .25)
    assert reports._staff_counts(dict(items_priced=0)) == (0, 0, 0, 0, 0, 0.0)
    with patch.object(reports, 'st', ui):
        reports._staff_table([row], False, 500)
    html = ''.join(ui.styles)
    assert 'Avg. Price' not in html
    for label in ['No Override', 'Overrides', 'Price Increased', 'Price Decreased', 'Override Rate']:
        assert label in html
    assert '<td class="numeric">25.0%</td>' in html


def test_staff_activity_pdf_uses_same_counts_not_average_price():
    from unittest.mock import patch
    report = sample_report()
    report['staff'][0].update(items_priced=8, override_count=2, increase_count=0, decrease_count=2)
    with patch.object(reports, '_pdf_table', wraps=reports._pdf_table) as table:
        pdf = reports.build_reports_pdf(report)
    assert pdf.startswith(b'%PDF-')
    activity = table.call_args_list[-1].args[0]
    assert activity[0] == ['Staff', 'Branch', 'Priced', 'No override', 'Overrides', 'Raised', 'Reduced', 'Rate']
    assert activity[1][2:] == ['8', '6', '2', '0', '2', '25.0%']


def test_direct_tag_downloads_original_receipt_without_new_decision():
    receipt = dict(ROW, brand='Name Brand', condition='Good',
                   category='Jackets', branch_name='Mount Pleasant')
    ui = FakeStreamlit(session={'gw_reprint_search': ROW['tag_number'],
                               'gw_reprint_tag_input': ROW['tag_number']})
    with patch.object(history, 'st', ui), \
         patch.object(history, 'get_reprint_receipt', return_value=receipt) as lookup, \
         patch('goodwill.services.pricing_decision.printable_label_pdf', return_value=b'%PDF-old') as pdf:
        history.show_reprint_tag(STAFF, Mock())
    lookup.assert_called_once_with(STAFF, ROW['tag_number'])
    pdf.assert_called_once_with(receipt)
    assert ui.downloads[0][1]['data'] == b'%PDF-old'
    assert ui.downloads[0][1]['file_name'] == 'goodwill_MP26-100100.pdf'
