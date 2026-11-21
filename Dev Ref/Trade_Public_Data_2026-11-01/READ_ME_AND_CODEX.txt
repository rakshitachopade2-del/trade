Trade public-source preparation — checked 1 November 2026 IST

No manual price entry or CSV construction is required from the owner.
This pack contains genuine sourced facts and draft metadata, not a complete
M2A input directory. It contains no candles and no claim of a passed real-data
coverage experiment. It does not update the application automatically.

CONTENTS
- stocks.txt: the three selected sample equities.
- nse_option_evidence.csv: three actual stock-option examples cross-checked
  between the official 30-Oct-2026 contract master and same-day bhavcopy.
- source_manifest.json: exact official download URLs, hashes, acquisition
  timestamps, dates and limitations. Original provider documents are referenced,
  not redistributed inside this pack.
- eligibility_evidence_draft.json: supporting-document mapping for the existing
  intake schema. Review flags remain false; no human review is invented.
- filing.json: Infosys Q2 FY27 consolidated Ind AS metadata and three financial
  comparisons transcribed from PDF page 19. Publication precision is date-only.

CURRENTNESS
The market sample date is 30-Oct-2026, the completed session supported by the
retrieved official daily files. These bytes were acquired on 1-Nov-2026.
The next-session beginning-of-day files do not replace a completed-session
history sample. Recheck the latest completed session when collecting candles;
do not mix a different candle date with this dated eligibility package.

The latest Infosys quarter located in the official results index as of this
check is the quarter ended 30-Sep-2026, announced 23-Oct-2026. Exact exchange
dissemination time has not been established. Do not replace it with a press
conference, board-end, PDF-creation or download time.

The NSE master was last modified after the 30-Oct session. The accompanying
same-day bhavcopy confirms actual trading in the selected stock-option examples.
This supports retrospective listing evidence for that date, not proof that this
application knew the information before the opening or that a contract will be
available in the next session. No liquidity, ban-status or trading recommendation
is made. Examples were selected to corroborate evidence, not to select trades.

INSTRUCTIONS FOR LOCAL CODEX
Read AGENTS.md and the latest repository status first. Preserve the existing
M2A implementation, branch and user work. The optional-financial-figure correction
is a separate, already specified task and can proceed without these files.

1. Inspect this pack and the existing private-data/real-sample/ directory. Stage
   the files privately without overwriting existing user inputs or confirmations.
   Do not commit this pack, source documents, private inputs or generated reports.
2. Original public files are identified in source_manifest.json. If obtaining
   them for the owner's private research is permitted, retrieve the exact URLs
   locally and verify their actual hashes and sizes. The owner has asked us to
   handle public-source preparation; no broker authentication is involved.
   A changed hash must trigger a version/source check, never a silent rewrite of
   the expected hash or source metadata. Do not bypass access restrictions.
3. Keep acquisition timestamps recorded here separate from actual local import
   time. Never backdate first_observed_at or available_at. If an earlier research
   download is retained as claimed_acquired, attribute it explicitly.
4. Check the filing figures against page 19 of the matching original PDF and
   record who/what performed the check. They are source facts, not an earnings
   surprise or bullish score. Do not falsely label an AI transcription as an
   independently completed human review. Keep publication date-only until an
   exact matching dissemination record is located.
5. Supporting NSE rows are one-based CSV line references with header at line 1.
   Expiry/strike examples in the evidence CSV come from the official bhavcopy;
   raw master epoch/status fields must not be interpreted by guessing.
6. Populate only facts supported by the originals. Do not set retention=permitted
   merely because a URL is public or a file downloaded successfully. Record the
   actual permitted-use basis before running persistent intake. Keep unknown
   source/session/review details unknown. No fabricated confirmations.
7. No genuine candles have been obtained. Do not create prices from end-of-day
   OHLC, web screenshots, sample fixtures, interpolation or AI guesses. Do not
   start a broker connection, use account cookies, purchase anything, deploy,
   schedule jobs or place trades. These require separate explicit authorization.
8. Report what is staged and what is still missing. Do not say the app is live,
   automatically refreshed or coverage-complete. The offline importer cannot
   keep data current by itself. No new dashboard or importer rebuild is requested.

REMAINING DATA REQUIREMENT
One permitted 5-minute candle sample for INFY, RELIANCE, HDFCBANK and Nifty 50
spot, on one matching completed session, covering 09:15-10:00 IST: nine bars per
series, 36 total. Identify source, timestamp convention/timezone, adjustment,
symbol mappings and permitted local use. Then use the existing intake workflow.
Exact filing publication and required documented reviews may still leave the
result partial. Do not manufacture them to produce a green status.
