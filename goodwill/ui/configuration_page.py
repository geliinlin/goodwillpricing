"""Goodwill master-data Configuration workspace, accessible only to authorized Administrators."""
from __future__ import annotations

from contextlib import nullcontext
from html import escape
from hashlib import sha256
import logging

import pandas as pd
import streamlit as st

from goodwill.services.configuration_service import (
    SPECS, ConfigurationError, create_master_data, load_audit, load_master_data,
    set_master_active, snapshot_for_row, update_master_data,
)
from goodwill.ui.style_loader import load_styles
from goodwill.ui.search_history import search_input
from goodwill.services.users_service import has_management_access, UserManagementPermissionError

LOG = logging.getLogger(__name__)
SINGULAR = {
    'item_types': 'Item Type', 'categories': 'Category', 'brands': 'Brand Tier',
    'conditions': 'Item Condition', 'branches': 'Branch',
}


def _notice(text):
    st.session_state['gw_config_notice'] = text
    st.rerun()


def _report_error(exc):
    if isinstance(exc, (ConfigurationError, UserManagementPermissionError, PermissionError)):
        st.error(str(exc))
    else:
        LOG.exception('Configuration operation failed')
        st.error('Unable to complete the configuration request. Check migration 003 and server logs.')


def _editing_fields(spec, row: dict, prefix: str, item_types: list[dict] | None = None) -> dict:
    values = {spec.name: st.text_input('Name', value=str(row.get(spec.name) or ''),
                                      max_chars=100 if spec.kind == 'branches' else 50,
                                      key=f'{prefix}_name')}
    if spec.kind in ('categories', 'brands'):
        parent_rows = item_types or []
        candidates = [r for r in parent_rows if r.get('Item_Type_Is_Active')]
        current = row.get('Item_Type_Id')
        if current is not None and all(r['Item_Type_Id'] != current for r in candidates):
            candidates = [r for r in parent_rows if r['Item_Type_Id'] == current] + candidates
        ids = [r['Item_Type_Id'] for r in candidates]
        display = {r['Item_Type_Id']: r['Item_Type_Name'] for r in candidates}
        if not ids:
            raise ConfigurationError('No active Item Types exist. Create one first.')
        # New categories/brand tiers begin with the native empty placeholder.
        # None is not a real option, so Streamlit will not draw a clear-X.
        values['Item_Type_Id'] = st.selectbox(
            'Item Type', ids, index=ids.index(current) if current in ids else None,
            placeholder='Choose an option', format_func=display.__getitem__,
            key=f'{prefix}_item_type')
    if spec.kind == 'branches':
        values.update({
            'Branch_Street': st.text_input('Street address', value=str(row.get('Branch_Street') or ''),
                                           key=f'{prefix}_street', max_chars=100),
            'Branch_City': st.text_input('City', value=str(row.get('Branch_City') or ''),
                                         key=f'{prefix}_city', max_chars=50),
            'Branch_State': st.text_input('State (2 letters)', value=str(row.get('Branch_State') or ''),
                                          key=f'{prefix}_state', max_chars=2),
            'Branch_Zip': st.text_input('ZIP code', value=str(row.get('Branch_Zip') or ''),
                                        key=f'{prefix}_zip', max_chars=10),
            'Branch_Description': st.text_area('Description (optional)',
                value=str(row.get('Branch_Description') or ''),
                max_chars=255, key=f'{prefix}_description'),
        })
    else:
        for col in spec.detail:
            values[col] = st.text_area('Description (optional)', value=str(row.get(col) or ''),
                                       max_chars=255, key=f'{prefix}_description')
    return values


