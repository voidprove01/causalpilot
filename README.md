# Causalpilot

Causalpilot is a portfolio project for a production-aware agentic causal analytics workflow. It turns ambiguous stakeholder questions into structured causal studies, discovers data from a simulated ecommerce warehouse, builds leakage-aware analytical base tables, routes to an appropriate estimator, runs diagnostics, and generates reliability-aware reports.

The project is intentionally dependency-light so reviewers can inspect the full workflow quickly. The main runtime is LLM-first, but not LLM-only: OpenAI-backed formulation and strategy-planning agents generate structured artifacts, while local schema validation, causal guardrails, diagnostics, and estimators decide what the system is allowed to claim.

## Resume-Ready Summary

- Built **Causalpilot**, an AI-assisted causal analytics agent that turns ambiguous business questions into structured causal study plans with auditable reliability gates.
- Implemented an agentic workflow with schema-constrained LLM calls, deterministic routing, warehouse discovery, ABT construction, diagnostics, and stakeholder reporting.
- Supported multiple causal designs including experiments, DiD, matching, regression adjustment, synthetic control, and CausalImpact-style time-series analysis.

## Why This Project Exists

Real causal analytics rarely starts with a clean dataframe and a perfectly specified question. A stakeholder may ask, "Did this campaign work?", while the relevant evidence is spread across customers, orders, eligibility, merchant, and event tables.

Causalpilot models that workflow:

```text
Stakeholder question
  -> FormulationAgent
  -> WarehouseDiscoveryAgent
  -> ABTBuilderAgent
  -> Strategy/Estimator routing
  -> Diagnostics and reliability gates
  -> Stakeholder report
```

The key design principle is that AI can help formulate and plan a causal study, but deterministic gates decide whether estimation and causal language are allowed.

## Why Not Just Prompt an LLM?

A single LLM call can produce a fluent answer, but it is hard to trust in a causal analytics setting because the model can skip problem formulation, invent data availability, choose an unsupported method, ignore failed diagnostics, or overstate a causal conclusion. Causalpilot is designed around the opposite contract: the LLM can propose, but the workflow must verify.

| Risk in direct LLM analysis | Causalpilot design response |
| --- | --- |
| Ambiguous stakeholder question becomes a confident answer | `FormulationAgent` must extract treatment, outcome, unit, population, time window, estimand, and comparison before estimation |
| Model assumes data exists or silently changes the analysis grain | `WarehouseDiscoveryAgent` profiles tables, keys, grain, time fields, and join paths before ABT construction |
| Leakage from post-treatment variables enters the model | `ABTBuilderAgent` separates treatment timing, pre-treatment covariates, and post-treatment outcomes |
| Method choice depends on loose narrative reasoning | Strategy routing is constrained to implemented estimators and validated against the observed data structure |
| Failed assumptions are hidden inside prose | Diagnostics and reliability gates are stored as structured artifacts and shown in review packets |
| Report overclaims causality | Stakeholder reports downgrade to association language when gates fail |
| Results are hard to debug or evaluate | Each stage writes typed JSON/Markdown artifacts, and evaluation fixtures test formulation and strategy-routing behavior |

This is the core signal of the project: it demonstrates how to wrap LLM reasoning in a controlled analytical system instead of treating the model response as the final product.

## What It Demonstrates

- Formulation of vague business questions into structured `StudyDraft` artifacts.
- Ambiguity flags, candidate fields, clarification questions, causal claim risk, and deterministic `can_estimate` gates.
- Fail-closed clarification handling when stakeholders cannot define treatment, outcome, population, or time window after follow-up.
- Multi-table ecommerce warehouse simulation with customers, merchants, orders, discount eligibility, and marketing events.
- Warehouse discovery over table grain, primary keys, foreign keys, time fields, treatment candidates, outcome candidates, and join paths.
- Leakage-aware ABT planning with pre-treatment aggregation and post-treatment outcome windows.
- Strategy routing across individual-level, panel, experiment, aggregate-panel, and aggregate time-series settings.
- Baseline and regression-adjusted estimators for randomized and observational settings.
- Optional DoWhy/EconML integration adapters for production-grade estimation and refutation.
- Diagnostics for balance, overlap, pre-period fit, placebo/pretrend behavior, and uncertainty.
- MVP post-estimation deep-dive recommendations for null or uncertain effects, including power/MDE, subgroup HTE, exposure, and outcome-window checks.
- Human-readable causal review packets that summarize assumptions, ABT construction, diagnostics, gates, and follow-up actions for expert review.
- Reliability-aware reporting that blocks unsupported causal claims.
- A lightweight browser UI for non-technical stakeholders.

