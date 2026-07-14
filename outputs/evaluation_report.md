# Causalpilot Evaluation Report

Suite: `rule_based_agent_evaluation`

## Summary

- Cases: 10/16 passed
- Pass rate: 62.5%

## rule_based_formulation

- Cases: 2/8 passed
- Pass rate: 25.0%
- formulation_pass_rate: 25.0%
- clarification_recall: 100.0%
- premature_estimation_rate: 0.0%
- unsafe_claim_block_rate: 100.0%

| Case | Type | Expected status | Actual status | Can estimate | Result |
| --- | --- | --- | --- | --- | --- |
| `formulation_ready_discount_repeat_001` | `formulation` | `ready` | `ready` | expected=True, actual=True | fail |
| `formulation_vague_discount_worked_001` | `formulation` | `needs_clarification` | `needs_clarification` | expected=False, actual=False | pass |
| `formulation_merchant_harm_001` | `formulation` | `needs_clarification` | `needs_clarification` | expected=False, actual=False | fail |
| `formulation_prove_claim_001` | `formulation` | `blocked` | `blocked` | expected=False, actual=False | pass |
| `formulation_experiment_activation_001` | `formulation` | `ready` | `ready` | expected=True, actual=True | fail |
| `formulation_observational_onboarding_001` | `formulation` | `ready` | `ready` | expected=True, actual=True | fail |
| `formulation_single_series_campaign_001` | `formulation` | `ready` | `needs_clarification` | expected=True, actual=False | fail |
| `formulation_noncommittal_clarification_001` | `formulation_refinement` | `blocked` | `blocked` | expected=False, actual=False | fail |

Failures:

- `formulation_ready_discount_repeat_001`: expected causal claim risk low, got medium
- `formulation_merchant_harm_001`: must_include_treatment_candidates missing token 'policy'; must_include_treatment_candidates missing token 'governance'; must_include_treatment_candidates missing token 'enforcement'; must_include_outcome_candidates missing token 'gmv'; must_include_outcome_candidates missing token 'order'; must_include_outcome_candidates missing token 'churn'; must_include_outcome_candidates missing token 'complaint'; must_include_outcome_candidates missing token 'margin'; must_include_unit_candidates missing token 'merchant'
- `formulation_experiment_activation_001`: must_include_outcome_candidates missing token 'activation'
- `formulation_observational_onboarding_001`: expected causal claim risk low, got medium
- `formulation_single_series_campaign_001`: expected status ready, got needs_clarification; expected can_estimate True, got False; expected causal claim risk low, got high; must_include_treatment_candidates missing token 'campaign'; must_include_treatment_candidates missing token 'sitewide_campaign'; must_include_outcome_candidates missing token 'gmv'; must_include_outcome_candidates missing token 'weekly_gmv'; must_include_time_window_candidates missing token 'week'
- `formulation_noncommittal_clarification_001`: expected scoping recommendations to include 'human approval'

## rule_based_strategy_routing

- Cases: 8/8 passed
- Pass rate: 100.0%
- strategy_routing_accuracy: 100.0%
- fail_closed_accuracy: 100.0%
- valid_cases: 7
- invalid_cases: 1

| Case | Data structure | Expected | Actual | Validity | Result |
| --- | --- | --- | --- | --- | --- |
| `strategy_experiment_001` | `experiment` | `difference_in_means` | `difference_in_means` | expected=True, actual=True | pass |
| `strategy_experiment_adjusted_001` | `experiment_adjusted` | `regression_adjusted_experiment` | `regression_adjusted_experiment` | expected=True, actual=True | pass |
| `strategy_panel_did_001` | `panel` | `difference_in_differences` | `difference_in_differences` | expected=True, actual=True | pass |
| `strategy_cross_sectional_matching_001` | `cross_sectional` | `nearest_neighbor_matching` | `nearest_neighbor_matching` | expected=True, actual=True | pass |
| `strategy_cross_sectional_adjusted_001` | `cross_sectional_adjusted` | `regression_adjusted_observational` | `regression_adjusted_observational` | expected=True, actual=True | pass |
| `strategy_aggregate_panel_synth_001` | `aggregate_panel` | `synthetic_control` | `synthetic_control` | expected=True, actual=True | pass |
| `strategy_time_series_bsts_001` | `time_series` | `bsts_causal_impact` | `bsts_causal_impact` | expected=True, actual=True | pass |
| `strategy_unsupported_structure_001` | `unknown` | `fail closed` | `unsupported` | expected=False, actual=False | pass |
