Causal conclusion

Question: Did the regional loyalty discount rollout increase weekly repeat purchase rate in the treated region?

Decision: decide whether to continue, revise, or stop.

Finding: discount campaign exposure increased repeat_purchase_rate by 3.4 percentage points (95% interval: 3.1 to 3.8).

Design: Synthetic control. Selected Synthetic control from ABT data structure aggregate_panel.

Estimator: synthetic_control.

Reliability: causal, assumptions documented. All required gates passed.

Key diagnostics:
- Max standardized mean difference: 0.023
- Pretrend gap: 0.023
- Placebo effect: 0.003
- Overlap score: 5.000

Post-estimation follow-up:
- outcome_window_sensitivity: Test whether the selected outcome window is too short, too long, or misaligned with expected behavioral response.
