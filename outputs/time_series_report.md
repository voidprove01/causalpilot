Causal conclusion

Question: Did the sitewide merchandising campaign increase weekly GMV after launch?

Decision: decide whether to continue, revise, or stop.

Finding: candidate business intervention increased business success metric by 11,730.6 units (95% interval: 10,095.2 to 13,366.0).

Design: Bayesian structural time series. Selected Bayesian structural time series from ABT data structure time_series.

Estimator: bsts_causal_impact.

Reliability: causal, assumptions documented. All required gates passed.

Key diagnostics:
- Max standardized mean difference: 0.018
- Pretrend gap: 0.018
- Placebo effect: 0.006
- Overlap score: 2.000

Post-estimation follow-up:
- outcome_window_sensitivity: Test whether the selected outcome window is too short, too long, or misaligned with expected behavioral response.