## Agent Architecture

| Layer | Agentic/engineering role | Control mechanism | Output |
| --- | --- | --- | --- |
| `FormulationAgent` | Uses LLM reasoning to convert stakeholder language into causal candidates and clarification needs | Strict schema, confidence thresholds, fail-closed `can_estimate` gate | `StudyDraft` |
| `WarehouseDiscoveryAgent` | Profiles multi-table warehouse structure, keys, grain, and join paths | Deterministic table profiling and join validation | `WarehouseProfile` |
| `ABTBuilderAgent` | Plans and materializes a leakage-aware analytical base table | Treatment/outcome window checks and pre-treatment covariate rules | `ABTPlan`, `AnalyticalBaseTable` |
| Strategy routing | Selects identification strategy from data structure and assignment mechanism | Supported-estimator registry and validation against ABT structure | `IdentificationStrategy` |
| Estimator layer | Runs transparent dependency-free estimators | Local implementation with explicit estimand and assumptions | `Estimate` |
| Diagnostics gates | Validates assumptions, overlap, fit, and uncertainty | Reliability gate before stakeholder-facing causal language | `Diagnostics`, `ReliabilityGate` |
| Reporting layer | Communicates effect estimates with claim-strength limits | Causal-language downgrade and human-readable review packet | stakeholder report |

The architecture is intentionally policy-led rather than fully autonomous. LLM calls handle semantic interpretation; deterministic tools handle state transitions, estimator eligibility, diagnostics, and claim boundaries. That makes the workflow easier to evaluate, debug, and extend than a free-form ReAct-style analyst loop.

## Supported Study Types

| Data structure | Example question | Strategy | Estimator |
| --- | --- | --- | --- |
| Panel data | Did a staggered loyalty discount rollout increase repeat purchase? | Difference-in-differences | Treated-control pre/post delta |
| Experiment data | Did onboarding email variant B increase activation? | Randomized experiment | Difference in means |
| Experiment data with covariates | Did variant B increase activation after adjustment? | Regression-adjusted experiment | Treatment coefficient from adjusted outcome regression |
| Cross-sectional observational data | Did white-glove onboarding increase conversion? | Matching | Nearest-neighbor matching |
| Cross-sectional observational data with confounder controls | Did onboarding increase conversion after lead-quality adjustment? | Regression-adjusted observational | Treatment coefficient from adjusted outcome regression |
| Aggregate panel data | Did one treated region improve after rollout? | Synthetic control | Donor-weighted counterfactual |
| Aggregate time series | Did a sitewide campaign increase GMV? | BSTS / CausalImpact style | Pre-period counterfactual forecast |

## Quickstart

Run the full demo:

```bash
export OPENAI_API_KEY="your_api_key_here"
export CAUSALPILOT_OPENAI_MODEL="gpt-5.5"
python -m causal_agent.run_demo
```

Run tests:

```bash
python -m unittest discover -s tests
```

Run agent evaluation:

```bash
export OPENAI_API_KEY="your_api_key_here"
python -m causal_agent.run_evals
```

For offline unit tests or CI, use the deterministic provider:

```bash
CAUSALPILOT_PROVIDER=rule_based python -m causal_agent.run_demo
CAUSALPILOT_PROVIDER=rule_based python -m causal_agent.run_evals
```

Open the UI:

```bash
python -m http.server 4173
```

Then open `http://127.0.0.1:4173` and click **Load agent result**.

## OpenAI-Backed Providers

The primary demo expects an OpenAI API key. The LLM is used for formulation and strategy planning: turning stakeholder language into structured causal artifacts, recommending a supported identification strategy, and producing assumptions, diagnostics, fallback language, and claim limits.

```bash
export OPENAI_API_KEY="your_api_key_here"
export CAUSALPILOT_OPENAI_MODEL="gpt-5.5"
```

You can instantiate the OpenAI providers directly in Python:

```python
from causal_agent import (
    FormulationAgent,
    FormulationRequest,
    OpenAIFormulationProvider,
)

agent = FormulationAgent(provider=OpenAIFormulationProvider())
draft = agent.draft(
    FormulationRequest(
        user_question="这个补贴活动到底有没有用？",
        business_context="ecommerce loyalty campaign",
        available_fields=["customer_id", "discount_eligible", "repeat_purchase", "revenue_per_customer"],
    )
)
```

