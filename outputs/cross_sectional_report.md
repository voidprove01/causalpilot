Causal conclusion

Question: Did white-glove onboarding increase first-month paid conversion among qualified leads?

Decision: decide whether to continue, revise, or stop.

Finding: white_glove_onboarding increased paid_conversion_30d by 0.9 percentage points (95% interval: -8.5 to 9.0).

Design: Nearest-neighbor matching. Selected Nearest-neighbor matching from ABT data structure cross_sectional.

Estimator: nearest_neighbor_matching.

Reliability: causal, assumptions documented. All required gates passed.

Key diagnostics:
- Max standardized mean difference: 0.040
- Pretrend gap: 0.000
- Placebo effect: 0.000
- Overlap score: 0.795

Post-estimation follow-up:
- power_mde_check: Quantify whether the study was powered to detect business-relevant effects before interpreting a null estimate.
- subgroup_hte_scan: Check whether the average effect masks larger effects for pre-treatment segments.
