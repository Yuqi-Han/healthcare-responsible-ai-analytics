# Rebuild the BI views

Use [bi.csv](docs/bi.csv), one row per synthetic member. Keep duplicate-looking rows. Age is a text band. Counts are additive. Calculate percentages after filtering. The supplied files are import scripts and definitions for desktop authoring.

**Power BI** — Paste [PowerQuery.pq](PowerQuery.pq) into a blank query's Advanced Editor. Use anonymous access, name the query Risk and apply. Create each [measure](Measures.dax) separately. Format recall and precision as percentages. Add a single-select split slicer, cards for Reviews and Misses and a matrix with market rows and recall, precision and paid amount.

**Tableau** — Open the downloaded CSV as a text source. Set the first four columns to string dimensions. Create the calculations from [Tableau.txt](Tableau.txt) using the imported field names. Place market on Rows and Recall on Columns. Add SUM(events) and SUM(missed) to Tooltip. Use split as a single-value filter and repeat with age on Rows.

**Acceptance** — Clear all other filters. Monitor must yield 3,000 members, 430 events, 600 flags and 222 misses. Compare each market with [SQL totals](docs/reconciliation.csv). Avoid joining aggregate controls to individual records because totals would multiply.

## V2 planning and governance pages

Use bi.csv as the original member fact. Create distinct dimension queries for split, age, plan and market by referencing Risk, keeping one column and removing duplicates. Use one-to-many, single direction relationships to Risk. Extend the split dimension with Repaired before relating it to topk.csv and queue.csv. Repaired is a simulation only and has no rows in Risk. Keep monthly.csv as a separate time fact keyed by prediction. Link checks.csv one-to-one to retests.csv on check_id and one-to-many to events_log.csv through tickets.csv. Never sum an observed rate across controls.

**Power BI** — Import queue.csv as Queue. Use a single split slicer. Add a whole-number parameter Slots from 100 to 1000, step 50, default 450. For variable capacity use the full score file cases.csv as Scores for Test or Monitor and rank with the supplied measures. Apply the theme in RiskTheme.json. Use clustered bars by model for topk hits, a separate before/after matrix for checks and a line for monthly recall. Leave pending values blank.

**Tableau** — Use cases.csv for the ranking sheet. Create an integer Slots parameter, a single-value split filter, and sort member ascending to break ties. Use the table calculations in Tableau.txt. Put member on Detail and compute using member within each split. Use separate sheets for retests and mature monthly results. Publish no external data connections.

**Checks** — Monitor calibrated Top 450 returns 169 hits, 261 missed. Logistic returns 178 and historical spend returns 146. With the threshold alone 600 flags include 208 events. Check queue.csv against sql/queue.sql. The bundle provides authoring assets, not native desktop workbooks.
