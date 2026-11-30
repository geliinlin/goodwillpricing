# Goodwill Pricing — Eight updates (2026-11-30)

## What changed

1. Store Staff dashboard: narrower, shorter Start New Pricing panel and steps; tighter Staff Guidelines filters and result listing.
2. Removed the Recent Pricing Activity / Recent Pricing Decisions sections from the Admin and Store Staff dashboards. Dedicated History routes remain.
3. Brand Tiers are now scoped to exactly one Item Type, including validation in Configuration, Guidelines, Staff matching, and the database.
4. Configuration > Brand Tiers requires an Item Type on create/edit, shows the Item Type column, and lets admins filter by Item Type. An existing referenced tier cannot be moved to a different type.
5. Guidelines uses an Active / Inactive segmented choice. The saved value and the unsaved pending choice are shown in contrasting styles; nothing changes in the database until Save Guideline succeeds. The independent Deactivate button is removed.
6. User Management uses the same saved-versus-pending Active / Inactive control, with Save status disabled when there is no change.
7. Admin Reports > Staff Pricing Activity now distinguishes transactions lacking historical branch attribution from missing branch records. It does not infer old store affiliation from a staff member's present store.
8. Guidelines uses its numbered multi-condition sort controls to produce the canonical row order; the native Streamlit grid header is shielded from clicks so it cannot apply a competing client-side sort. Streamlit CSS behavior requires browser verification after upgrades.

## IMPORTANT: Database migration is required BEFORE starting this code

The new code expects `BRAND.Item_Type_Id`. Do **not** start the updated application against an unmigrated database.

1. Stop **all** Goodwill app instances and database writes (Mac, Windows, other team members).
2. Back up the **entire** target MySQL database/schema with MySQL Workbench Data Export or an authenticated `mysqldump`. Verify the backup. Use a test schema first where possible.
3. Check that migrations 001–008 have already been run. Select the intended schema in MySQL Workbench, and execute `migrations/009_brand_tier_item_type.sql` as a complete script with `DELIMITER` support.
4. Verify that the script ends with **0** `Guideline/type mismatches` and **0** `Item/type mismatches`. Confirm that the original four tiers belong to Clothing and that any historical use by another Item Type now uses a separate tier ID.
5. Only then start the updated Python app. Verify editing a tier, creating a guideline, staff price matching, saving a pricing decision, tag reprint, and both dashboards.

**What migration 009 does:** It assigns the original tiers to Clothing. If historical `ITEM` or `PRICING_GUIDELINE` rows used those tiers under other Item Types, it creates corresponding type-scoped Brand Tier records and updates the referencing `Brand_Id` values. It preserves guideline IDs, item IDs, pricing decision IDs, prices, and tag IDs. The migration creates database constraints to reject future Item Type / Brand Tier mismatches. It uses DDL (implicit commits), so a full database backup is essential. Do not run this SQL against a live shared database without testing and coordinating downtime.

### Read-only branch diagnosis

Original migration `007_add_decision_branch.sql` did **not** backfill `Decision_Branch_Id`, so historical decisions without a trustworthy branch snapshot legitimately produce an unknown branch. The Staff Pricing Activity report now displays `Not recorded (legacy)` for these rows instead of the misleading `Unknown`. It must **not** silently substitute the staff member's current branch (they may have changed stores).

```sql
SELECT COUNT(*) AS total_decisions,
       SUM(Decision_Branch_Id IS NULL) AS decisions_without_historical_branch
FROM PRICING_DECISION;
```

If these are new rather than legacy records, investigate `pricing_decision.py` and login branch attribution. The current source writes the branch snapshot for new pricing decisions.

### Mac installation

This is a **source patch**, not a standalone Mac `.app`. Use the correct project root:

```bash
cd /Users/jackmbp/Documents/coding/python/goodwillpricing
# First back up your working changes or commit them on a separate Git branch.
unzip -o "$HOME/Downloads/GoodwillPricing_Eight_Updates_2026-11-30.zip" -d .
# Complete database migration 009 before starting the app.
source .venv/bin/activate
python -m unittest discover -s tests -v
python -m streamlit run app.py
```

If you need to repackage the Mac desktop app after validation:

```bash
python desktop_packager/build_portable.py --inspect-only
python desktop_packager/build_portable.py
```

### Windows installation

Unzip into the same Git project root and perform migration 009 once on the **shared database**, not once per computer. Then run tests and package Windows independently:

```powershell
python -m unittest discover -s tests -v
python desktop_packager/build_portable.py --inspect-only
python desktop_packager/build_portable.py
```

Do not include `.venv`, `.desktop_build`, `test-results`, real `.streamlit/secrets.toml`, `.env`, or database credentials in GitHub.

## Validation and caveats

- All 440 existing and new unit tests passed in an offline dependency-stubbed Python test environment (no MySQL, no actual Streamlit browser renderer).
- All changed Python modules compiled successfully.
- No real MySQL/MariaDB server was available here. Migration 009 and the resulting foreign-key/index behavior **have not been executed** against a database. Test on a backup or staging schema before using real group data.
- Actual browser layout, CSS intercept of the native grid header, and macOS/Windows `.app`/`.exe` packaging still need validation on your computer.
- The patch contains only application source, stylesheet, test files, migration 009 and this README. It contains no database passwords or build artifacts.
