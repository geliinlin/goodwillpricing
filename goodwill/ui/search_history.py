"""Per-user, per-field, session-only recent-search suggestions.

The history appears inside the same editable Streamlit selectbox as the search
input. The field accepts both saved queries and new text (press Enter to apply).
Search terms are stored only on committed changes; explicit lookup flows may
record only successful results. No browser scripts or database changes.
"""
from __future__ import annotations

from collections.abc import MutableMapping
from typing import Any

import streamlit as st

MAX_RECENT_SEARCHES = 8
_HISTORY_PREFIX = 'gw_recent_search__'
_PREVIOUS_PREFIX = 'gw_previous_search__'
_CLEAR_ACTION = '🗑 Clear recent searches'


def _history_key(actor_id: int | str, field_key: str) -> str:
    if not field_key or actor_id is None:
        raise ValueError('A search history needs an authenticated user and widget key.')
    return f'{_HISTORY_PREFIX}{actor_id}__{field_key}'


def recent_searches(state: MutableMapping[str, Any], actor_id: int | str,
                    field_key: str) -> tuple[str, ...]:
    """Read suggestions for exactly one authenticated user and search field."""
    data = state.get(_history_key(actor_id, field_key), ())
    return tuple(data) if isinstance(data, (tuple, list)) else ()


def remember_search(state: MutableMapping[str, Any], actor_id: int | str,
                    field_key: str, term: str | None) -> None:
    """Add a confirmed, nonblank query, deduplicated and newest first."""
    value = str(term or '').strip()
    if not value:
        return
    original = recent_searches(state, actor_id, field_key)
    state[_history_key(actor_id, field_key)] = [
        value, *(other for other in original if other.casefold() != value.casefold())
    ][:MAX_RECENT_SEARCHES]


def clear_search_history(state: MutableMapping[str, Any], actor_id: int | str,
                         field_key: str) -> None:
    """Clear suggestions only; leave the current search and its filters intact."""
    state.pop(_history_key(actor_id, field_key), None)


def clear_all_search_history(state: MutableMapping[str, Any]) -> None:
    """Used when the authenticated account changes; don't leak a prior user's terms."""
    for key in tuple(state):
        if isinstance(key, str) and key.startswith((_HISTORY_PREFIX, _PREVIOUS_PREFIX)):
            state.pop(key, None)


def search_input(label: str, *, key: str, actor_id: int | str,
                 placeholder: str = '', max_chars: int | None = None,
                 record_on_change: bool = True, ui=None) -> str:
    """Single editable dropdown: focus to see history, type to search.

    Streamlit's ``selectbox(accept_new_options=True)`` combines the two old
    controls into one. Selecting a suggestion applies it immediately; custom
    text is applied after Enter. Clear history is an option *within* the
    dropdown, not a second control beside the input.

    Keep the widget key unchanged so existing page-level search and successful
    reprint logic still receive the same string. For Tag ID lookups,
    ``record_on_change=False`` keeps failed lookups out of history.
    """
    api = ui if ui is not None else st
    state = api.session_state
    history = recent_searches(state, actor_id, key)
    previous_key = f'{_PREVIOUS_PREFIX}{actor_id}__{key}'
    # Used to restore the current filter when the user clears *history* only.
    if previous_key not in state:
        state[previous_key] = str(state.get(key) or '')

    def on_committed_change() -> None:
        chosen = state.get(key)
        if chosen == _CLEAR_ACTION:
            clear_search_history(state, actor_id, key)
            state[key] = state.get(previous_key, '') or None
            return

        value = str(chosen or '').strip()
        if max_chars is not None:
            value = value[:max_chars]
        # Normalize the widget's value before the subsequent rerun.
        state[key] = value or None
        state[previous_key] = value
        # Re-selecting a previously successful Tag ID is safe; typing a new
        # Tag ID must still await successful lookup before being remembered.
        known = any(value.casefold() == term.casefold() for term in
                    recent_searches(state, actor_id, key))
        if record_on_change or known:
            remember_search(state, actor_id, key, value)

    options = [*history]
    if options:
        options.append(_CLEAR_ACTION)
    current = api.selectbox(
        label,
        options,
        index=None,
        placeholder=placeholder or 'Search or choose a recent search',
        key=key,
        accept_new_options=True,
        filter_mode='contains',
        on_change=on_committed_change,
        width='stretch',
    )
    # Callback runs before the next script execution; this guard also keeps
    # filtering correct in simple offline widget mocks.
    if current == _CLEAR_ACTION:
        return str(state.get(previous_key, '') or '')
    text = str(current or '')
    return text[:max_chars] if max_chars is not None else text
