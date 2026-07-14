# Causal Study Review Packet

## Executive Summary

- Question: Did white-glove onboarding increase first-month paid conversion after adjusting for lead quality?
- Claim strength: causal, assumptions documented
- Estimated effect: 1.8 pp [-8.1, 12.3]
- Reliability gates: 6/6 passed
- Main caveat: Estimated interval includes zero; a null result may reflect low power or heterogeneous effects.

## Causal Design

- Unit: lead
- Treatment: white_glove_onboarding
- Outcome: paid_conversion_30d
- Population: qualified leads
- Estimand: regression-adjusted ATE over observed lead population
- Strategy: Regression-adjusted observational
- Estimator: regression_adjusted_observational
- Rationale: Selected Regression-adjusted observational from ABT data structure cross_sectional_adjusted.

## Data And ABT

- Data structure: cross_sectional_adjusted
- Source row count: 420
- ABT row count: 420
- ABT unit key: `lead_id`
- Treatment key: `white_glove_onboarding`
- Outcome key: `paid_conversion_30d`
- Candidate control keys: `employee_count`, `prior_engagement`, `sales_score`
- Candidate time fields: none

## Assumptions

- observed confounding only
- adequate functional form
- overlap

## Diagnostics And Gates

| Gate | Status | Evidence |
| --- | --- | --- |
| Problem formulation | pass | Estimand is regression-adjusted ATE over observed lead population for qualified leads. |
| Data discovery | pass | Profiled 420 rows across 7 fields. |
| ABT construction | pass | Built 420 cross_sectional_adjusted rows with 3 covariates. |
| Identification strategy | pass | Selected Regression-adjusted observational from ABT data structure cross_sectional_adjusted. |
| Diagnostics | pass | Max standardized mean difference across numeric covariates: 0.040.; Pre-period placebo gap: 0.000.; Treated/control overlap score: 0.795.; Data structure: cross_sectional_adjusted. |
| Uncertainty communication | pass | Bootstrap 95% interval: -0.081 to 0.123. |

## Diagnostic Metrics

- Max standardized mean difference: 0.040
- Pretrend gap: 0.000
- Placebo effect: 0.000
- Overlap score: 0.795
- Passed diagnostics: balance=pass, pretrend=pass, placebo=pass, overlap=pass

## Post-Estimation Follow-Up

- Summary: Triggered 2 follow-up action(s): power_mde_check, subgroup_hte_scan. These are hypotheses to test, not causal explanations.
- power_mde_check: priority 1; Quantify whether the study was powered to detect business-relevant effects before interpreting a null estimate. Claim limit: Do not interpret a null estimate as no effect until detectable effect size is compared with business MDE.
- subgroup_hte_scan: priority 2; Check whether the average effect masks larger effects for pre-treatment segments. Claim limit: Treat subgroup findings as exploratory unless pre-specified or corrected for multiple testing.

## Reviewer Checklist

- Is the treatment definition concrete and aligned with the decision?
- Is the outcome metric and analysis window decision-relevant?
- Does the ABT grain match the causal unit?
- Are controls measured before treatment and free of leakage?
- Is there interference, spillover, or contamination risk?
- Are diagnostics strong enough for the reported claim strength?
- Are post-estimation deep dives clearly labeled as exploratory?
