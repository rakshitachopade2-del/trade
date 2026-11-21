# Three-row eligibility review — pending manual confirmation

Official file: https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_20261030_F_0000.csv.zip

Downloaded: 2026-11-04T11:53:56.935580+00:00 (actual download, not historical availability).

ZIP SHA-256: `99da5162c5e18aa4f79183a0c546780d07d5c1dedfbbcb5f1a0fbf55af28158b`
Uncompressed CSV SHA-256: `032c95541aa0dcef0770818b87d5d33d415da5010a13410dc243dc466781c706`

CSV member: `BhavCopy_NSE_FO_0_0_0_20261030_F_0000.csv`. Physical lines are 1-based, header = line 1.

| Trade date | Symbol | CE/PE | Expiry | Strike (INR) | Contract ID | CSV line |
| --- | --- | --- | --- | ---: | --- | ---: |
| 2026-10-30 | INFY | CE | 2026-11-23 | 1200.00 | 104808 | 24193 |
| 2026-10-30 | RELIANCE | CE | 2026-11-23 | 1200.00 | 125987 | 17995 |
| 2026-10-30 | HDFCBANK | CE | 2026-11-23 | 700.00 | 97526 | 25680 |

All three match the existing source pack and exact rows in the downloaded exchange CSV. Both expiry fields agree. Exchange instrument type is STO; the pack identifies the matching contracts as OPTSTK. No master-file epoch/strike interpretation was needed.

Retrospective evidence of stock-option contracts in the 30 October 2026 final NSE FO bhavcopy. Not proof of pre-open application knowledge, ban status, liquidity, next-session listing or option suitability. This task does not re-download/check the separate contract master.

All review.confirmed flags remain false; reference remains null. No existing import manifest/report was changed or rerun. The Data coverage panel therefore retains its pending eligibility review.

The pending evidence file references the extracted CSV and its own SHA-256, not the ZIP hash. It is a separate draft, not an activated import configuration.
