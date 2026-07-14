Causal conclusion

Question: Did white-glove onboarding increase first-month paid conversion after adjusting for lead quality?

Decision: decide whether to continue, revise, or stop.

Finding: white_glove_onboarding increased paid_conversion_30d by 1.8 percentage points (95% interval: -8.1 to 12.3).

Design: Regression-adjusted observational. Selected Regression-adjusted observational from ABT data structure cross_sectional_adjusted.

Estimator: regression_adjusted_observational.

Reliability: causal, assumptions documented. All required gates passed.

Key diagnostics:
- Max standardized mean difference: 0.040
- Pretrend gap: 0.000
- Placebo effect: 0.000
- Overlap score: 0.795

Post-estimation follow-up:
- power_mde_check: Quantify whether the study was powered to detect business-relevant effects before interpreting a null estimate.
- subgroup_hte_scan: Check whether the average effect masks larger effects for pre-treatment segments.
