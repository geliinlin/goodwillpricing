# Goodwill Pricing — Four refinements (2026-11-30)

This is an incremental patch **on top of** `GoodwillPricing_Eight_Updates_2026-11-30.zip` (the code where Brand Tier belongs to Item Type). Unzip at the **project root**, not into `desktop_packager` or `.desktop_build`.

## Changes

1. **Store Staff Dashboard:** Primary Action uses a single full-width pale-blue card, with the workflow on the left and the Start Pricing button in a compact right-hand column. No narrow panel with unused right-side space.
2. **Historical branch values:** An optional SQL backfill assigns the employee's **currently recorded** `STORE_STAFF.Branch_Id` to each `PRICING_DECISION.Decision_Branch_Id` that is still `NULL`, when the corresponding current branch exists. Existing non-null branch snapshots are **never changed**. A persistent audit table (`GW_LEGACY_BRANCH_BACKFILL_AUDIT`) records each inferred assignment.
3. **Item Type change:** Price-an-Item clears Category, Brand Tier, **and Condition** when Item Type changes, and discards stale matched pricing drafts. The two explanatory captions under Brand Tier and Condition are removed.
4. **Dropdown placeholders:** Streamlit's native `index=None` with `placeholder="Choose an option"` replaces fake `Select...` options. Applied to Price an Item, its override-reason selectbox, the Guideline editor and Configuration's Item Type editor. Disabled Category/Brand Tier selectors remain empty until an Item Type is selected.

## IMPORTANT: Backfill limitations and procedure

**Backfilled branch IDs are inferred, not verified historical sale locations.** If a staff member transferred from one branch to another, their old decisions will be assigned to their **current** branch as explicitly requested, even though that may be historically wrong. The permanent audit table makes this distinguishable in the database. Consider whether this assumption is acceptable before executing the update. Only records with missing branch IDs and a currently resolvable branch are candidates. Staff with no valid current branch stay unassigned.

The UI patch does **not** execute database writes. Execute the SQL **once on the shared MySQL database**, after stopping Goodwill writers and taking a verified database backup. Do not run separately on Mac and Windows; both clients use the same database.

1. Select the correct schema in MySQL Workbench (e.g. `Fall2026BIS698TueG3s`) and confirm with `SELECT DATABASE();`.
2. Make a verified database backup; consider testing in a cloned schema first.
3. Open `migrations/010_backfill_legacy_decision_branches.sql` in Workbench and run the top read-only `SELECT` previews. Review the number of missing records, candidates, and staff/branch samples.
4. When certain you want the inference, change the line `SET @gw_enable_legacy_branch_backfill = 0;` to `... = 1;`, then execute the **whole script**. The stored procedure guards against unintentional backfill and temporarily disables safe-updates mode only during the update, restoring it afterward.
5. Verify the script's final `remaining_missing_branches` and `total_inferred_branch_snapshots` counts; the former can be nonzero if a missing record has no current staff/branch match. Also inspect the report, which will use the newly saved branch IDs.
6. Do not modify or delete the audit table. It tracks which branches were inferred rather than originally recorded.

### Mac install and test

```bash
cd /Users/jackmbp/Documents/coding/python/goodwillpricing
# Commit/back up local uncommitted modifications first, if any.
unzip -o "$HOME/Downloads/GoodwillPricing_Four_Refinements_2026-11-30.zip" -d .
source .venv/bin/activate
python -m compileall -q dashboard_page.py item_search_page.py configuration_page.py guideline_page.py
python -m unittest discover -s tests -v
python -m streamlit run app.py
```

Check Dashboard Primary Action alignment, Item Type reset of all three dependents, and native placeholders. After SQL 010 is executed, check Staff Pricing Activity: historical decisions with resolvable staff branches should show their **inferred current branch**, while preexisting true branch snapshots remain unchanged.

### Windows install

Extract the same patch into the Git project root on Windows, then run unit tests and Streamlit. If Mac pushes these files to GitHub, prefer `git pull origin main` instead of unzipping the ZIP on Windows again. **Do not run SQL 010 a second time on the same shared schema.**

### Verification status

- 445 offline unit tests passed, 0 failures (dependency-stubbed Python environment).
- All changed Python files compiled.
- No real MySQL/MariaDB backfill, live Streamlit browser test, or macOS/Windows desktop build was executed in this environment. Test the SQL on a backup copy before applying to the team's shared database.
- Patch contains no `.streamlit/secrets.toml`, database credentials, `.venv`, or build/test artifacts.
