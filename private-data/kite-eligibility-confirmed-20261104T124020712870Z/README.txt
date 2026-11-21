Owner-confirmed eligibility update — 4 November 2026

The owner confirmed the three previously presented NSE bhavcopy matches. The exact message, recording timestamp, evidence identifiers and narrow review scope are in owner-confirmation.json.
A fresh input/ directory and a new importer run preserve the original pending packet and earlier report. Only dated eligibility reviews are confirmed; source/session reviews, adjustment and filing remain pending/unknown.

CLI exit: 1 (partial). Accepted: 9/9 each for INFY, RELIANCE, HDFCBANK, NIFTY50. All 36 bars, including index volume zeroes, are identical to the earlier import.
Remaining gaps: adjustment_unknown, filing_missing, session_review_pending, source_review_pending.
Actual ingestion: 2026-11-04T12:40:21.809148Z (4 November 2026, 18:10:21.809148 IST).
Report: /Users/rakshitchopade/Downloads/Trade_Milestone_1_Starter/trade/private-data/kite-eligibility-confirmed-20261104T124020712870Z/imports/20261104T124021809148Z-4c49bd8c9e95/report.json

Data coverage: http://127.0.0.1:5173/#data-coverage
Backend restart command from the repository root:
TRADE_COVERAGE_REPORT=/Users/rakshitchopade/Downloads/Trade_Milestone_1_Starter/trade/private-data/kite-eligibility-confirmed-20261104T124020712870Z/imports/20261104T124021809148Z-4c49bd8c9e95/report.json .venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
Use the existing frontend on port 5173. Browser verification confirmed all three membership rows display dated review manually confirmed and the API equals this saved report.
