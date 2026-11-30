# Goodwill Pricing — User Management summary cards (2026-11-30)

This patch adds two metrics (Store Staff and Administrators) and rearranges the metrics as five consistent, responsive cards.

All values are computed from the existing MySQL directory results returned to the User Management page; no SQL changes are necessary.

## Apply on Mac (safe in-place patch)

1. Close the running Goodwill Streamlit app.
2. Extract this ZIP to the root of the `goodwillpricing` project.
3. With PyCharm Terminal in that root, run `python update_user_management_metrics.py`.
4. Run `python -m unittest discover -s tests -p 'test_user_management_summary_metrics.py' -v`.
5. Restart the app: `python -m streamlit run app.py`.

`users_page.py` and `styles/users.css` are patched in place; the existing 'Save Status' button and other local changes are preserved. Backups are created as `users_page.py.metrics.bak` and `styles/users.css.metrics.bak`. The patch is idempotent.

## Cards and responsive behavior

1. Users in your scope — all accounts.
2. Active accounts — accounts with `User_Is_Active` true.
3. Store Staff — accounts whose `User_Type` is exactly `Store Staff`, regardless of active status.
4. Administrators — accounts whose `User_Type` is exactly `Administrator`, regardless of active status.
5. Users + Configuration access — accounts with `Can_Manage_Users_Config` true (same meaning as the original third card).

All five cards appear in one row on large screens, then wrap to 3, 2, or 1 columns as space gets narrower.

No database migration is required; no passwords, database settings, or build artifacts are included.
