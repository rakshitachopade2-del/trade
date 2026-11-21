Private Kite ChartIQ import — 4 November 2026

Owner authorized local import/retention on 4 November 2026. Provider permission was not independently verified. No redistribution or provider verification is implied.
Original exports: raw-exports/ (byte-identical copies). Prepared importer inputs: input/. conversion-receipt.json records source hashes and original row numbers/timestamps/volume text plus conversion details.
CLI exit: 1; status: partial; 9 accepted bars each for INFY, RELIANCE, HDFCBANK and NIFTY50, 36 total. Index reported zero volume is preserved as provider_zero, not blank/missing or actual index turnover.
Report: imports/20261104T110313400608Z-4ec8a7f608b0/report.json
Actual ingestion: 2026-11-04T11:03:13.400608Z (4 November 2026, 16:33:13.400608 IST).
Gaps: adjustment_unknown, eligibility_review_pending, filing_missing, session_review_pending, source_review_pending.
The source rows explicitly supply GMT+0530. Candle-start interpretation follows the owner-requested opening sample and exports beginning at 09:15; provider confirmation remains unavailable and manual source/session reviews remain pending. Mappings use owner identification and export filenames. No filing or dated eligibility evidence was verified.

Local panel: http://127.0.0.1:5173/#data-coverage
To select this same immutable report after restarting, run from the repository root:
TRADE_COVERAGE_REPORT=/Users/rakshitchopade/Downloads/Trade_Milestone_1_Starter/trade/private-data/kite-chartiq-20261030-20261104T110254383974Z/imports/20261104T110313400608Z-4ec8a7f608b0/report.json .venv/bin/python -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
In another terminal: source /opt/homebrew/opt/nvm/nvm.sh && nvm use 24.21.0 && npm --prefix frontend run dev -- --port 5173 --strictPort
The panel reads this fixed report; it does not acquire new data or alter synthetic research rankings.
