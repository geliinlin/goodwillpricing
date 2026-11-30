# Goodwill Pricing – Status/Save Row Alignment

This update makes **Account status** (User Management) and **Guideline status** (Guideline editor) consistent:

- The mutually exclusive Active / Inactive selector stays at the left of one horizontal row.
- The primary dark-blue Save button appears at the **right of the same row**.
- The Saved/Pending/Unsaved notice remains immediately below the row.
- User status saving remains disabled until a change is selected. Guideline saving is enabled when the input is valid, as before, because it may save price/attribute changes even if status is unchanged.
- Database writes, concurrency validation, and access restrictions have not been changed.

## Files

- `users_page.py`
- `guideline_page.py`
- `styles/users.css`
- `styles/guidelines.css`
- `tests/test_status_save_row.py`

## Install on Mac

Stop the Streamlit app, then from the project root:

```sh
unzip -o "$HOME/Downloads/GoodwillPricing_Status_Save_Row_2026-11-30.zip" -d .
python -m unittest discover -s tests -v
python -m streamlit run app.py
```

This package replaces only the files listed above. There are no SQL migrations, passwords, secrets or generated binaries.

## Test verification

Verified with the source's offline test harness (`run_offline_all_tests.py`): 451 tests passed, no failures. This is NOT a live Streamlit browser or MySQL integration test. Verify the layout in your Mac browser after installing.
