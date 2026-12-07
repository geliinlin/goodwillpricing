# Private instructor desktop build

The normal build still requires first-run database configuration and contains no private credentials. An explicit `--instructor-config` build embeds an authorized MySQL connection profile for a private course submission only. On a fresh computer the launcher tests that connection, saves the settings locally and opens the Goodwill sign-in page without manual database setup. Goodwill application authentication and role-based permissions are unchanged.

## Security

The embedded database password is recoverable from the desktop application. A private build is **not suitable for public GitHub releases**. Use only an account explicitly authorized for this purpose with least-privilege access to the designated testing schema, not a root account or personal university login. Obtain institutional authorization before distributing credentials. A direct-MySQL client account can access the database independently of the application's UI permissions. Use sample/test data, restrict network access, and revoke or rotate the account after grading. Never distribute a private build publicly. The normal build remains available when shared credentials are not allowed.

## Create the private profile on the build machine

Use `python desktop_packager/prepare_team_profile.py --show` to review the public host, port and schema defaults. Confirm they point to the intended shared database rather than a local reconstruction. Create a file **outside the repository**, for example `~/.goodwill-instructor.toml` on macOS or `$HOME\.goodwill-instructor.toml` on Windows. Keep it readable only by the authorized build user. Use your authorized account information instead of the placeholders:

```toml
[mysql]
host = "REPLACE_SHARED_DATABASE_HOST"
port = 3306
user = "REPLACE_AUTHORIZED_TEST_ACCOUNT"
password = "REPLACE_AUTHORIZED_TEST_PASSWORD"
database = "REPLACE_SHARED_GOODWILL_SCHEMA"
# ssl_ca = "/absolute/path/to/public-ca.pem"  # if required by the server
```

The private profile accepts only these MySQL fields. No SMTP credentials, application passwords or private keys may be included. If a CA is provided, it is copied into the private bundle and certificate/identity verification is used; a public PEM CA is required. Localhost, loopback IP addresses, root and placeholder credentials are rejected. The private profile is not automatically read by source runs or standard desktop builds.

## macOS

From the project root, with its virtual environment activated:

```bash
python -m pytest tests/test_instructor_desktop.py -q --tb=short
python desktop_packager/build_portable.py --inspect-only --instructor-config "$HOME/.goodwill-instructor.toml"
python desktop_packager/build_portable.py --instructor-config "$HOME/.goodwill-instructor.toml"
open .desktop_build/instructor/dist/GoodwillPricing.app
```

After actual startup/login checks:

```bash
ditto -c -k --keepParent .desktop_build/instructor/dist/GoodwillPricing.app "$HOME/Desktop/GoodwillPricing-Instructor-mac.zip"
unzip -tq "$HOME/Desktop/GoodwillPricing-Instructor-mac.zip"
```

## Windows (PowerShell)

From the project root, with the Windows virtual environment activated:

```powershell
python -m pytest tests/test_instructor_desktop.py -q --tb=short
python desktop_packager/build_portable.py --inspect-only --instructor-config "$HOME\.goodwill-instructor.toml"
python desktop_packager/build_portable.py --instructor-config "$HOME\.goodwill-instructor.toml"
& ".\.desktop_build\instructor\dist\GoodwillPricing\GoodwillPricing.exe"
```

After actual startup/login checks, distribute the entire directory:

```powershell
Compress-Archive -Path ".desktop_build\instructor\dist\GoodwillPricing" -DestinationPath "$HOME\Desktop\GoodwillPricing-Instructor-Windows.zip" -Force
```

Build on each target OS. Install the project's dependencies and PyInstaller first. Do not use a macOS build as a Windows distribution or claim untested CPU architecture compatibility.

## First use and smoke tests

1. Connect CMU VPN if the designated server requires it.
2. Launch the private application on a fresh machine or isolated test user profile.
3. Verify that the Goodwill sign-in screen appears without the database setup form.
4. Sign in with both an authorized Administrator and Store Staff application account. Check a key report and one pricing operation in a designated test schema, not production records.
5. Restart; verify the saved connection remains usable. If automatic connection fails, verify that a local configuration fallback is offered without displaying the bundled password.

The standard and instructor builds use different local configuration and log directories. Instructor settings are under `~/Library/Application Support/GoodwillPricingInstructor/` (macOS) or `%APPDATA%\GoodwillPricingInstructor\` (Windows). The app settings are in `.streamlit/secrets.toml` within this directory; the runtime log is `goodwill_runtime.log`. Existing valid instructor settings take precedence over the bundled defaults; a failed connection does not silently overwrite them. If the VPN is disconnected, reconnect and reopen the app, or use the local setup wizard. A manual setup is also available via `--setup` or `--configure`.

For a standard build, omit `--instructor-config`. Its output remains `.desktop_build/dist/` and its machine configuration directory remains `GoodwillPricing`.

Private outputs and build caches live under `.desktop_build/instructor/`. Treat this entire directory and the final archive as confidential. The build driver removes the temporary private profile staging directory after PyInstaller returns (including on ordinary build failures). Do not publish the build work/cache directories or the private profile. Use `git status` and inspect staged files before committing.
