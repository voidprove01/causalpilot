"""Typed artifacts passed between causal workflow stages."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class FieldCandidate:
    field_name: str
    value: str
    confidence: float
    evidence: str
    source: str


@dataclass
class AmbiguityFlag:
    field_name: str
    severity: str
    message: str


@dataclass
class ClarifyingQuestion:
    field_name: str
    question: str
    why_it_matters: str
    options: list[str]


@dataclass
class CausalClaimRisk:
    risk_level: str
    reasons: list[str]
    blocked_claim_language: list[str]


@dataclass
class StudyDraft:
    raw_question: str
    draft_status: str
    treatment_candidates: list[FieldCandidate]
    outcome_candidates: list[FieldCandidate]
    population_candidates: list[FieldCandidate]
    time_window_candidates: list[FieldCandidate]
    unit_candidates: list[FieldCandidate]
    decision_candidates: list[FieldCandidate]
    ambiguity_flags: list[AmbiguityFlag]
    clarifying_questions: list[ClarifyingQuestion]
    causal_claim_risk: CausalClaimRisk
    recommended_next_action: str
    can_estimate: bool
    blocked_reason: str = ""
    scoping_recommendations: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ColumnProfile:
    name: str
    semantic_role: str
    data_type: str
    missingness: float
    distinct_count: int
    examples: list[Any]


@dataclass
class TableProfile:
    name: str
    row_count: int
    grain: str
    primary_key_candidates: list[str]
    foreign_key_candidates: list[str]
    time_fields: list[str]
    treatment_candidates: list[str]
    outcome_candidates: list[str]
    covariate_candidates: list[str]
    columns: list[ColumnProfile]


@dataclass
class JoinPath:
    left_table: str
    left_key: str
    right_table: str
    right_key: str
    relationship: str


@dataclass
class WarehouseProfile:
    tables: list[TableProfile]
    join_paths: list[JoinPath]
    notes: list[str]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ABTPlan:
    unit: str
    base_table: str
    treatment_source: str
    treatment_definition: str
    outcome_source: str
    outcome_definition: str
    covariate_sources: dict[str, list[str]]
    join_plan: list[str]
    aggregation_plan: list[str]
    leakage_checks: list[str]
    readiness_checks: dict[str, bool]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class StrategyPlan:
    data_structure: str
    recommended_strategy: str
    estimator: str
    reasoning_summary: str
    required_assumptions: list[str]
    required_diagnostics: list[str]
    fallback_strategy: str
    claim_language_limit: str
    plan_confidence: float
    validation_errors: list[str] = field(default_factory=list)
    is_valid: bool = False

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class BusinessQuestion:
    raw_question: str
    treatment: str
    outcome: str
    unit: str
    population: str
    decision: str
    estimand: str


@dataclass
class DataDiscovery:
    row_count: int
    fields: list[str]
    missingness: dict[str, float]
    candidate_treatment_fields: list[str]
    candidate_outcome_fields: list[str]
    candidate_time_fields: list[str]
    notes: list[str]


@dataclass
class AnalyticalBaseTable:
    rows: list[dict[str, Any]]
    data_structure: str
    unit_key: str
    treatment_key: str
    outcome_key: str
    covariate_keys: list[str]
    notes: list[str]


@dataclass
class IdentificationStrategy:
    name: str
    estimator: str
    rationale: str
    assumptions: list[str]
    estimand: str


@dataclass
class Estimate:
    effect: float
    ci_low: float
    ci_high: float
    treated_units: int
    control_units: int
    details: dict[str, Any]


@dataclass
class Diagnostics:
    max_standardized_mean_difference: float
    placebo_effect: float
    overlap_score: float
    pretrend_gap: float
    passed: dict[str, bool]
    notes: list[str]


@dataclass
class ReliabilityGate:
    label: str
    passed: bool
    evidence: str


@dataclass
class DeepDiveAction:
    action: str
    trigger: str
    rationale: str
    required_fields: list[str]
    priority: int
    claim_limit: str
    details: dict[str, Any] = field(default_factory=dict)


@dataclass
class PostEstimationReport:
    triggered: bool
    trigger_reasons: list[str]
    recommended_actions: list[DeepDiveAction]
    summary: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class StudyResult:
    question: BusinessQuestion
    data_discovery: DataDiscovery
    abt: AnalyticalBaseTable
    strategy: IdentificationStrategy
    estimate: Estimate
    diagnostics: Diagnostics
    reliability_gates: list[ReliabilityGate] = field(default_factory=list)
    claim_strength: str = "blocked"
    stakeholder_report: str = ""
    post_estimation: PostEstimationReport | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)
