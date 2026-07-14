# Causal Study Review Packet

## Executive Summary

- Question: Did onboarding email variant B increase 14-day activation after adjusting for signup covariates?
- Claim strength: causal, assumptions documented
- Estimated effect: 0.03 [-0.05, 0.12]
- Reliability gates: 6/6 passed
- Main caveat: Estimated interval includes zero; a null result may reflect low power or heterogeneous effects.

## Causal Design

- Unit: account
- Treatment: email_variant_b
- Outcome: activated_14d
- Population: new signups
- Estimand: covariate-adjusted ATE
- Strategy: Regression-adjusted experiment
- Estimator: regression_adjusted_experiment
- Rationale: Selected Regression-adjusted experiment from ABT data structure experiment_adjusted.

## Data And ABT

- Data structure: experiment_adjusted
- Source row count: 500
- ABT row count: 500
- ABT unit key: `account_id`
- Treatment key: `email_variant_b`
- Outcome key: `activated_14d`
- Candidate control keys: `plan_interest`, `company_size`, `signup_intent`
- Candidate time fields: none

## Assumptions

- random assignment
- pre-treatment covariates
- adequate outcome model

## Diagnostics And Gates

| Gate | Status | Evidence |
| --- | --- | --- |
| Problem formulation | pass | Estimand is covariate-adjusted ATE for new signups. |
| Data discovery | pass | Profiled 500 rows across 8 fields. |
| ABT construction | pass | Built 500 experiment_adjusted rows with 3 covariates. |
| Identification strategy | pass | Selected Regression-adjusted experiment from ABT data structure experiment_adjusted. |
| Diagnostics | pass | Max standardized mean difference across numeric covariates: 0.075.; Pre-period placebo gap: 0.000.; Treated/control overlap score: 0.880.; Data structure: experiment_adjusted. |
| Uncertainty communication | pass | Bootstrap 95% interval: -0.051 to 0.116. |

## Diagnostic Metrics

- Max standardized mean difference: 0.075
- Pretrend gap: 0.000
- Placebo effect: 0.000
- Overlap score: 0.880
- Passed diagnostics: balance=pass, pretrend=pass, placebo=pass, overlap=pass

## Post-Estimation Follow-Up

- Summary: Triggered 4 follow-up action(s): power_mde_check, subgroup_hte_scan, exposure_compliance_check, outcome_window_sensitivity. These are hypotheses to test, not causal explanations.
- power_mde_check: priority 1; Quantify whether the study was powered to detect business-relevant effects before interpreting a null estimate. Claim limit: Do not interpret a null estimate as no effect until detectable effect size is compared with business MDE.
- subgroup_hte_scan: priority 2; Check whether the average effect masks larger effects for pre-treatment segments. Claim limit: Treat subgroup findings as exploratory unless pre-specified or corrected for multiple testing.
- exposure_compliance_check: priority 3; A null intent-to-treat effect can happen when assigned units did not actually receive or engage with treatment. Claim limit: Do not attribute a null effect to weak treatment content until exposure or compliance is checked.
- outcome_window_sensitivity: priority 4; Test whether the selected outcome window is too short, too long, or misaligned with expected behavioral response. Claim limit: Window sensitivity is exploratory unless the primary outcome window was pre-specified.

## Reviewer Checklist

- Is the treatment definition concrete and aligned with the decision?
- Is the outcome metric and analysis window decision-relevant?
- Does the ABT grain match the causal unit?
- Are controls measured before treatment and free of leakage?
- Is there interference, spillover, or contamination risk?
- Are diagnostics strong enough for the reported claim strength?
- Are post-estimation deep dives clearly labeled as exploratory?
