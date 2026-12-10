# CardioPath Dashboard
MVP for coordinating cardiology care using fictional data and Medevio's test API. Not a clinical decision tool.

## Run locally
`pip install -r requirements.txt` then `streamlit run app.py`.

## Deploy
Upload the files at the root of a GitHub repository. Deploy `app.py` using Streamlit Community Cloud. Configure Secrets (never commit credentials):
```toml
MEDEVIO_CLINIC_SLUG = "your-test-clinic"
MEDEVIO_API_KEY = "your-secret-key"
APP_PASSWORD = "choose-a-long-random-password"
MEDEVIO_REQUEST_IDS = """
first-request-uuid
second-request-uuid
"""
```
The app opens in Medevio API mode by default. Enter the app password to automatically load the configured requests. Add or refresh request UUIDs via the sidebar. Demo mode is public and does not use real API data. Test data only. Share the app password separately with evaluators. The API key remains on the server. 

## Scope
Dashboard, search and status filter, six-stage visual tracker, dates, notes, PDF upload for the current browser session plus explicit internal Medevio attachment upload (documented three-step flow; not yet tested on the live API), editable patient-message drafts, actual request read and record write with stale-write and visibility checks. Reservations/messages are not submitted automatically. PDF summary export is available using the current form values. When the uploaded Kardi AI PDF is available, all of its original pages are automatically appended to the care summary in order, without resizing; interactive annotations are omitted. If only a filename is recorded, the app clearly indicates that the original file must be uploaded again for a combined PDF. Only the most recently uploaded valid source PDF is retained in session memory, scoped to the mode and request; no automatic retrieval of stored Medevio attachments. Re-upload after a new session. New records use readable step labels and omit empty step details; existing CP0–CP5 records are still supported. Historical snapshots are preserved. All unfinished indicated stages with a past recorded date are flagged as overdue; the dashboard lists all overdue stages by name, without displaying dates. The long-term follow-up date is independent of stage 5 and triggers attention even after all stages are completed. Existing overall control dates are retained as long-term follow-up dates; review older dates for intended meaning and clear or reschedule the date after the visit. Dashboard attention text is standardized from workflow status and never replaced by the free-text care plan; individual plans remain available in patient details and PDF export. Patient cards list all planned stages together (or the next unstarted stage if none is planned); overdue stages take priority. Dates are retained in patient details and PDF exports, not shown on the dashboard. Dates do not create reservations. The link opens the existing Medevio request, not a prefilled booking form. All patient names are read from Medevio in live mode; the PVC label is a chosen organizational template, not an inferred diagnosis. Only explicitly configured requests are loaded. Demo state is temporary. 

API documentation: https://developers.medevio.cz/guides/medevio-extensions/using-oauth-2.0-to-access-the-medevio-api-from-a-clinic-extension (API-key authentication per assignment, not OAuth).

Tests: `python -m unittest -v`. GET and PUT were verified on the first deployed version; re-test after upgrading. PDF attachment upload and this version of Streamlit rendering still require live testing. The app is for fictional test data only. Install DejaVu Sans on non-Linux systems or adjust the font paths in pdf_summary.py for local development.
