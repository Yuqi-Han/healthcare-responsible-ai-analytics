# Validation notes

## A. How much of the signal came from the feed?

The Monitor generator saves its random state before drawing members. Each replay uses the same demographic and utilization draws. The original intensity determines whether to consume a rare-event amount draw, even if a lower-demand experiment excludes that event. This preserves alignment downstream. Combined reproduces the released member scores. Reference removes all three shifts. The single-factor arms change pharmacy recording, demand or future prices separately. Repaired removes only incremental pharmacy loss. Full history also restores simulated rural history gaps. Pharmacy capture and the paid ledger are separate feeds. Missing pharmacy detail need not remove the payment.

The number of events remains 430 when pharmacy capture is repaired. At the locked rule hits increase from 208 to 245, while the capped ranking yields 169 then 177. The training population may have different recording patterns. This is a controlled replay on the same people and cannot substitute for prospective validation. Attribution is limited to this generator.

## B. Which rule can operations support?

A locked threshold selects everyone above the cutoff including equality. Top K fills the budget even if some people fall below that threshold. Served is their intersection. Sort by descending score and then ascending synthetic ID. Two members share the calibrated boundary 0.186054. This tie rule is reproducible but arbitrary. Review alternative tie policies before operational use. Missed paid amounts are retrospective exposures and cannot be counted as savings.

Paired bootstrap draws 3,000 indices with replacement 500 times per cohort. Both rankings use the same draws, including duplicates. The reported percentiles are conditional on trained models. The observed Monitor difference of nine hits has an interval of about −2 to +20. Historical spending has no probability calibration. It participates only in rank comparisons.

The scorecard uses average precision, one minus ten-bin ECE, recall at capacity, one minus the largest marginal recall disparity, a subjective simplicity rating (100 logistic, 50 trees) and one minus score PSI floored at zero. All use a 0–100 scale. Compare weights in policy.json with equal weights. This is an exploratory Monitor comparison. It cannot override controls or select a production winner. Calibration slope and intercept come from a diagnostic logistic fit on score logits. Brier skill uses each cohort's prevalence as a constant reference.

## C. Which evidence is actionable?

The model inventory separates the incumbent, challengers and spending benchmark. The educational NIST AI RMF crosswalk groups evidence by Govern, Map, Measure and Manage. It conveys no certification. See [framework](docs/framework.csv). The model lifecycle is separate from publishing a read-only report.

Policy comparisons use the published rounded values. PSI triggers at or above its limit. Other gates trigger strictly above their maximum. A reading at 90% of a limit enters warning if it has not triggered a hold. A hold takes precedence. Monitor findings are replayed. Test findings stay open without a new independent cohort. Tickets capture a simulated SLA target, not measured response times.

Subgroup selection ratios use the largest group selection rate within the same dimension and policy. Error differences are descriptive. The Equity view adds age by market, event counts, Wilson intervals and calibration gaps. The threshold sensitivity audit uses the largest single-dimension recall spread. Driver comparisons use five permutations per input on held-out records. The waterfall and dependence plots show a deliberately balanced 96-case sample.

Monthly batches are independent simulations of relative 12-month histories and six-month outcomes. The prediction date starts the outcome window. Performance appears only at the end of that window plus the configured runout. Rolling means include up to three mature samples. The alert column covers workload, score PSI and missingness. Input PSI remains a separate diagnostic. No real-time feed runs on Pages.

## D. Control boundaries

The defect harness mutates a copy of 6,000 projected rows and checks targeted controls against a clean copy. A replay reloads clean rows. These fixtures measure rule behavior only. Training accepts the explicit ten-feature contract. The BI projection validates schema, dimensions, indicator types and dollar range. Synthetic case-level research files intentionally include artificial keys. The controls cannot establish de-identification or detect arbitrary sensitive content. Any failed probe stops the report build. Do not add patient data, names, client files or secrets.
