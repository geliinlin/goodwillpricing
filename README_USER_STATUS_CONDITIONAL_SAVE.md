# Goodwill Pricing — User Management status action update

## What changed

- Removed the Saved status / Pending changes notice under Account status.
- The small, dark-blue **Save status** button appears **only** when the selected Active / Inactive value differs from the saved value.
- When the value matches the saved status (including switching back without saving), the Save button disappears.
- Save remains in the same horizontal row, on the right; after a successful database update the page reruns and the button disappears.
- This does **not** change the Guideline editor, underlying database schema or permissions.

## Updated files

- `users_page.py`
- `styles/users.css`
- `tests/test_status_save_row.py`
- `tests/test_ui_refinements.py`
- `tests/test_brand_tier_scoping.py`

## macOS installation

Close the running Streamlit app or ensure it reloads after replacing the files. From the project root:

```bash
cd /Users/jackmbp/Documents/coding/python/goodwillpricing
unzip -o "$HOME/Downloads/GoodwillPricing_User_Status_Conditional_Save_2026-11-30.zip" -d .
python -m unittest discover -s tests -v
python -m streamlit run app.py
```

## Validation

453 offline tests passed, no failures (including changed/no-change/save-click scenarios). Live browser and MySQL testing have not been run here.
