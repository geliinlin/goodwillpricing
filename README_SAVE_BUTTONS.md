# Goodwill Pricing — Consistent Save Button States (2026-11-30)

This is a **targeted patch**, not a wholesale replacement of existing page source. It preserves recent changes to navigation, dashboard, user statistics and button wording.

## Behavior

| Control | No valid new changes | Valid new changes |
|---|---|---|
| User Management → Save status | Visible, gray, disabled | Navy, enabled |
| User Management → Save management access | Visible, gray, disabled | Navy, enabled |
| Edit User Profile → Save Profile Changes | Visible, gray, disabled | Navy, enabled |
| Guidelines → Save Guideline (existing guideline) | Visible, gray, disabled | Navy, enabled |
| Configuration → Save Changes (existing record) | Visible, gray, disabled | Navy, enabled |
| Create User / new Configuration record / new Guideline | Gray until required input exists | Enabled after required input is provided |

Save actions **never write automatically**. Save must be clicked to persist an actual change. Cancel and the navigation pages are unaffected. `Submit & Generate Tag` is a new transaction rather than editing a saved record, so it retains its existing logic.

**Important:** Streamlit `st.form` buffers input changes and cannot re-enable an initially disabled submit button without a submission. The Configuration editor therefore uses a live `st.container` plus a guarded `st.button` so Save Changes updates as the user edits fields. The same database validation and optimistic-concurrency snapshot remain in effect.

## On Mac

1. Stop the Streamlit app.
2. Download `GoodwillPricing_Save_Disabled_Until_Changed_2026-11-30.zip` to Downloads.
3. In PyCharm Terminal, from the project root:

```bash
cd /Users/jackmbp/Documents/coding/python/goodwillpricing
unzip -o "$HOME/Downloads/GoodwillPricing_Save_Disabled_Until_Changed_2026-11-30.zip" -d .
python apply_save_rules.py
python -m unittest discover -s tests -p 'test_save_changes_disabled.py' -v
python -m streamlit run app.py
```

The script checks all expected source patterns and Python syntax **before** writing any files. If the current version is incompatible, it exits with an error instead of overwriting your files.

## Files changed by the script

- `users_page.py` — status, management access, profile Save and Create User validation
- `guideline_page.py` — draft comparison for all existing guideline attributes, price and status
- `configuration_page.py` — live, change-aware editing for existing master data
- `styles/global.css` — consistent gray disabled-primary appearance
- Three existing UI tests (if present) — updates earlier assertions that expected Save to disappear

Original files receive backups named `*.save-buttons-20261130.bak`, which are not intended for Git. Re-running the script is safe and prints "Already applied".

No database migration, credential changes, or runtime packaging is required.

## Verification

139 related offline regression tests passed after applying this patch to the source snapshot. Browser / live-MySQL integration was not executed in this environment; test in the local Streamlit app before deploying.
