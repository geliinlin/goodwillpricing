# Goodwill Pricing — Compact Staff Action + Item Type Reset (2026-11-30)

Incremental patch **on top of** `GoodwillPricing_Four_Refinements_2026-11-30.zip` and migration 009 (Brand Tier belongs to Item Type). Replace the listed source files in the Goodwill project root; do not put them into `desktop_packager` or `.desktop_build`.

## Changes

1. Store Staff Dashboard: remove `PRIMARY ACTION`, `Start New Pricing`, and the long description. Preserve the four-step process indicator and clickable `Start Pricing →` button on one compact card.
2. Price an Item: on *every change* of Item Type, invalidate Category, Brand Tier and Condition widgets and previous pricing search/draft. Newly rendered dependent selectors have fresh keys and show Streamlit's native `Choose an option` state. Changing back to an earlier Item Type does **not** restore old choices.
3. Category and Brand Tier selectable options are restricted to database rows whose `Item_Type_Id` equals the selected Item Type. No synthetic `Select...` options are used. Condition is cleared on Item Type changes but remains a global list as designed.

## macOS installation

Stop Streamlit before applying. Commit or back up local edits if needed, then:

```bash
cd /Users/jackmbp/Documents/coding/python/goodwillpricing
unzip -o "$HOME/Downloads/GoodwillPricing_Hero_Type_Reset_2026-11-30.zip" -d .
source .venv/bin/activate
python -m unittest discover -s tests -v
python -m streamlit run app.py
```

## Verify in the browser

- On the Store Staff dashboard, only the four workflow labels/steps and Start Pricing button remain inside the compact primary card.
- Price an item: select Clothing, Category and Brand Tier, plus Condition; change Item Type to Books & Media. Verify all three now show **Choose an option**. The lists for Category and Brand Tier contain only options associated with Books & Media.
- Change back to Clothing; all three should still be blank until selected again.
- Search Guidelines should require valid Item Type, Category, Brand Tier and Condition; previous pricing matches must not persist across Item Type changes.

## Notes

- No SQL/database changes are included. **Migration 009 must already have been run**, otherwise type-scoped Brand Tier lookups cannot work.
- This patch is intended to apply to the exact four-refinements source from this conversation; if your code has additional local edits, review the file diff before overwriting.
- Unit tests are offline; live Streamlit and MySQL browser verification must be done on your Mac.
- Do not upload `.streamlit/secrets.toml`, credentials, `.venv` or generated `.desktop_build` to GitHub.
