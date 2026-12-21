# AI usage log

Round 2 asks **where AI helped, how it was checked, and one place it was wrong** (M7, 8 pts),
and the walkthrough probes it. Entries are written when the work happens — not reconstructed
at the end.

**Tool:** OpenCode (AI coding assistant) · started 21 Dec 2026.

| # | Date | Task | What AI did | How it was checked | Where AI was wrong / corrected |
|---|---|---|---|---|---|
| 1 | 21 Dec 2026 | Schema profiling | Wrote and ran a Python standard-library scan of the 7 source files: headers, row counts, nulls, distinct counts, numeric ranges | Row counts and null counts re-read directly from the files; status counts sum to 340,249; 10,128 negative-GMV rows = 10,128 REFUNDED rows | — |
| 2 | 21 Dec 2026 | Data dictionary | Drafted `docs/data_dictionary.md` from the scan output | Every figure traced to scan output or to the checks in row 1 | — |
| 3 | 21 Dec 2026 | Night store-cost allocation (planning) | First margin preview spread the ₹2,300/store-night cost only over store-nights that had orders (₹70.23/order) | Re-read the brief: Q6 says "including store-nights with no orders" → the pool must cover all 16 night-enabled stores × every night since launch | **Yes** — omitted zero-order store-nights; corrected in the metric definition before any answer was produced. (EDA later showed all 896 store-nights have ≥1 order, so the number happens to be unchanged — the method is what was wrong) |
| 4 | 21 Dec 2026 | Null delivery times | Earlier profile claimed "18,921 delivered orders have no `delivered_minutes`" and proposed a null policy for on-time % | Held `delivered_minutes` missingness against `status` in `notebooks/01_eda.ipynb` §9: every null is on CANCELLED (8,793) or REFUNDED (10,128); DELIVERED has 0 nulls | **Yes** — the earlier claim was wrong. On-time % on delivered orders needs no null handling. Corrected in `docs/data_dictionary.md` |
