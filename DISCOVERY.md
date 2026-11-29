# Project Sankalp: discovery note

Bharath Burlae | 24 November 2026 | Fictional FDE Academy case

## The decision
Build one Channel Decision Assistant for claims, allocation and scheme review. Start with a full claims-review path; allocation is the largest visible opportunity. The CFO's request for demand forecasting is a hypothesis. Regional shortages alongside excess stock, primary-sales incentives and slow claims are evidenced mechanisms; the forecast workbook and secondary sales are missing.

## Ranked findings

| # | Finding and monetary meaning | Evidence | Owner / action |
|---|---|---|---|
| 1 | FY27 H1 unfilled-order exposure: INR 18.30 crore; Lucknow contributes INR 6.23 crore. This is neither proven lost revenue nor recoverable profit. | Primary-sales orders; September snapshot has 23/36 Lucknow SKUs at zero, while Kolkata holds INR 3.91 crore. | Kavita Rao / Vaishali Kapoor: review allocation, donor needs and the CDC route. |
| 2 | FY26 free goods: INR 7.72 crore; quarterly spend above the 3% benchmark: INR 1.60 crore. Approved exceptions exist, so excess is not automatically unauthorized. | Primary-sales FOC quantities valued at SKU master PTS; policy p2 §4.3–4.4; QBR/inbox approvals. | Arjun Sethi: pre-scheme review of spend and ordering spikes. |
| 3 | Claims average 45.18 days to credit; 75.75% exceed the internal 30-day target. Pending value is INR 95.95 lakh as of September 30. | Claims register; policy p4 §5.6. | Neha Bansal: evidence checks, prior-claim visibility and status lookup. |
| 4 | Kolkata stock below a provisional 60% RSL screen: INR 1.14 crore. This is screening exposure, not a write-off. | September stock joined to batch dates; policy p4 §7.1–7.2. | Planning / C&F: alert before dispatch eligibility is lost. |

Physical fill fell from 99.52% in FY26 Q1 to 84.78% in FY27 Q2. NE/expiry claims logged rose from 1.18% to 3.34% of primary sales. These ratios describe deterioration; they do not prove one cause.

## Two concrete decision examples

- CLM-2603-01616 and CLM-2605-04488 each credit 272 packs of batch F2440122 for STK0025, INR 26,846.40 each. Claims records 3269 and 3596, together with the inbox resubmission account, justify duplicate-payment investigation.
- Sales records 25051 and 25052 each supply 231 packs against one 462-pack order. Both are legitimate splits. Removing one after normalization invents a shortage.

Source rows mean CSV record position including the header, not multiline physical text lines. The full discovery report contains the detailed six-finding analysis and audio evidence appendix.

<!-- PAGEBREAK -->

## RAPID and implementation scope

| Element | Concrete application |
|---|---|
| Requirements | Exact rule checks with source evidence; dated status lookup and allocation exceptions. |
| Assumptions | Primary purchases are not measured consumption; batch-date RSL remains provisional. |
| Priorities | Claims first for a complete usable path; allocation and schemes reuse the same evidence layer. |
| Implications | A flagged claim may still be legitimate; a stock candidate still needs a CDC route, timing and approval. |
| Dependencies | Invoice/ledger and physical-return proof for claims; current stock, secondary sales and WMS records for operational confirmation. |

## Data controls

The pack has 25 files: nine PDFs, seven CSVs, six recordings and three READMEs. All six recordings were reviewed through automatic transcription/translation; unclear passages remain testimony, not verified numbers.

The application retains 93,064 sales records after removing 745 exact duplicates and 4,503 claims after removing 23. It normalizes 143 claim SKU aliases and CFE01, parses mixed dates and comma amounts, counts repeated order quantities once, and includes free packs in physical supply. Outward rates repeated by batch are counted once for stock cover. There are 971 claims referencing archived batches absent from the master: absence is not fraud.

## Value without overstating recovery

Two scenarios illustrate the measurement plan, not guaranteed benefit:

1. Reducing the INR 1.60 crore above-benchmark FY26 FOC spend by 25% gives approximately INR 40 lakh of PTS spend reduction. Sales response and actual cost/margin must be measured.
2. Annualizing INR 18.30 crore of half-year unfilled-order exposure and recovering 5% yields INR 1.83 crore of PTS opportunity. Reorders, lost customers, free goods and route costs prevent calling it profit.

Do not add overlapping claim flags. A six-pack discrepancy is not the value of the entire credit. The pilot does not calculate tax loss or autonomously approve financial actions.

## Open questions and adoption

Confirm the RSL denominator, donor reserve and onward route time with Planning. Obtain historical allocation/forecast workbooks, stockist stock and secondary sales, WMS pick/override logs, physical-return documents and approval records. Finance must validate recovery rates and cost/margin before any ROI commitment.

Pilot with Neha's weekly claims queue and Planning's location/SKU review. Measure correction/abstention rates, reviewer time, repeat submissions, fill rate and realized recovery separately. The application exposes a fixed 20-case check set and evidence exports. Keep the repository private; a live deployment and evaluation of the optional model remain separate acceptance checks.
