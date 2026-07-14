# Causal Reasoning Workflow

Causalpilot separates agentic orchestration from causal evidence gates. Each stage produces a structured artifact, and later stages are not allowed to make stronger claims than the artifacts support.

```mermaid
flowchart LR
    Q["Stakeholder question"] --> F["Formulation Agent"]
    F --> S["StudyDraft: candidates, ambiguity, questions"]
    S --> C{"Can estimate?"}
    C -->|"No"| CQ["Clarifying questions"]
    CQ --> CR{"Stakeholder can clarify?"}
    CR -->|"No"| SC["Scoping / metric discovery"]
    CR -->|"Yes"| F
    C -->|"Yes"| D["Warehouse Discovery Agent"]
    D --> W["WarehouseProfile: tables, keys, grain, join paths"]
    W --> A["ABT Builder Agent"]
    A --> P["ABTPlan: joins, aggregation, leakage checks"]
    P --> M["Materialized ABT"]
    M --> I["Identification strategy"]
    I --> E["Estimation"]
    E --> X["Diagnostics"]
    X --> G["Reliability gates"]
    G --> H["Post-estimation deep dive"]
    G --> R["Stakeholder report"]
    G --> B["Block unsupported causal claims"]
```

## Formulation Agent Contract

The formulation agent is the only layer that interprets vague stakeholder language. It does not estimate effects and it is not allowed to produce causal conclusions.

`StudyDraft` includes:

| Field | Purpose |
| --- | --- |
| `*_candidates` | Candidate treatment/outcome/population/time/unit/decision values with confidence and evidence |
| `ambiguity_flags` | Missing or low-confidence causal fields |
| `clarifying_questions` | Questions to ask before analysis continues |
| `causal_claim_risk` | Reasons causal language is risky or blocked |
| `can_estimate` | Deterministic gate used before estimator routing |
| `blocked_reason` | Why the workflow refused to proceed after ambiguity or unsafe claim risk |
| `scoping_recommendations` | Next steps when the stakeholder cannot define treatment, outcome, population, or window |

Current gate:

```text
treatment confidence >= 0.75
outcome confidence >= 0.75
population confidence >= 0.60
unit confidence >= 0.60
causal claim risk != high
```

The main runtime uses OpenAI-backed providers for formulation and strategy planning. The provider interface remains swappable so offline tests can use deterministic fake or rule-based providers without spending API calls. Regardless of provider, local validation recomputes the estimation gate and blocks unsupported causal claims.

If clarification fails, the formulation layer fails closed. For example, if the agent asks how to define merchant harm and the stakeholder says they do not know, `FormulationAgent.refine()` marks the draft as `blocked`, keeps `can_estimate=false`, and recommends a scoping pass to profile candidate metrics and require human approval before causal estimation.

## Warehouse Discovery Contract

The warehouse discovery layer treats the warehouse as a set of related business tables rather than one pre-cleaned dataframe.

It emits:

| Artifact | Purpose |
| --- | --- |
| `TableProfile` | Row count, grain, primary key candidates, foreign key candidates, time fields, semantic column roles |
| `JoinPath` | Candidate table joins inferred from shared keys |
| `WarehouseProfile` | Full multi-table profile consumed by the ABT builder |
| `ABTPlan` | Unit, treatment source, outcome definition, covariate sources, join plan, aggregation plan, leakage checks |

The current ecommerce demo constructs customer-level ABTs from `customers`, `orders`, `discount_eligibility`, `marketing_events`, and `merchants`. Pre-treatment covariates only use records before `treatment_week`; outcomes only use records in the post-treatment window.

## Estimator Coverage

| Stage input | Required structure | Strategy | Current estimator |
| --- | --- | --- | --- |
| Panel rollout data | Unit id, time, treatment timing, pre/post outcome | Difference-in-differences | Treated-control pre/post delta |
| Experiment data | Randomized assignment, outcome, analysis unit | Randomized experiment | Difference in means |
| Experiment data with covariates | Randomized assignment plus pre-treatment covariates | Regression-adjusted experiment | Treatment coefficient from adjusted outcome regression |
| Cross-sectional observational data | Treatment, outcome, pre-treatment covariates | Nearest-neighbor matching | Matched treated-control outcome difference |
| Cross-sectional observational data with measured confounders | Treatment, outcome, pre-treatment covariates | Regression-adjusted observational | Treatment coefficient from adjusted outcome regression |
| Aggregate panel data | One treated unit, multiple untreated donor units, long pre-period | Synthetic control | Donor-weighted counterfactual |
| Aggregate time series | One treated series, control covariates, clear intervention date | Bayesian structural time series | CausalImpact-style counterfactual forecast |

## Guardrails

- No causal claim without a treatment, outcome, unit, population, estimand, and comparison contrast.
- No estimation when a stakeholder cannot define the causal estimand after clarification.
- No estimation without an analytical base table appropriate to the declared data structure.
- No difference-in-differences claim without pre-period checks.
- No matching claim without covariate balance and overlap checks.
- No regression-adjusted observational claim without pre-treatment covariates and overlap checks.
- No experiment claim without assignment and arm-balance checks.
- No synthetic-control claim without donor pool size and pre-period fit checks.
- No aggregate time-series claim without enough pre-period history and stable control covariates.
- No stakeholder-facing conclusion without uncertainty intervals.
- If diagnostics fail, the report switches from causal language to association language.
- If effects are null, uncertain, or diagnostics fail, the post-estimation layer recommends testable follow-up analyses such as power/MDE checks, subgroup HTE scans, exposure/compliance checks, and outcome-window sensitivity.
