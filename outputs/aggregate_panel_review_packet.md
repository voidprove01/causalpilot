# Causal Study Review Packet

## Executive Summary

- Question: Did the regional loyalty discount rollout increase weekly repeat purchase rate in the treated region?
- Claim strength: causal, assumptions documented
- Estimated effect: 3.4 pp [3.1, 3.8]
- Reliability gates: 6/6 passed
- Main caveat: Routine post-estimation review for supported follow-up analyses.

## Causal Design

- Unit: analysis unit unknown
- Treatment: discount campaign exposure
- Outcome: repeat_purchase_rate
- Population: eligible users or customers
- Estimand: ATT for treated aggregate unit
- Strategy: Synthetic control
- Estimator: synthetic_control
- Rationale: Selected Synthetic control from ABT data structure aggregate_panel.

## Data And ABT

- Data structure: aggregate_panel
- Source row count: 360
- ABT row count: 360
- ABT unit key: `region_id`
- Treatment key: `treated_region`
- Outcome key: `repeat_purchase_rate`
- Candidate control keys: `regional_ad_spend`
- Candidate time fields: `week`

## Assumptions

- good pre-period fit
- clean donor pool
- no spillovers

## Diagnostics And Gates

| Gate | Status | Evidence |
| --- | --- | --- |
| Problem formulation | pass | Estimand is ATT for treated aggregate unit for eligible users or customers. |
| Data discovery | pass | Profiled 360 rows across 6 fields. |
| ABT construction | pass | Built 360 aggregate_panel rows with 1 covariates. |
| Identification strategy | pass | Selected Synthetic control from ABT data structure aggregate_panel. |
| Diagnostics | pass | Synthetic-control pre-period RMSE: 0.023.; Pre-period placebo drift: 0.003.; Donor pool size: 5.; Data structure: aggregate_panel. |
| Uncertainty communication | pass | Bootstrap 95% interval: 0.031 to 0.038. |

## Diagnostic Metrics

- Max standardized mean difference: 0.023
- Pretrend gap: 0.023
- Placebo effect: 0.003
- Overlap score: 5.000
- Passed diagnostics: pre_period_fit=pass, placebo=pass, donor_pool=pass, pre_period_length=pass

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
