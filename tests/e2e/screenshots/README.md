# Screenshot evidence workflow

The capture runner starts the current Streamlit app against a newly initialized MySQL instance bound to localhost. It seeds synthetic accounts and sends recovery emails to a temporary local TLS mail catcher. The fixture and its credentials are discarded on exit.

Use a Python environment with the project dependencies, Node with Playwright, Chrome or Playwright Chromium, and the native MySQL client and server binaries. The document Python environment needs python-docx, Pillow, pypdf, pdfplumber, and pypdfium2. Word verification uses headless LibreOffice.

```sh
GW_E2E_CHROME="/path/to/Chrome" GW_DOC_PYTHON="/path/to/document-python" \
    python tests/e2e/screenshots/run.py "/path/to/Screenshot_Capture_Checklist.md" \
    --mysql-bin /path/to/mysql/bin
```

Use `--modules` to select one or more of `authentication dashboards users configuration guidelines staff tags reports search desktop`. Use `--force SS-042` to replace a specific capture. Other completed tasks are skipped when their PNG checksums match the manifest. A batch may replay steps needed to reach its first unfinished screenshot. If the application fingerprint changes, the next run starts a new set of task states. Archive previous evidence before running against a different source snapshot.

For desktop evidence, build the package from the same checkout with `desktop_packager/build_portable.py` and pass the resulting macOS app with `--desktop-app`. The desktop launcher uses its standard localhost port and an isolated user profile. The automation aborts that batch if the port is already in use.

Run assembly after capture, passing the original Word document and an independent destination. The script updates the static contents table from the rendered chapter starts.

```sh
/path/to/document-python tests/e2e/screenshots/assemble.py \
    "/path/to/Screenshot_Ready.docx" documentation/screenshots \
    documentation/Goodwill_Pricing_Project_Documentation.docx \
    --review-pdf /tmp/review-goodwill.pdf

/path/to/document-python tests/e2e/screenshots/report.py \
    documentation/screenshots documentation/Screenshot_Capture_Report.md
```
