# Model card • Cost review simulation v2

**Owner** — Yuqi Han, independent portfolio study. **Disposition** — HOLD for any operational use. The only intended use is to teach retrospective model review on generated data. No inference endpoint is published.

## Question and design

For each synthetic member, predict whether paid amounts from January to June will total at least $15,000. The [feature contract](docs/contract.csv) covers ten measures from the prior calendar year. The window builder rejects mixed keys and missing, duplicated or future months. Unknown pharmacy counts contribute zero fills with a separate gap count. Age band, market, plan and member key stay outside the estimator. Utilization can still encode group membership.

Independent cohorts use outcome years 2021 (8,000 training), 2022 (3,000 tuning), 2023 (3,000 calibration), 2024 (3,000 test) and 2025 (3,000 monitoring). The simulation assumes immediate availability of history. Real claims lag and revisions would require as-of snapshots. No person spans two splits. Monitor deliberately changes utilization, prices and data completeness together. The separate V2 replay varies these inputs on matched records. See [methods](REVIEW.md).

## Estimation and uncertainty

Two configurations per family compete on tuning average precision. Logistic scaling uses training only. A logistic transform of the XGBoost margin uses 2023 labels. Each model's cutoff is one millionth above its 451st highest six-decimal calibration score, so ties may leave slots unused. A score at or above the cutoff is flagged. Test and monitoring outcomes never set the rule.

Trapezoidal PR area and stepwise average precision differ. Brier averages squared probability errors. ECE weights absolute bin errors by support in ten equal probability intervals. Empty bins are omitted. The dashboard samples the PR curve for display. Metrics use all scores. Precision, recall and Brier intervals use 200 seeded member bootstrap resamples with the model fixed. Group recall uses Wilson intervals. Neither accounts for training uncertainty or multiple comparisons.

TreeSHAP values plus the base sum to raw log odds. Apply the raw sigmoid for XGBoost, or the separate learned slope and intercept for the calibrated probability. The 96 displayed examples deliberately balance confusion categories. Use full-cohort global contributions for overall patterns. Attributions do not show causal effects.

## Decision record

[Six initial findings](docs/actions.csv) exceed illustrative limits. Age-band recall spread reached 25.665 percentage points in Test and 19.871 in Monitor. Review the [group denominators](docs/subgroups.csv) before drawing conclusions. Cost reflects prices and access. Low historical spending can coexist with unmet need. This exercise cannot establish fairness, estimate medical need or demonstrate savings.

1. Feed owner should reconcile monthly counts and missingness against a corrected source. Compare imputed and missing-aware alternatives.
2. Model risk should repeat subgroup analysis with support checks. Operations should compare staffed capacity and misses at candidate cutoffs.
3. Validation should freeze any revised policy and assess it on fresh data. Require documented independent review of every failed gate. Never use this simulation for clinical, payment, denial or outreach decisions.

The [policy](docs/policy.csv) and [limits](docs/checks.csv) are teaching assumptions. A green build certifies reproducibility checks only.

## V2 review outcome

The simulation adds a gate per input PSI. The original score PSI of 0.08622 did not capture the change in pharmacy gaps (5.16795). Repair removed the incremental recording loss, leaving background missingness. The calibration, pharmacy missingness and pharmacy PSI findings cleared in replay. The previous test recall disparity remains on record. The monitor recall spread and capacity breach remain above policy. The review team should obtain independent, mature observations before reconsidering any use. No reviewer has signed a real release.

Version 2 changes the review process and preserves the original estimator comparison. The monthly extension uses independent batches with relative histories and a two-month claims runout assumption. The dataset does not model persistent enrollment, actual claims revisions or intervention effects.
