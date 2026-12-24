# Healthcare Risk Prediction & Responsible AI

[Open the read-only dashboard](https://yuqi-han.github.io/healthcare-responsible-ai-analytics/) · [Excel evidence](https://yuqi-han.github.io/healthcare-responsible-ai-analytics/risk.xlsx) · [Model card](MODEL_CARD.md) · [Reproduce](RUNBOOK.md) · [BI guide](BI.md)

**Would you keep a high-cost review queue running if its score distribution looked stable?** In this synthetic study, the score stability index stayed at 0.086, below the 0.20 alert level. Meanwhile, missing pharmacy months rose from 2.6% to 27.2%. A fixed cutoff sent 600 cases to a team with 450 slots.

**Decision — hold model use.** Investigate the feed, group errors and calibration before changing the cutoff. A higher cutoff can hide the staffing problem while increasing missed events. The public report stays available for inspection.

![Dashboard showing the review queue and monitoring decision](overview.png)

## Walk through the evidence

1. **Benchmarks** compares logistic regression, random forest, LightGBM, XGBoost and a calibrated version of XGBoost. Logistic regression had the highest test average precision (0.330 vs 0.326 for the calibrated model). The tree model illustrates how to audit a score even when a simpler baseline is competitive.
2. **Threshold lab** previews changes to missed events and queue size. Switch windows and restore the locked cutoff. Compare the first 450 ranked flags with [overflow cases](docs/flags.csv).
3. **Local SHAP** decomposes the raw margin for selected hits and errors. **Subgroups** displays denominators and uncertainty. **Review gates** links failed controls to the [action register](docs/actions.csv).

| Calibrated XGBoost | Test 2024 | Monitor 2025 |
|---|---:|---:|
| Events / members | 256 / 3,000 | 430 / 3,000 |
| Flagged / correct | 438 / 125 | 600 / 208 |
| Missed | 131 | 222 |
| Precision | 28.54% | 34.67% |
| Recall | 48.83% | 48.37% |
| Brier score | 0.0678 | 0.1112 |

The event rate rose from 8.53% to 14.33%. Higher precision alone offers weak evidence of improvement when the underlying prevalence changes.

## From monthly histories to review

[Generator](cohort.py) → [training and calibration](train.py) → [frozen scores](scores.json.gz) → [evaluation](evaluate.py) → [SQLite reconciliation](sql/reconcile.sql) → [published reports](docs/). An independent Parquet aggregation checks the outcome totals. PostgreSQL repeats the SQLite market rollup.

All 20,000 members and 360,000 monthly observations are fabricated. No employer data, clinical records or external services are needed to view the report. This independent portfolio exercise cannot guide patient care, eligibility or coverage.

**Yuqi Han** · Healthcare data quality, governance and analytics