OpenAI is used only to produce structured planning artifacts. Local code still validates the schema, recomputes `can_estimate`, routes only to implemented estimators, and blocks unsupported causal claims. The rule-based provider remains available only for offline tests and reproducible CI by setting `CAUSALPILOT_PROVIDER=rule_based`.

## Optional Causal Library Integrations

The default workflow keeps dependency-free estimators so the project is easy to inspect and run. For production-style extensions, Causalpilot includes optional adapters for mature causal libraries:

```bash
pip install -e ".[causal]"
```

Available adapters:

| Adapter | Value added | File |
| --- | --- | --- |
| EconML `LinearDML` | ML-based nuisance models, confidence intervals, and a more realistic path for high-dimensional observational controls | `causal_agent/integrations/econml_estimators.py` |
| DoWhy refuters | Graph-style identification plus placebo, subset, and random-common-cause refutation checks | `causal_agent/integrations/dowhy_refuters.py` |

Example:

```python
from causal_agent.integrations import run_dowhy_refutation, run_econml_dml_estimator
from causal_agent.workflow import build_regression_adjusted_cross_sectional_abt, generate_cross_sectional_data

abt = build_regression_adjusted_cross_sectional_abt(generate_cross_sectional_data())
estimate = run_econml_dml_estimator(abt)
refutation = run_dowhy_refutation(abt)
```

These adapters are intentionally outside the default estimator registry. The local estimators remain the auditable baseline; optional libraries provide production-grade estimation and robustness checks when the environment supports them.

## Generated Artifacts

Running the demo writes:

- `outputs/formulation_examples.json`
- `outputs/warehouse_profile.json`
- `outputs/abt_plan.json`
- `outputs/materialized_abt.json`
- `outputs/strategy_plan_examples.json`
- `outputs/panel_study.json` and `outputs/panel_report.md`
- `outputs/experiment_study.json` and `outputs/experiment_report.md`
- `outputs/experiment_adjusted_study.json` and `outputs/experiment_adjusted_report.md`
- `outputs/cross_sectional_study.json` and `outputs/cross_sectional_report.md`
- `outputs/cross_sectional_adjusted_study.json` and `outputs/cross_sectional_adjusted_report.md`
- `outputs/aggregate_panel_study.json` and `outputs/aggregate_panel_report.md`
- `outputs/time_series_study.json` and `outputs/time_series_report.md`
- `outputs/demo_study.json` and `outputs/demo_report.md`, kept as the default UI artifact
- `outputs/*_review_packet.md`, human-readable technical review packets for expert audit

Running the evaluation harness writes:

- `outputs/evaluation_report.json`
- `outputs/evaluation_report.md`

## Project Structure

```text
causal_agent/
  formulation.py          Stakeholder question formulation agent
  warehouse.py            Synthetic multi-table ecommerce warehouse
  warehouse_discovery.py  Table profiling, semantic discovery, join paths
  abt_builder.py          Leakage-aware ABT planning and materialization
  estimators.py           DiD, experiment, matching, regression-adjusted,
                          synthetic control, and BSTS-style estimators
  integrations/           Optional DoWhy/EconML adapters
  post_estimation.py      Post-estimation deep-dive recommendation agent
  review_packet.py        Human-readable causal study review packet renderer
  models.py               Typed study artifacts
  workflow.py             End-to-end causal workflow
  providers.py            LLM-first provider factories and offline fallback
  evaluation.py           Strategy-routing evaluation harness
  run_evals.py            Evaluation CLI entry point
  run_demo.py             CLI entry point
evals/
  formulation_cases.json  Golden cases for formulation and clarification evaluation
  strategy_cases.json     Golden cases for method-selection evaluation
tests/
  test_evaluation.py
  test_formulation.py
  test_warehouse.py
  test_workflow.py
docs/
  workflow.md             Architecture and guardrails
outputs/
  *_study.json            Generated machine-readable study artifacts
  *_report.md             Generated stakeholder reports
index.html                Static UI
app.js                    UI workflow and report gate logic
styles.css                Responsive application styling
```

## Current Scope

This is a local, reproducible demo rather than a production analytics platform. The default estimators are dependency-free educational implementations meant to make the workflow auditable. The optional DoWhy/EconML adapters show where production-grade estimation, refutation, and robustness checks would plug into the same workflow.

Planned extensions:

- CSV or database ingestion instead of synthetic data generation.
- Doubly robust / AIPW estimators with propensity diagnostics in the optional integration layer.
- More complete event-study and placebo diagnostics.
- LLM-as-judge and human-scored evaluation for report quality.
- UI views for warehouse discovery, ABT plans, and estimator comparisons.
