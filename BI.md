# Rebuild the BI views

Use [bi.csv](docs/bi.csv), one row per synthetic member. Keep duplicate-looking rows. Age is a text band. Counts are additive. Calculate percentages after filtering. The supplied files are import scripts and definitions for desktop authoring.

**Power BI** — Paste [PowerQuery.pq](PowerQuery.pq) into a blank query's Advanced Editor. Use anonymous access, name the query Risk and apply. Create each [measure](Measures.dax) separately. Format recall and precision as percentages. Add a single-select split slicer, cards for Reviews and Misses and a matrix with market rows and recall, precision and paid amount.

**Tableau** — Open the downloaded CSV as a text source. Set the first four columns to string dimensions. Create the calculations from [Tableau.txt](Tableau.txt) using the imported field names. Place market on Rows and Recall on Columns. Add SUM(events) and SUM(missed) to Tooltip. Use split as a single-value filter and repeat with age on Rows.

**Acceptance** — Clear all other filters. Monitor must yield 3,000 members, 430 events, 600 flags and 222 misses. Compare each market with [SQL totals](docs/reconciliation.csv). Avoid joining aggregate controls to individual records because totals would multiply.