def _show_section(user: dict, kind: str, *, filters_column=None) -> None:
    spec = SPECS[kind]
    try:
        rows = load_master_data(user, kind)
    except Exception as exc:
        _report_error(exc)
        return

    parent_rows = []
    if kind in ('categories', 'brands'):
        try:
            parent_rows = load_master_data(user, 'item_types')
        except Exception as exc:
            _report_error(exc)
            return
    all_count = len(rows)
    active_count = sum(bool(r[spec.active]) for r in rows)
    st.markdown(
        f'<div class="gw-config-heading">{escape(spec.label)}'
        f' <span class="gw-config-count">{active_count} active · {all_count - active_count} inactive</span></div>',
        unsafe_allow_html=True,
    )
    st.caption('Changes are audited. Existing IDs and historical references are preserved.')
    # Place filters in the toolbar to the right of Configuration section.
    # A direct _show_section() call (used by legacy tests) retains a standalone
    # filter row; the public router passes the right-hand toolbar column.
    with filters_column if filters_column is not None else nullcontext():
        if kind in ('categories', 'brands'):
            search, type_filter, status = st.columns([2.3, 1.5, .9], gap='small')
        else:
            search, status = st.columns([2.3, .85], gap='small')
        chosen_type = None
        if kind in ('categories', 'brands'):
            with type_filter:
                ids = [r['Item_Type_Id'] for r in parent_rows]
                names = {r['Item_Type_Id']: r['Item_Type_Name'] for r in parent_rows}
                chosen_type = st.selectbox('Item Type', [None, *ids],
                                           format_func=lambda k: 'All Item Types' if k is None else names.get(k, str(k)),
                                           key=f'gw_config_{kind}_type_filter')
        with search:
            query = search_input('Search', key=f'gw_config_find_{kind}',
                                 actor_id=user['user_id'], ui=st,
                                 placeholder=f'Search {spec.label.lower()} by name or ID')
        with status:
            chosen = st.selectbox('Status', ['All', 'Active', 'Inactive'],
                                  key=f'gw_config_status_{kind}')
    needle = query.strip().casefold()
    visible = [r for r in rows if
               (not needle or needle in str(r.get(spec.name, '')).casefold() or
                needle in str(r.get('Item_Type_Name', '')).casefold() or
                needle in str(r.get({'item_types': 'Item_Type_Description',
                                    'categories': 'Category_Description',
                                    'brands': 'Brand_Description',
                                    'conditions': 'Condition_Description',
                                    'branches': 'Branch_Description'}[kind], '')).casefold() or
                needle == str(r[spec.key])) and
               (chosen == 'All' or bool(r[spec.active]) == (chosen == 'Active')) and
               (kind not in ('categories', 'brands') or chosen_type is None or r['Item_Type_Id'] == chosen_type)]

    left, right = st.columns([1.9, 1], gap='medium')
    with left:
        with st.container(key=f'gw_config_directory_{kind}'):
            st.markdown(
                '<div class="gw-config-panel-head">'
                '<span class="gw-config-panel-title">Records</span>'
                f'<span class="gw-config-panel-count">{len(visible)} of {all_count} entries</span>'
                '</div><div class="gw-config-panel-helper">Select a row to edit</div>',
                unsafe_allow_html=True,
            )
            if visible:
                records = []
                for row in visible:
                    entry = {'No.': row[spec.key], 'Name': row[spec.name]}
                    if kind in ('categories', 'brands'):
                        entry['Item Type'] = row.get('Item_Type_Name', '')
                    description_col = {
                        'item_types': 'Item_Type_Description',
                        'categories': 'Category_Description',
                        'brands': 'Brand_Description',
                        'conditions': 'Condition_Description',
                        'branches': 'Branch_Description',
                    }[kind]
                    entry['Description'] = str(row.get(description_col) or '')
                    entry['Status'] = 'Active' if row[spec.active] else 'Inactive'
                    if kind == 'item_types':
                        entry['Categories'] = row.get('category_count', 0)
                    if kind == 'branches':
                        entry.update({'City': row['Branch_City'], 'State': row['Branch_State'],
                                      'Staff': row.get('staff_count', 0)})
                    else:
                        entry.update({'Guidelines': row.get('guideline_count', 0),
                                      'Items': row.get('item_count', 0)})
                    records.append(entry)
                frame = pd.DataFrame(records)
                # Hide an entirely empty description column to give names and
                # usage counts room; no populated field is ever hidden.
                if 'Description' in frame and not frame['Description'].astype(str).str.strip().any():
                    frame = frame.drop(columns=['Description'])
                # A new selection key prevents stale row indices being applied
                # to a different result after filters change.
                # Reset the grid when Add is clicked so even the previously
                # selected row can be clicked again to switch into Edit mode.
                grid_epoch = st.session_state.get(f'gw_config_grid_epoch_{kind}', 0)
                fingerprint = sha256(
                    f"{grid_epoch}:".encode() +
                    ','.join(str(r[spec.key]) for r in visible).encode()
                ).hexdigest()[:12]
                # Consistent column widths keep the directory readable when
                # the view contains several counts or long names.
                column_config = {
                    'No.': st.column_config.NumberColumn('ID', width='small'),
                    'Name': st.column_config.TextColumn('Name', width='medium'),
                    'Status': st.column_config.TextColumn('Status', width='small'),
                }
                for count_column in ('Categories', 'Guidelines', 'Items', 'Staff'):
                    if count_column in frame.columns:
                        column_config[count_column] = st.column_config.NumberColumn(
                            count_column, width='small')
                grid_height = max(440, min(540, 76 + max(8, len(visible)) * 42))
                selection = st.dataframe(frame, width='stretch', hide_index=True,
                                         column_config=column_config,
                                         on_select='rerun', selection_mode='single-row',
                                         key=f'gw_config_grid_{kind}_{fingerprint}',
                                         height=grid_height)
                indices = getattr(getattr(selection, 'selection', None), 'rows', ())
                selected_id = visible[indices[0]][spec.key] if indices and indices[0] < len(visible) else None
            else:
                st.info('No matching master-data entries.')
                selected_id = None

    with right:
        with st.container(key=f'gw_config_editor_{kind}'):
            editor_title, editor_action = st.columns([1.12, 1], gap='small',
                                                       vertical_alignment='center')
            with editor_title:
                st.markdown('<div class="gw-config-editor-title">Master Data Editor</div>',
                            unsafe_allow_html=True)
            with editor_action:
                add_requested = st.button(f'+ Add {SINGULAR[kind]}',
                                          key=f'gw_config_add_{kind}', width='stretch')
            if add_requested:
                st.session_state[f'gw_config_add_mode_{kind}'] = True
                st.session_state[f'gw_config_grid_epoch_{kind}'] = (
                    st.session_state.get(f'gw_config_grid_epoch_{kind}', 0) + 1
                )
                st.rerun()
            # Row selection wins over Add mode, even if another item was
            # being created. This transition does not write to the database.
            if selected_id is not None:
                st.session_state[f'gw_config_add_mode_{kind}'] = False
            add_mode = bool(st.session_state.get(f'gw_config_add_mode_{kind}', False))
            selected = next((r for r in rows if r[spec.key] == selected_id), None)
            if not add_mode and selected is None:
                st.markdown(
                    '<div class="gw-config-empty-state">'
                    '<div class="gw-config-empty-icon" aria-hidden="true">✎</div>'
                    '<div class="gw-config-empty-kicker">No record selected</div>'
                    '<div class="gw-config-empty-title">Choose a row to start editing</div>'
                    '<div class="gw-config-empty-description">Or click Add to create a new master-data entry.</div>'
                    '</div>', unsafe_allow_html=True,
                )
                return
            row = {} if add_mode else selected
            revision = 'new' if add_mode else f'{row[spec.key]}_{snapshot_for_row(kind, row)[:12]}'
            prefix = f'gw_config_{kind}_{revision}'
            st.markdown(f'**{"Add New" if add_mode else "Edit"} {escape(SINGULAR[kind])}**')
            if not add_mode:
                st.caption(f'ID #{row[spec.key]} · {"Active" if row[spec.active] else "Inactive"} · '
                           'Name changes affect historical labels.')
            # GW_SAVE_RULES_20261130: live widgets enable Save as soon as
            # actual field changes occur. st.form would buffer edits and leave
            # an initially-disabled submit button permanently disabled.
            with st.container(key=f'{prefix}_editor_fields'):
                fields = _editing_fields(spec, row, prefix, parent_rows)
                editable_keys = [spec.name, *spec.detail]
                if kind in ('categories', 'brands'):
                    editable_keys.append('Item_Type_Id')
                fields_changed = add_mode or any(
                    str(fields.get(key) if fields.get(key) is not None else '').strip()
                    != str(row.get(key) if row.get(key) is not None else '').strip()
                    for key in editable_keys
                )
                fields_ready = bool(str(fields.get(spec.name) or '').strip())
                if kind in ('categories', 'brands'):
                    fields_ready = fields_ready and fields.get('Item_Type_Id') is not None
                if kind == 'branches':
                    fields_ready = fields_ready and all(
                        str(fields.get(key) or '').strip() for key in
                        ('Branch_Street', 'Branch_City', 'Branch_State', 'Branch_Zip')
                    )
                submit_disabled = not fields_ready or not fields_changed
                submit = st.button('Create' if add_mode else 'Save Changes',
                                   type='primary', width='stretch',
                                   disabled=submit_disabled,
                                   key=f'{prefix}_save')
            if submit and not submit_disabled:
                try:
                    if add_mode:
                        new_id = create_master_data(user, kind, fields)
                        st.session_state[f'gw_config_add_mode_{kind}'] = False
                        _notice(f'{spec.label} entry #{new_id} created.')
                    else:
                        update_master_data(user, kind, row[spec.key], fields,
                                           snapshot_for_row(kind, row))
                        _notice(f'Entry #{row[spec.key]} updated.')
                except Exception as exc:
                    _report_error(exc)
            if add_mode:
                if st.button('Cancel', key=f'{prefix}_cancel'):
                    st.session_state[f'gw_config_add_mode_{kind}'] = False
                    st.rerun()
            else:
                current_active = bool(row[spec.active])
                label = 'Deactivate entry' if current_active else 'Reactivate entry'
                with st.expander('Status management · preserve history'):
                    st.warning('Historical Items and Guidelines remain unchanged. '
                               'A value used by active guidelines cannot be deactivated. '
                               'A branch with assigned staff cannot be deactivated.')
                    confirmed = st.checkbox(f'Confirm {label.lower()}',
                                            key=f'{prefix}_confirm_status')
                    if st.button(label, disabled=not confirmed,
                                 key=f'{prefix}_toggle_status'):
                        try:
                            set_master_active(user, kind, row[spec.key],
                                              not current_active, snapshot_for_row(kind, row))
                            _notice(f'Entry #{row[spec.key]} status updated.')
                        except Exception as exc:
                            _report_error(exc)


