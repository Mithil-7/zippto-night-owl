# AI judgment

**Where AI helped.** Claude (an AI model) profiled the raw files and wrote the cleaning SQL, the analysis code, the dashboard and the first drafts of the report and memo.

**How it was checked**
- The 12 answers were recomputed in separate pandas code (`analysis/check.py`), with no shared SQL. They matched. Both were written by the same AI, so this catches coding slips, not a wrong reading of a definition.
- Row counts were reconciled: 340,249 raw - 3,702 duplicates - 900 tests = 335,647 = 316,981 delivered + 10,005 refunds + 8,661 cancelled.
- Every refund was checked to link to a delivered order.
- The dashboard was run headlessly; its night, since-launch view reproduces Q6 (-21.52) and Q8 (85.72%).

**One place a first result was wrong.** The AI's first duplicate probe included an exact identical-row check, which found 1,133 duplicates. Matching on order_id found 3,702, because many copies differ only in time zone or city spelling. Using the first figure would have left 2,569 duplicates in the data.

**Where headline numbers mislead**
- The pooled 14.85% lift hides a fall to 0% by week 16.
- Night on-time looks better only because its promise is 15 minutes rather than 10.

**Judgment calls to defend**
- Refunds are not deducted from margin (the cost sheet formula); sensitivity is reported.
- Refunds are assigned to the original order's time, not the refund row's time.
- The store scenario's 80% retention is an assumption.
