# Goodwill Pricing Management System

A role-based pricing decision support system built with **Python, Streamlit, and MySQL**. Corporate administrators manage pricing guidelines and configuration; store staff locate matching guidelines, set final prices, and generate printable item tags. The repository also includes role-specific dashboards, pricing history and reporting, account administration, database migrations, and desktop packaging for macOS and Windows.

> **Source repository:** [geliinlin/goodwillpricing](https://github.com/geliinlin/goodwillpricing)  
> **Desktop distribution:** Build separately on macOS (`.app`) and Windows (`.exe`). The source code and packaging scripts are shared, but operating-system-specific binaries are not interchangeable.

## Contents

1. [Project structure](#project-structure)
2. [Prerequisites](#prerequisites)
3. [Install and run the source application](#install-and-run-the-source-application)
4. [Database schema and migrations](#database-schema-and-migrations)
5. [Prepare shared, non-secret desktop defaults](#prepare-shared-non-secret-desktop-defaults)
6. [Build the macOS application](#build-the-macos-application)
7. [Build the Windows application](#build-the-windows-application)
8. [First run and distribution](#first-run-and-distribution)
9. [Testing and troubleshooting](#testing-and-troubleshooting)
10. [Git workflow and security](#git-workflow-and-security)

## Project structure

Run commands from the directory containing `app.py`. Streamlit runs that file directly. Application modules use the `goodwill` package, so the page renderers live outside Streamlit's root-level `pages/` auto-discovery directory.

| Path | Contents |
| --- | --- |
| `app.py` | Streamlit configuration, login, recovery screens and authenticated session refresh |
| `goodwill/ui/` | Navigation, page rendering, tables and stylesheet loading |
| `goodwill/ui/search_history.py` | Shared recent-search dropdowns; up to eight confirmed searches per field and authenticated user, in Streamlit session state only |
| `goodwill/services/` | Authentication, account management, master data, guideline and pricing workflows. Writes and their transactions stay together here. |
| `goodwill/data/` | Dashboard, history, receipt and report queries |
| `goodwill/core/` | Database connections, SMTP delivery and the application resource root |
| `styles/`, `.streamlit/` | Nine shared CSS files, Streamlit theme and configuration examples |
| `migrations/` | Versioned MySQL/MariaDB SQL, including the read-only preflight |
| `scripts/` | Command-line maintenance tools and focused offline test runners. Invoke as `python -m scripts.<module>`. |
| `tests/`, `tests/e2e/` | Discoverable offline tests and separate disposable-database, browser and release checks |
| `desktop_packager/` | Desktop launcher, native PyInstaller driver, team-profile utility and the two distributable templates |
| `install_update.py`, `update_user_management_metrics.py` | Historical source patch tools. The category update checks paths and hashes and requires a matching project layout. |
| `.desktop_build/` | Generated staging, PyInstaller cache and distribution output |

### Module moves

The following modules formerly lived beside `app.py`. Each keeps its filename in the destination directory shown, except for the separately identified legacy test.

| Former root file(s) | Current directory | Responsibility |
| --- | --- | --- |
| `database.py`, `email_delivery.py` | `goodwill/core/` | MySQL settings and connection factory, outbound account email |
| `auth.py`, `password_recovery.py`, `users_service.py` | `goodwill/services/` | Login and session checks, recovery tokens and password changes, user administration |
| `configuration_service.py`, `guidelines.py`, `staff_guidelines_service.py` | `goodwill/services/` | Master-data writes and audits, guideline versioning, staff reference lookups |
| `item_search.py`, `pricing_decision.py` | `goodwill/services/` | Attribute lookup and matching, transactional price submission, receipt and barcode/PDF generation |
| `dashboard_data.py`, `reports_data.py` | `goodwill/data/` | Role-scoped dashboards and history, reprint receipts, report aggregates |
| `dashboard_router.py`, `dashboard_page.py` | `goodwill/ui/` | Role-based routing, navigation, dashboards, history and tag reprint |
| `users_page.py`, `configuration_page.py`, `reports_page.py` | `goodwill/ui/` | Account and master-data screens, report filters, charts and PDF export |
| `guideline_page.py`, `staff_guidelines_page.py`, `guideline_table.py` | `goodwill/ui/` | Administrator editor, staff reference screen, table filtering and sorting |
| `item_search_page.py`, `style_loader.py` | `goodwill/ui/` | Staff pricing screens and shared CSS loading |
| `tests_dashboard_data.py` | `tests/` | Now named `test_dashboard_data_legacy.py` and included in normal discovery |

`goodwill/core/paths.py` resolves CSS and relative CA paths from the checkout or the frozen `goodwill_app/` payload. Absolute CA paths remain machine-specific. Application imports now use qualified names such as `from goodwill.services.auth import authenticate`.

### Business call chains

| Workflow | From entry point to result |
| --- | --- |
| Login and permissions | `app.py` calls `auth.authenticate` at login and `auth.get_active_user` on authenticated reruns. The router selects the permitted page using the verified role and management access flag. |
| Accounts and recovery | `users_page` calls `users_service` for account, branch, status and access changes. Account creation commits before the invitation goes through `password_recovery` and `email_delivery`. Recovery links return to `app.py`, where a successful reset consumes the token. |
| Configuration and guidelines | `configuration_page` calls `configuration_service` to validate and audit master-data changes. `guideline_page` uses `guideline_table` for presentation and `guidelines` for active/versioned records. `staff_guidelines_page` reads the staff catalog through `staff_guidelines_service`. |
| Pricing and tags | `item_search_page` loads the matching guideline through `item_search`. On submit, `pricing_decision.save_pricing_decision` rechecks staff, branch, guideline and override under the existing transaction, inserts the item and decision, and returns the receipt. The page renders the barcode preview and printable tag from that receipt. |
| Dashboards, history and reports | `dashboard_page` reads scoped metrics and history through `dashboard_data`. Reprint fetches the stored receipt and uses the pricing label generator. `reports_page` uses `reports_data` for filtered aggregates and builds the PDF from the resulting snapshot. |

### Recent search suggestions

The text-search boxes in User Management, the five Configuration sections, Administrator / Staff Pricing History, Store Staff Guidelines and Attribute Descriptions include a compact **Recent** dropdown next to the search field. Confirm a typed query (Enter or leave the input) to add it to that field’s eight most recent searches. Choose a saved item to fill the existing search field, or select **Clear history** to empty only that field’s suggestions. The original page filters and database queries are unchanged.

The Reprint Tag lookup has the same dropdown, but **only successfully found Tag IDs** are remembered. Search history is kept in the current Streamlit session, isolated by authenticated user and field, and cleared on logout/account switch. It is **not** stored in MySQL or retained across a new session. Login identifiers, passwords and account-recovery inputs do not use search history.

## Prerequisites

- **macOS** or **Windows** for native desktop packaging (build on the target operating system).
- Python **3.11 or later** (the packaging scripts use the standard-library `tomllib` module). Use a supported Python version compatible with the project's dependencies.
- A Python virtual environment and the packages in `requirements.txt`.
- PyInstaller for desktop builds (installed separately).
- Access to the project's existing MySQL database. For the school MySQL server, connect the **CMU VPN** before testing a connection. Network, account, and TLS/CA-certificate requirements depend on the database server.
- MySQL Workbench or an equivalent client for authorized schema setup, backup, and migrations.

## Install and run the source application

### macOS (Terminal or PyCharm Terminal)

```bash
# If not already cloned:
git clone https://github.com/geliinlin/goodwillpricing.git
cd goodwillpricing

# Create a local environment only on first setup.
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt

# Configure local DB access before logging in.
python -m streamlit run app.py
```

If you already have the project under another path, run the remaining commands from **that project's root directory**; do not clone a second copy unnecessarily.

### Windows (PowerShell or PyCharm Terminal)

```powershell
# If not already cloned:
git clone https://github.com/geliinlin/goodwillpricing.git
cd goodwillpricing

# First setup only:
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt

# Configure local DB access before logging in.
python -m streamlit run app.py
```

If PowerShell blocks activation, configure the project's `.venv` interpreter in PyCharm or use `.\.venv\Scripts\python.exe` directly. **Do not share or commit `.venv/`** between computers.

### Local MySQL configuration for source runs

Create `.streamlit/secrets.toml` **on your own computer**. The following uses placeholders; enter credentials only in your local ignored file:

```toml
[mysql]
host = "YOUR_AUTHORIZED_DB_HOST"
port = 3306
user = "YOUR_DB_USERNAME"
password = "YOUR_DB_PASSWORD"
database = "YOUR_GOODWILL_SCHEMA"
# ssl_ca = "/absolute/path/to/trusted-ca.pem"  # Only if required

[app]
base_url = "http://127.0.0.1:8501"
```

This project also supports a complete set of `MYSQL_*` environment variables in cloud deployments. Do not combine partial cloud values with local secrets. `goodwill/core/database.py` chooses one complete configuration source.

**Application credentials** (Store Staff or Administrator login) and **MySQL credentials** are different. Each teammate needs appropriately authorized database access to use the desktop app against a shared server.

## Database schema and migrations

Start from the team's approved initial MySQL schema. **Before applying SQL changes, back up the entire target schema**, verify the selected schema in MySQL Workbench, and pause writes from running app instances. Some migrations contain DDL statements that commit implicitly.

Apply any outstanding numbered migrations **in order** (do not re-run an already applied migration unnecessarily):

| Migration | Purpose |
| --- | --- |
| `001`–`003` | User/access, account recovery, and master data changes |
| `004_preflight_read_only.sql` | Read-only check **before** the category/Item Type migration |
| `004`–`006` | Category / Item Type alignment, seed data, and descriptions |
| `007_add_decision_branch.sql` | Record the assigned branch at the time of a new pricing decision |
| `008_align_g3_staff_role.sql` | Align the original G3 staff role with the application |
| `009_brand_tier_item_type.sql` | **Required for current code:** scope Brand Tiers to their Item Type; remap historical references as specified in the migration |
| `010_backfill_legacy_decision_branches.sql` | **Optional, opt-in:** infer missing historical branch IDs from each staff member's **current** branch; retains an audit table |

**Migration 009 is required before running code that expects `BRAND.Item_Type_Id`.** Execute the full script in MySQL Workbench with delimiter support and verify that the final Item Type / Brand Tier mismatch checks return zero. This migration changes schema constraints and historical Brand ID references; test against a copied schema first.

**Migration 010 is not a prerequisite for packaging.** It intentionally starts with `@gw_enable_legacy_branch_backfill = 0` and raises an error if the backfill has not been enabled. Use it only after reviewing its read-only preview, backing up the schema, and explicitly accepting that the staff member's present branch may **not** be the branch where an old transaction occurred. Preserve `GW_LEGACY_BRANCH_BACKFILL_AUDIT` if used. Run a shared-database migration only **once**, not separately on Mac and Windows.

## Prepare shared, non-secret desktop defaults

Desktop users can enter their personal database username and password using the **first-run local browser wizard**. Before building, configure the non-secret default **host, port, and schema** that the wizard should prefill:

```bash
# macOS / Windows, from repository root (Python interpreter activated):
python desktop_packager/prepare_team_profile.py --show
```

To use the authorized school database connection details from your **existing local** secrets without copying credentials:

```bash
python desktop_packager/prepare_team_profile.py --from-local
```

The script displays only the host, port, and schema, and asks you to confirm that they are for the school VPN database. Alternatively:

```bash
python desktop_packager/prepare_team_profile.py \
  --host YOUR_SCHOOL_DB_HOST \
  --port 3306 \
  --database YOUR_GOODWILL_SCHEMA
```

The last example uses Bash line continuations; on PowerShell, put that command on one line. The result is `desktop_packager/template/team_profile.toml`. It must contain only `[mysql]` `host`, `port`, and `database`, plus `[app]` `base_url`. **Do not put usernames, passwords, SMTP tokens, or private keys in the team profile.** The build script rejects unexpected credential fields.

## Build the macOS application

Build on a Mac with the **latest tested source** and the correct Python virtual environment.

```bash
cd /path/to/goodwillpricing
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m pip install pyinstaller

# Check Python/Streamlit and inspect staged files first.
python -c "import streamlit; print('Streamlit', streamlit.__version__)"
python desktop_packager/build_portable.py --inspect-only

# Create a clean local macOS build.
python desktop_packager/build_portable.py
```

**Output:**

```text
.desktop_build/dist/GoodwillPricing.app
```

Run and test the application:

```bash
open .desktop_build/dist/GoodwillPricing.app
```

Make a distributable ZIP preserving the macOS app bundle:

```bash
ditto -c -k --keepParent \
  .desktop_build/dist/GoodwillPricing.app \
  "$HOME/Desktop/GoodwillPricing-mac.zip"
```

You can send this ZIP to Mac users through an authorized distribution channel. Recipients should extract the `.app` before launching. An unsigned/not-notarized app can trigger macOS security warnings; recipients should proceed only if they trust the source and their organization's policies permit it.

## Build the Windows application

Build **on Windows**, using the same GitHub repository but a **separate Windows `.venv`**. Mac-built binaries do not work on Windows.

```powershell
cd C:\path\to\goodwillpricing
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install pyinstaller

python -c "import streamlit; print('Streamlit', streamlit.__version__)"
python desktop_packager/build_portable.py --inspect-only
python desktop_packager/build_portable.py
```

**Output:**

```text
.desktop_build\dist\GoodwillPricing\GoodwillPricing.exe
```

This is a **PyInstaller one-directory (`--onedir`) build**, not necessarily a standalone single-file EXE. **Distribute the entire `GoodwillPricing` folder**, including its dependency files. To run:

```powershell
& ".\.desktop_build\dist\GoodwillPricing\GoodwillPricing.exe"
```

To make a Windows distribution ZIP:

```powershell
Compress-Archive `
  -Path ".desktop_build\dist\GoodwillPricing" `
  -DestinationPath "$env:USERPROFILE\Desktop\GoodwillPricing-Windows.zip" `
  -Force
```

Recipients extract the **whole folder** and launch `GoodwillPricing.exe` inside it. Windows SmartScreen or organization security software may warn about an unsigned program; users should only run trusted builds.

### Clean rebuilds

The build driver already passes `--clean` to PyInstaller and recreates its staged application files. You do **not** need to delete `.desktop_build/` for every development build. If dependencies change, a build is corrupted, or you are preparing a release, close the running desktop app first and remove generated output/cache only:

**macOS:**

```bash
rm -rf .desktop_build/dist .desktop_build/pyinstaller_work
python desktop_packager/build_portable.py --inspect-only
python desktop_packager/build_portable.py
```

**Windows PowerShell:**

```powershell
Remove-Item -Recurse -Force ".desktop_build\dist", ".desktop_build\pyinstaller_work" -ErrorAction SilentlyContinue
python desktop_packager/build_portable.py --inspect-only
python desktop_packager/build_portable.py
```

Never delete `desktop_packager/` (source code) or `.streamlit/secrets.toml` (your private local configuration) as part of build cleanup.

## First run and distribution

1. Confirm that the recipient can access the authorized MySQL server; connect CMU VPN if the server requires it.
2. Open the Mac `.app` or Windows `.exe`. On a first run, the launcher opens a **local-only** setup page in the default browser.
3. The wizard prefills non-secret team host/port/database values. The user enters their **own** MySQL username/password, and a CA-certificate path if required.
4. Use **Test VPN / Database Connection** as appropriate, then save the settings. The program stores credentials **on that user's computer**, not in the shared build.
5. Goodwill starts its local Streamlit page at <http://127.0.0.1:8501>. The user then logs in with their separate Goodwill account.

To exercise the same desktop launcher from a checkout, run `python desktop_packager/launcher.py` from the activated source environment. It uses the repository's application code and theme, the templates in `desktop_packager/template/`, and the desktop user's local settings.

Per-machine desktop configuration locations:

| OS | Local configuration | Runtime log |
| --- | --- | --- |
| macOS | `~/Library/Application Support/GoodwillPricing/.streamlit/secrets.toml` | `~/Library/Application Support/GoodwillPricing/goodwill_runtime.log` |
| Windows | `%APPDATA%\GoodwillPricing\.streamlit\secrets.toml` | `%APPDATA%\GoodwillPricing\goodwill_runtime.log` |

The setup wizard appears for first-time or invalid configuration. Existing valid settings are retained; rebuilding the app does **not** automatically overwrite them. The launcher also recognizes `--setup` / `--configure` when invoked with those arguments. If a database password or CA path changes, update the machine's local configuration securely and restart the app.

No database server or records are included in the `.app` / `.exe`. The application still requires network access to the MySQL server. Email/password-recovery features may require separate SMTP settings; do not embed a personal email app password in a distributable binary.

## Testing and troubleshooting

Run the offline suite in an environment with the project requirements installed. Discovery includes the original standalone dashboard cases. The database and email tests use fixtures.

```bash
python -m unittest discover -s tests -v
python -m scripts.run_item_search_tests
python -m scripts.run_pricing_workflow_tests
python -m compileall -q app.py goodwill scripts desktop_packager tests
python desktop_packager/build_portable.py --inspect-only
```

The two `scripts.run_*` commands are subsets of discovery. For the isolated native macOS build check, also install PyInstaller and run `python tests/e2e/check_mac_build.py`. It creates a temporary build, compares the bundled application files and templates, checks for a synthetic credential canary, and records the signature verification result.

For live validation, the harnesses under `tests/e2e/` create disposable fixtures. `python tests/e2e/run_mariadb.py` requires a working Docker daemon and the MariaDB test image. `python tests/e2e/run_browser.py` additionally requires Node, Playwright and a browser. The fixture migration list currently ends at 008. Workflows using Item Type–scoped Brands require 009 on the disposable schema. Keep integration evidence separate from offline unit results.

On each target OS, launch the native build on a test machine, complete first-time setup with a disposable database, relaunch with the same settings, and exercise administrator edits, staff pricing, tag PDF/barcode, history, reprint and report export.

| Symptom | What to check |
| --- | --- |
| `Login failed due to a database/configuration error` | VPN/network access, host/port/schema, MySQL credentials, certificate path, and runtime traceback. The source-run and desktop-app secrets files live in **different places**. |
| Local port `8501` already in use | Close an existing Goodwill/Streamlit instance before launching another. |
| Desktop app immediately closes | Inspect `goodwill_runtime.log` in the OS-specific configuration directory above. |
| `SyntaxError` in `streamlit/...` during packaging | Check whether a bulk IDE search/replace accidentally modified `.venv/` or `.desktop_build/`. Restore the affected dependency from pip and rebuild. **Do not edit Streamlit's installed library files.** |
| `--inspect-only` rejects team settings | Remove credential fields from `team_profile.toml`; use only the documented public/non-secret fields. |
| Missing `BRAND.Item_Type_Id` or invalid Brand Tier filtering | Confirm migration 009 was completed successfully on the **correct schema**. |
| Historical Staff Pricing Activity branch is missing | Migration 007 did not infer old branch snapshots. Optional migration 010 is an **audited inference**, not guaranteed historical truth. |
| EXE works on developer's machine but not teammate's | Verify the **entire** `GoodwillPricing` output folder was copied, not just its EXE; check VPN, configuration, antivirus, and runtime logs. |

## Git workflow and security

Keep **one source repository** for Mac and Windows, but build native packages **locally on each OS**:

```bash
# Before starting work on the other machine:
git pull --ff-only origin main

# After testing and reviewing changes:
git status -sb
git add README.md            # or explicitly stage reviewed source files
git commit -m "Update project documentation and packaging guide"
git push origin main
```

Do **not** commit `.venv/`, `.desktop_build/`, `test-results/`, `.streamlit/secrets.toml`, `.env`, database exports, private keys, or one-off backup scripts. Check `git diff --cached --name-status` and `git diff --cached --check` before committing. `.gitignore` helps for Git commands but does **not** prevent a manual upload of credentials through the GitHub website.

**Important:** The repository holds the source and build tools; GitHub does not automatically host a running Streamlit/MySQL application or build Windows binaries on a Mac. Back up your data independently and follow your institution's access-control requirements.
