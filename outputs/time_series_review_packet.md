# Causal Study Review Packet

## Executive Summary

- Question: Did the sitewide merchandising campaign increase weekly GMV after launch?
- Claim strength: causal, assumptions documented
- Estimated effect: 11,730.59 [10,095.21, 13,365.98]
- Reliability gates: 6/6 passed
- Main caveat: Routine post-estimation review for supported follow-up analyses.

## Causal Design

- Unit: analysis unit unknown
- Treatment: candidate business intervention
- Outcome: business success metric
- Population: eligible users or customers
- Estimand: post-intervention average impact
- Strategy: Bayesian structural time series
- Estimator: bsts_causal_impact
- Rationale: Selected Bayesian structural time series from ABT data structure time_series.

## Data And ABT

- Data structure: time_series
- Source row count: 84
- ABT row count: 84
- ABT unit key: `series_id`
- Treatment key: `sitewide_campaign`
- Outcome key: `weekly_gmv`
- Candidate control keys: `search_interest_index`, `competitor_price_index`
- Candidate time fields: `week`

## Assumptions

- stable pre-period relationship
- unaffected controls
- no concurrent shocks

## Diagnostics And Gates

| Gate | Status | Evidence |
| --- | --- | --- |
| Problem formulation | pass | Estimand is post-intervention average impact for eligible users or customers. |
| Data discovery | pass | Profiled 84 rows across 7 fields. |
| ABT construction | pass | Built 84 time_series rows with 2 covariates. |
| Identification strategy | pass | Selected Bayesian structural time series from ABT data structure time_series. |
| Diagnostics | pass | Pre-period residual scale: 0.018.; Pre-period rows: 64; post-period rows: 20.; Control covariates: search_interest_index, competitor_price_index.; Data structure: time_series. |
| Uncertainty communication | pass | Bootstrap 95% interval: 10095.207 to 13365.977. |

## Diagnostic Metrics

- Max standardized mean difference: 0.018
- Pretrend gap: 0.018
- Placebo effect: 0.006
- Overlap score: 2.000
- Passed diagnostics: pre_period_length=pass, post_period_length=pass, pre_period_fit=pass, control_covariates=pass

## Post-Estimation Follow-Up

- Summary: Triggered 1 follow-up action(s): outcome_window_sensitivity. These are hypotheses to test, not causal explanations.
- outcome_window_sensitivity: priority 4; Test whether the selected outcome window is too short, too long, or misaligned with expected behavioral response. Claim limit: Window sensitivity is exploratory unless the primary outcome window was pre-specified.

## Reviewer Checklist

- Is the treatment definition concrete and aligned with the decision?
- Is the outcome metric and analysis window decision-relevant?
- Does the ABT grain match the causal unit?
- Are controls measured before treatment and free of leakage?
- Is there interference, spillover, or contamination risk?
- Are diagnostics strong enough for the reported claim strength?
- Are post-estimation deep dives clearly labeled as exploratory?