def show_configuration(user: dict) -> None:
    """Router entrypoint; server queries recheck role and privilege every time."""
    if not has_management_access(user):
        st.error('Access denied: Configuration is for authorized Administrators only.')
        return
    load_styles('configuration.css')
    st.markdown('<div class="gw-config-eyebrow">CORPORATE ADMIN · MASTER DATA</div>'
                '<div class="gw-config-title">System Configuration</div>'
                '<div class="gw-config-subtitle">Manage product attributes and store branches.</div>',
                unsafe_allow_html=True)
    notice = st.session_state.pop('gw_config_notice', None)
    if notice:
        st.success(notice)
    labels = {spec.label: kind for kind, spec in SPECS.items()}
    # Keep the section tabs and the filters on one horizontal toolbar.
    # The left side accommodates all six section tabs; the right side holds
    # Search + Status (and Item Type where applicable).
    section_col, filter_col = st.columns([1.1, 1.2], gap='medium',
                                         vertical_alignment='bottom')
    with section_col:
        choice = st.segmented_control('Configuration section',
                                      options=[*labels, 'Change History'],
                                      default='Item Types', key='gw_config_section')
    if choice in labels:
        _show_section(user, labels[choice], filters_column=filter_col)
    elif choice == 'Change History':
        st.markdown('#### Recent configuration changes')
        try:
            history = load_audit(user)
            if history:
                st.dataframe(pd.DataFrame(history), width='stretch', hide_index=True)
            else:
                st.info('No configuration changes have been recorded yet.')
        except Exception as exc:
            _report_error(exc)
