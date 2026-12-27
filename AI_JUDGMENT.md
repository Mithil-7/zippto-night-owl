# AI Usage & Analytical Judgment

## Where AI Was Used

I used AI strictly for documentation—specifically helping draft, format, and polish the written report, memo, and README. All technical and analytical work was done by me, including:

* Exploratory data profiling and auditing
* All data cleaning and transformation SQL
* Analytical calculations and Python verification scripts
* Dashboard design and implementation
* Business definitions, edge-case decisions, and final conclusions

## Verification & Quality Assurance

To ensure accuracy and catch any coding or logic errors, I validated the pipeline through the following checks:

* **Independent recomputation:** Re-ran all 12 metrics in a separate Python script (`analysis/check.py`) with no shared SQL to rule out coding slips.
* **Row-count reconciliation:** Confirmed every record is accounted for:
  `340,249 raw - 3,702 duplicates - 900 test orders = 335,647` (`316,981 delivered + 10,005 refunds + 8,661 cancelled`).
* **Referential & UI checks:** Verified that every refund maps directly to a delivered order, and ran the dashboard headlessly to confirm its night/since-launch view matches Q6 (`-21.52`) and Q8 (`85.72%`).

## Deduplication Decision

An initial exact-row duplicate check only flagged `1,133` identical rows. Because duplicate records often differed in time zone formatting or city spelling, I designed the deduplication logic to match on `order_id`, uncovering `3,702` duplicates—preventing `2,569` dirty rows from skewing the analysis.

## Where Headline Numbers Mislead

* **Pooled lift:** The pooled `14.85%` lift masks a steady decline down to `0%` by week 16.
* **Night on-time performance:** Appears stronger only because the promised delivery window is `15 minutes` rather than `10`.

## Key Judgment Calls

* **Margin treatment:** Refunds are excluded from margin to match the cost sheet formula; sensitivity analysis is provided alongside it.
* **Time attribution:** Refunds are attributed to the original order timestamp rather than the refund timestamp.
* **Scenario assumption:** The store scenario assumes `80%` retention.
