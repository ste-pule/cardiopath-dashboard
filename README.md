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
Select Medevio API and enter the app password. Add or refresh request UUIDs via the sidebar. Demo mode is public and does not use real API data. Test data only. Share the app password separately with evaluators. The API key remains on the server. 

## Scope
Dashboard, search and status filter, six-stage visual tracker, dates, notes, PDF upload for the current browser session plus explicit internal Medevio attachment upload (documented three-step flow; not yet tested on the live API), editable patient-message drafts, actual request read and record write with stale-write and visibility checks. Reservations/messages are not submitted automatically. PDF summary export is available using the current form values. New records use readable step labels and omit empty step details; existing CP0–CP5 records are still supported. Historical snapshots are preserved. All unfinished indicated stages with a past recorded date are flagged as overdue; the dashboard displays the earliest missed date. The overall follow-up date is a fallback when step 5 has no date. Dates do not create reservations. All patient names are read from Medevio in live mode; the PVC label is a chosen organizational template, not an inferred diagnosis. Only explicitly configured requests are loaded. Demo state is temporary. 

API documentation: https://developers.medevio.cz/guides/medevio-extensions/using-oauth-2.0-to-access-the-medevio-api-from-a-clinic-extension (API-key authentication per assignment, not OAuth).

Tests: `python -m unittest -v`. GET and PUT were verified on the first deployed version; re-test after upgrading. PDF attachment upload and this version of Streamlit rendering still require live testing. The app is for fictional test data only. Install DejaVu Sans on non-Linux systems or adjust the font paths in pdf_summary.py for local development.
