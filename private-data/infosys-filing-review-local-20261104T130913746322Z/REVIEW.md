# Infosys filing review — owner reconciliation pending

Reviewed source commit: `424abfcfa2cfc34188cc127b58e81caac5817798`.
Original: `INFY_Q2_FY27_results.pdf`; schema-checked draft: `filing.json`.
The user-supplied original matches the source pack exactly: 1,107,041 bytes;
SHA-256 `3a0a99c7f4e2de47058349702282557a3456e99ec2f561aabd4ca64188105b90`.
See `retrieval-receipt.json` for the original URL and local receipt time. The actual browser/network retrieval time was not supplied and remains unknown. No historical availability is inferred.

## Page 19 of 20 comparison

Checked the text and a locally rendered image of page 19 from the verified PDF.
Issuer: Infosys Limited. Scope: consolidated (Infosys Limited and its subsidiaries).
Basis: Indian Accounting Standards (Ind-AS), audited; the page title and note 1(a) support this.
Period: Q2 FY27, quarter ended 30 September 2026, compared with quarter ended 30 September 2025; both three months.
The first numeric column is the current quarter; the third is the prior quarter. The middle column is the half-year and is excluded.

| Draft field | Exact page-19 row locator | Unit | Quarter 30 Sep 2026 | Quarter 30 Sep 2025 | Result |
| --- | --- | --- | ---: | ---: | --- |
| revenue | Revenue from operations | INR crore | 49,244 | 44,490 | Match |
| profit_attributable_to_owners | Profit attributable to: → Owners of the company | INR crore | 7,823 | 7,364 | Match |
| diluted_eps | Earnings per share (par value ₹5/- each)** → Diluted (in ₹ per share) | INR per share | 19.30 | 17.74 | Match |

EPS is not annualized, as stated in the page footnote. Profit for the period includes non-controlling interests and is a different row; the draft uses the owners row correctly. No discrepancy found in issuer, period, scope, basis, figures, units or quarter selection. Draft row references describe the nested labels; the table above preserves their hierarchy.

Publication remains `date_only: 2026-10-23`, supported by the issuer results page:
https://www.infosys.com/investors/reports-filings/quarterly-results/2026-2027/q2.html
See `publication-evidence.json`. Exact dissemination time remains unknown; retrieval and publication are separate.

## State and next step

`transcription_status: transcribed`; `reconciliation_reference: null`. Owner reconciliation remains pending. Schema/time/hash checks pass; these do not constitute owner confirmation or complete genuine-data validation.
No importer was run and no new coverage report was selected. The existing report still has `filing_missing` because this is a review packet only. Adjustment, source and session reviews remain pending. Date-only publication also remains a coverage limitation under the current contract even after any later import.

Next step is owner review of this table against page 19. No reconciliation, import or report selection is authorized by the PDF attachment alone. No broker connection, application source change, full test rerun, commit or push was performed.
