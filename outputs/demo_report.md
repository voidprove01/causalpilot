Causal conclusion

Question: Did the loyalty discount launched in March increase repeat purchases among active customers?

Decision: decide whether to continue, revise, or stop.

Finding: discount_eligible increased repeat_purchase by 9.9 percentage points (95% interval: 2.9 to 17.0).

Design: Difference-in-differences. Selected Difference-in-differences from ABT data structure panel.

Estimator: difference_in_differences.

Reliability: causal, assumptions documented. All required gates passed.

Key diagnostics:
- Max standardized mean difference: 0.029
- Pretrend gap: 0.015
- Placebo effect: 0.015
- Overlap score: 1.000

Post-estimation follow-up:
- subgroup_hte_scan: Check whether the average effect masks larger effects for pre-treatment segments.
