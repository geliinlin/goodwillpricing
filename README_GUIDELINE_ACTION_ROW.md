# Goodwill Pricing — Guideline Save / Cancel button layout

This update affects only the Guidelines editor; it does not change SQL migrations or the database.

- The Guideline status selector stays above the action buttons.
- Save Guideline is at the bottom LEFT and Cancel at the bottom RIGHT on the same row.
- Both buttons are 44px high with matched border-radius and font sizing.
- Save retains its primary navy styling; Cancel is secondary.
- The saved/pending status warning remains visible as before.
- Save still uses the existing `save_guideline` service and snapshot checks; Cancel exits without saving.

## Install on macOS

Close the running Streamlit application or stop it with Ctrl+C, then from the project root:

```bash
cd /Users/jackmbp/Documents/coding/python/goodwillpricing
unzip -o "$HOME/Downloads/GoodwillPricing_Guideline_Save_Cancel_Row_2026-11-30.zip" -d .
python -m unittest discover -s tests -v
python -m streamlit run app.py
```

This ZIP replaces just four files: the Guidelines page, its CSS and two regression test files. No secrets, DB contents or build products are included.

## Verification

454 offline unit tests passed (0 failures, 0 errors) in an isolated environment with mocked Streamlit, MySQL, and password-library interfaces. The real-browser visual rendering and live database saving were not tested here.
