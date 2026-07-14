# Causal Study Review Packet

## Executive Summary

- Question: Did the loyalty discount launched in March increase repeat purchases among active customers?
- Claim strength: causal, assumptions documented
- Estimated effect: 9.9 pp [2.9, 17.0]
- Reliability gates: 6/6 passed
- Main caveat: Routine post-estimation review for supported follow-up analyses.

## Causal Design

- Unit: customer
- Treatment: discount_eligible
- Outcome: repeat_purchase
- Population: active customers
- Estimand: ATT
- Strategy: Difference-in-differences
- Estimator: difference_in_differences
- Rationale: Selected Difference-in-differences from ABT data structure panel.

## Data And ABT

- Data structure: panel
- Source row count: 2880
- ABT row count: 240
- ABT unit key: `customer_id`
- Treatment key: `treated_group`
- Outcome key: `outcome_delta`
- Candidate control keys: `tenure_months`, `baseline_spend`, `segment_score`
- Candidate time fields: `week`

## Assumptions

- parallel trends
- no anticipation
- no spillovers

## Diagnostics And Gates

| Gate | Status | Evidence |
| --- | --- | --- |
| Problem formulation | pass | Estimand is ATT for active customers. |
| Data discovery | pass | Profiled 2880 rows across 10 fields. |
| ABT construction | pass | Built 240 panel rows with 3 covariates. |
| Identification strategy | pass | Selected Difference-in-differences from ABT data structure panel. |
| Diagnostics | pass | Max standardized mean difference across numeric covariates: 0.029.; Pre-period placebo gap: 0.015.; Treated/control overlap score: 1.000.; Data structure: panel. |
| Uncertainty communication | pass | Bootstrap 95% interval: 0.029 to 0.170. |

## Diagnostic Metrics

- Max standardized mean difference: 0.029
- Pretrend gap: 0.015
- Placebo effect: 0.015
- Overlap score: 1.000
- Passed diagnostics: balance=pass, pretrend=pass, placebo=pass, overlap=pass

## Post-Estimation Follow-Up

- Summary: Triggered 1 follow-up action(s): subgroup_hte_scan. These are hypotheses to test, not causal explanations.
- subgroup_hte_scan: priority 2; Check whether the average effect masks larger effects for pre-treatment segments. Claim limit: Treat subgroup findings as exploratory unless pre-specified or corrected for multiple testing.

## Reviewer Checklist

- Is the treatment definition concrete and aligned with the decision?
- Is the outcome metric and analysis window decision-relevant?
- Does the ABT grain match the causal unit?
- Are controls measured before treatment and free of leakage?
- Is there interference, spillover, or contamination risk?
- Are diagnostics strong enough for the reported claim strength?
- Are post-estimation deep dives clearly labeled as exploratory?
