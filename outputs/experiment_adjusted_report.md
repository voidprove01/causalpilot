Causal conclusion

Question: Did onboarding email variant B increase 14-day activation after adjusting for signup covariates?

Decision: decide whether to continue, revise, or stop.

Finding: email_variant_b increased activated_14d by 0.0 units (95% interval: -0.1 to 0.1).

Design: Regression-adjusted experiment. Selected Regression-adjusted experiment from ABT data structure experiment_adjusted.

Estimator: regression_adjusted_experiment.

Reliability: causal, assumptions documented. All required gates passed.

Key diagnostics:
- Max standardized mean difference: 0.075
- Pretrend gap: 0.000
- Placebo effect: 0.000
- Overlap score: 0.880

Post-estimation follow-up:
- power_mde_check: Quantify whether the study was powered to detect business-relevant effects before interpreting a null estimate.
- subgroup_hte_scan: Check whether the average effect masks larger effects for pre-treatment segments.
- exposure_compliance_check: A null intent-to-treat effect can happen when assigned units did not actually receive or engage with treatment.
