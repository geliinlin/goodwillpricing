# Goodwill Pricing — Six UI refinements (Nov 24, 2026)

This patch is based on the uploaded `goodwillpricing copy.zip` source, **not** on an older project version. It includes the ten changed/test files only and leaves existing database, migrations, login, packaging and local configuration untouched.

## Changes

1. **Configuration:** Clicking Add resets the previous grid selection; clicking an existing item exits Add mode and loads the proper Edit form without any SQL write.
2. **Filters:** Hides the bulk-clear X in Guidelines/Configuration dropdowns. Individual selections remain removable.
3. **Store Staff Pricing:** Reduces the hero padding, title size, step-circle diameter (30px to 22px) and progress labels to make the flow compact.
4. **User Management:** Shows saved vs pending activation state and an amber 'Unsaved change' reminder. Disables Save when status is unchanged. The database is updated only after Save is clicked.
5. **Admin Guidelines:** Makes the numbered custom sorting controls authoritative by enabling Streamlit column selection, which disables the dataframe's independent header sorting. Row selection/editing remains available.
6. **Staff Dashboard:** Adds missing Browse Guidelines quick-card styling; aligns the three quick access cards' background, border, padding, heights, and button placement.

## Install on Windows (PowerShell)

Close the Goodwill app / Streamlit server first. Run from the project directory:

```powershell
cd C:\Users\jack\PycharmProjects\goodwillpricing
Expand-Archive -LiteralPath "$env:USERPROFILE\Downloads\GoodwillPricing_UI_Six_Fixes_Patch.zip" -DestinationPath . -Force
python -m unittest discover -s tests -v
```

## Install on Mac (Terminal)

Close the Goodwill app / Streamlit server first. Then:

```bash
cd /Users/jackmbp/Documents/coding/python/goodwillpricing
unzip -o "$HOME/Downloads/GoodwillPricing_UI_Six_Fixes_Patch.zip" -d .
python -m unittest discover -s tests -v
```

After verifying the UI on the machine where you develop, stage the ten changed files explicitly and commit/push; on the other computer run `git pull --ff-only origin main` **before** modifying files there. Do not independently overwrite modified files on both computers without first syncing.

## Testing

- Python syntax: passed for all changed Python files.
- 88 offline unit/UI-mock tests: passed. This includes explicit tests for Configuration Add → Edit and pending account status changes.
- Browser rendering, actual MySQL, and packaged `.app` / `.exe` builds: **not tested in this environment**. Check them locally after installing.

## Security

The source ZIP you uploaded included a `.streamlit/secrets.toml` file. This patch intentionally excludes credentials. Do not put a real secrets.toml in Git or distribute it to team members. If the original ZIP was shared outside your trusted environment, review/rotate its credentials.
