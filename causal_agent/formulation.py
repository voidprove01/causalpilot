"""Formulation agent for stakeholder-native causal questions.

This module deliberately separates ambiguous-language handling from estimation.
The main runtime uses an LLM-backed provider, while the gate that decides
whether estimation is allowed remains deterministic.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any
from typing import Protocol

from .models import (
    AmbiguityFlag,
    CausalClaimRisk,
    ClarifyingQuestion,
    FieldCandidate,
    StudyDraft,
)
from .openai_client import OpenAIResponsesJSONClient


MIN_CORE_CONFIDENCE = 0.75
MIN_CONTEXT_CONFIDENCE = 0.60


@dataclass
class FormulationRequest:
    user_question: str
    business_context: str = ""
    available_fields: list[str] | None = None


@dataclass
class FormulationRefinementRequest:
    prior_draft: StudyDraft
    stakeholder_response: str
    available_fields: list[str] | None = None


class FormulationProvider(Protocol):
    def draft(self, request: FormulationRequest) -> StudyDraft:
        """Return candidate causal interpretations for a stakeholder question."""


class RuleBasedFormulationProvider:
    """Dependency-free provider that mimics the contract expected from an LLM."""

    def draft(self, request: FormulationRequest) -> StudyDraft:
        question = request.user_question.strip()
        lower_question = question.lower()
        fields = request.available_fields or []
        field_text = " ".join(fields).lower()
        context = request.business_context.lower()

        treatment_candidates = self._treatment_candidates(lower_question, context, fields)
        outcome_candidates = self._outcome_candidates(lower_question, context, fields)
        population_candidates = self._population_candidates(lower_question, context, fields)
        time_window_candidates = self._time_window_candidates(lower_question, fields)
        unit_candidates = self._unit_candidates(field_text, context)
        decision_candidates = self._decision_candidates(lower_question, context)
        ambiguity_flags = self._ambiguity_flags(
            treatment_candidates,
            outcome_candidates,
            population_candidates,
            time_window_candidates,
            unit_candidates,
            decision_candidates,
        )
        causal_claim_risk = self._causal_claim_risk(lower_question, ambiguity_flags)
        clarifying_questions = self._clarifying_questions(
            ambiguity_flags,
            outcome_candidates,
            causal_claim_risk,
        )
        can_estimate = formulation_can_estimate(
            treatment_candidates=treatment_candidates,
            outcome_candidates=outcome_candidates,
            population_candidates=population_candidates,
            unit_candidates=unit_candidates,
            causal_claim_risk=causal_claim_risk,
        )
        draft_status = "ready" if can_estimate else "needs_clarification"
        if _asks_to_prove(lower_question, question):
            draft_status = "blocked"
            can_estimate = False
        return StudyDraft(
            raw_question=question,
            draft_status=draft_status,
            treatment_candidates=treatment_candidates,
            outcome_candidates=outcome_candidates,
            population_candidates=population_candidates,
            time_window_candidates=time_window_candidates,
            unit_candidates=unit_candidates,
            decision_candidates=decision_candidates,
            ambiguity_flags=ambiguity_flags,
            clarifying_questions=clarifying_questions,
            causal_claim_risk=causal_claim_risk,
            recommended_next_action=(
                "Proceed to data discovery and design selection."
                if can_estimate
                else "Ask clarification before data discovery or estimation."
            ),
            can_estimate=can_estimate,
            blocked_reason="",
            scoping_recommendations=[],
        )

    def _treatment_candidates(
        self,
        question: str,
        context: str,
        fields: list[str],
    ) -> list[FieldCandidate]:
        if "discount" in question or "折扣" in question or "coupon" in question:
            return [
                FieldCandidate(
                    "treatment",
                    _best_field(fields, ["discount_eligible", "discount", "coupon"]) or "discount campaign exposure",
                    0.86,
                    "The question mentions a discount or coupon intervention.",
                    "user_question",
                )
            ]
        if "onboarding" in question or "入职" in question or "引导" in question:
            return [
                FieldCandidate(
                    "treatment",
                    _best_field(fields, ["onboarding", "variant"]) or "onboarding treatment",
                    0.82,
                    "The question names onboarding as the intervention.",
                    "user_question",
                )
            ]
        if "variant" in question or "experiment" in question or "ab" in question or "a/b" in question:
            return [
                FieldCandidate(
                    "treatment",
                    _best_field(fields, ["variant", "treatment"]) or "experiment variant assignment",
                    0.82,
                    "The question refers to an experiment or variant.",
                    "user_question",
                )
            ]
        if context:
            return [
                FieldCandidate(
                    "treatment",
                    "candidate business intervention",
                    0.48,
                    "Business context exists, but the intervention is not explicit.",
                    "business_context",
                )
            ]
        return []

    def _outcome_candidates(
        self,
        question: str,
        context: str,
        fields: list[str],
    ) -> list[FieldCandidate]:
        candidates: list[FieldCandidate] = []
        if "repeat" in question or "复购" in question:
            candidates.append(
                FieldCandidate(
                    "outcome",
                    _best_field(fields, ["repeat_purchase", "repeat"]) or "repeat purchase rate",
                    0.88,
                    "The question explicitly mentions repeat purchase.",
                    "user_question",
                )
            )
        if "activation" in question or "激活" in question:
            candidates.append(
                FieldCandidate(
                    "outcome",
                    _best_field(fields, ["activated", "activation"]) or "activation rate",
                    0.86,
                    "The question explicitly mentions activation.",
                    "user_question",
                )
            )
        if "conversion" in question or "convert" in question or "转化" in question:
            candidates.append(
                FieldCandidate(
                    "outcome",
                    _best_field(fields, ["conversion", "converted"]) or "conversion rate",
                    0.86,
                    "The question explicitly mentions conversion.",
                    "user_question",
                )
            )
        if "retention" in question or "留存" in question:
            candidates.append(
                FieldCandidate(
                    "outcome",
                    _best_field(fields, ["retention", "retained"]) or "retention rate",
                    0.84,
                    "The question explicitly mentions retention.",
                    "user_question",
                )
            )
        if not candidates and ("work" in question or "有没有用" in question or "有效" in question):
            candidates.extend(
                [
                    FieldCandidate(
                        "outcome",
                        _best_field(fields, ["repeat_purchase", "retention"]) or "repeat purchase rate",
                        0.58,
                        "The phrase asks whether something worked, but the success metric is not specified.",
                        "available_fields",
                    ),
                    FieldCandidate(
                        "outcome",
                        _best_field(fields, ["revenue", "margin"]) or "revenue per customer",
                        0.46,
                        "Business value could also mean revenue or margin impact.",
                        "business_context",
                    ),
                ]
            )
        if not candidates and context:
            candidates.append(
                FieldCandidate(
                    "outcome",
                    "business success metric",
                    0.40,
                    "The business context suggests an outcome exists, but the metric is not stated.",
                    "business_context",
                )
            )
        return candidates

    def _population_candidates(self, question: str, context: str, fields: list[str]) -> list[FieldCandidate]:
        if "active customer" in question or "活跃用户" in question:
            return [
                FieldCandidate(
                    "population",
                    "active customers",
                    0.83,
                    "The population is explicitly stated.",
                    "user_question",
                )
            ]
        if "signup" in question or "new account" in question:
            return [
                FieldCandidate(
                    "population",
                    "new signups",
                    0.78,
                    "The question refers to signups or new accounts.",
                    "user_question",
                )
            ]
        if "lead" in question or "线索" in question:
            return [
                FieldCandidate(
                    "population",
                    "qualified leads",
                    0.76,
                    "The question refers to leads.",
                    "user_question",
                )
            ]
        return [
            FieldCandidate(
                "population",
                "eligible users or customers",
                0.55,
                "A likely population is inferred, but not stated by the stakeholder.",
                "business_context" if context else "user_question",
            )
        ]

    def _time_window_candidates(self, question: str, fields: list[str]) -> list[FieldCandidate]:
        if "14-day" in question or "14 day" in question or "14天" in question:
            return [FieldCandidate("time_window", "14 days", 0.86, "The question states a 14-day window.", "user_question")]
        if "30-day" in question or "30 day" in question or "30天" in question or "first-month" in question:
            return [FieldCandidate("time_window", "30 days", 0.84, "The question states a 30-day or first-month window.", "user_question")]
        if any(term in question for term in ["launched", "rolled out", "increase", "decrease"]) and any(
            field in fields for field in ["week", "date", "timestamp"]
        ):
            return [
                FieldCandidate(
                    "time_window",
                    "post-treatment analysis window from available time field",
                    0.64,
                    "The question implies a before/after intervention and time fields are available.",
                    "available_fields",
                )
            ]
        if any(field in fields for field in ["week", "date", "timestamp"]):
            return [FieldCandidate("time_window", "requires stakeholder confirmation", 0.45, "Time fields exist but the analysis window is not specified.", "available_fields")]
        return []

    def _unit_candidates(self, field_text: str, context: str) -> list[FieldCandidate]:
        if "customer_id" in field_text:
            return [FieldCandidate("unit", "customer", 0.86, "A customer_id field is available.", "available_fields")]
        if "account_id" in field_text:
            return [FieldCandidate("unit", "account", 0.86, "An account_id field is available.", "available_fields")]
        if "lead_id" in field_text:
            return [FieldCandidate("unit", "lead", 0.86, "A lead_id field is available.", "available_fields")]
        return [FieldCandidate("unit", "analysis unit unknown", 0.35, "No stable unit id is visible yet.", "available_fields" if field_text else "business_context")]

    def _decision_candidates(self, question: str, context: str) -> list[FieldCandidate]:
        if "scale" in question or "expand" in question or "roll out" in question:
            return [FieldCandidate("decision", "scale or expand the intervention", 0.78, "The question implies a rollout decision.", "user_question")]
        if "stop" in question or "ship" in question:
            return [FieldCandidate("decision", "ship, iterate, or stop", 0.72, "The question implies a product decision.", "user_question")]
        return [FieldCandidate("decision", "decide whether to continue, revise, or stop", 0.52, "The decision is inferred but not explicitly stated.", "business_context" if context else "user_question")]

    def _ambiguity_flags(
        self,
        treatment_candidates: list[FieldCandidate],
        outcome_candidates: list[FieldCandidate],
        population_candidates: list[FieldCandidate],
        time_window_candidates: list[FieldCandidate],
        unit_candidates: list[FieldCandidate],
        decision_candidates: list[FieldCandidate],
    ) -> list[AmbiguityFlag]:
        flags = []
        for field_name, candidates, threshold in [
            ("treatment", treatment_candidates, MIN_CORE_CONFIDENCE),
            ("outcome", outcome_candidates, MIN_CORE_CONFIDENCE),
            ("population", population_candidates, MIN_CONTEXT_CONFIDENCE),
            ("unit", unit_candidates, MIN_CONTEXT_CONFIDENCE),
            ("decision", decision_candidates, MIN_CONTEXT_CONFIDENCE),
        ]:
            if not candidates:
                flags.append(AmbiguityFlag(field_name, "high", f"{field_name} is missing."))
            elif candidates[0].confidence < threshold:
                severity = "high" if field_name in {"treatment", "outcome"} else "medium"
                flags.append(
                    AmbiguityFlag(
                        field_name,
                        severity,
                        f"{field_name} is inferred with low confidence ({candidates[0].confidence:.2f}).",
                    )
                )
        if not time_window_candidates or time_window_candidates[0].confidence < 0.60:
            flags.append(AmbiguityFlag("time_window", "medium", "Analysis window is not specified."))
        return flags

    def _clarifying_questions(
        self,
        ambiguity_flags: list[AmbiguityFlag],
        outcome_candidates: list[FieldCandidate],
        causal_claim_risk: CausalClaimRisk,
    ) -> list[ClarifyingQuestion]:
        questions = []
        if causal_claim_risk.risk_level == "high" and any(
            "prove" in reason.lower() for reason in causal_claim_risk.reasons
        ):
            return [
                ClarifyingQuestion(
                    "causal_claim",
                    "Do you want to test whether the program had an effect, rather than prove a predetermined claim?",
                    "The workflow can evaluate evidence, but it should not be used to rubber-stamp a causal conclusion.",
                    ["test the effect", "estimate directional evidence", "describe association only"],
                )
            ]
        flagged = {flag.field_name for flag in ambiguity_flags}
        if "outcome" in flagged:
            options = [candidate.value for candidate in outcome_candidates] or [
                "conversion rate",
                "repeat purchase rate",
                "retention rate",
                "revenue per user",
            ]
            questions.append(
                ClarifyingQuestion(
                    "outcome",
                    "When you say this worked, which business metric should define success?",
                    "Different outcomes imply different ABTs, assumptions, and estimators.",
                    options,
                )
            )
        if "treatment" in flagged:
            questions.append(
                ClarifyingQuestion(
                    "treatment",
                    "What exactly changed for the treated group?",
                    "Causal analysis needs a concrete intervention or exposure.",
                    ["campaign exposure", "eligibility", "product variant", "manual program assignment"],
                )
            )
        if "time_window" in flagged:
            questions.append(
                ClarifyingQuestion(
                    "time_window",
                    "What outcome window should be used after treatment starts?",
                    "The effect can change depending on whether the window is 7, 14, 30, or 90 days.",
                    ["7 days", "14 days", "30 days", "90 days"],
                )
            )
        if "population" in flagged:
            questions.append(
                ClarifyingQuestion(
                    "population",
                    "Which users or accounts should this decision apply to?",
                    "The estimand changes when the target population changes.",
                    ["all eligible users", "active customers", "new signups", "qualified leads"],
                )
            )
        return questions[:4]

    def _causal_claim_risk(self, question: str, ambiguity_flags: list[AmbiguityFlag]) -> CausalClaimRisk:
        high_flags = [flag for flag in ambiguity_flags if flag.severity == "high"]
        medium_flags = [flag for flag in ambiguity_flags if flag.severity == "medium"]
        if _asks_to_prove(question, question):
            return CausalClaimRisk(
                "high",
                ["The request asks to prove a causal claim rather than test it."],
                ["proved the effect", "guaranteed causality"],
            )
        if high_flags:
            return CausalClaimRisk(
                "high",
                [flag.message for flag in high_flags],
                ["the intervention caused improvement", "the campaign worked"],
            )
        if medium_flags:
            return CausalClaimRisk(
                "medium",
                [flag.message for flag in medium_flags],
                ["definitively caused", "fully explained the change"],
            )
        return CausalClaimRisk("low", [], [])


class OpenAIFormulationProvider:
    """LLM-backed formulation provider with local deterministic gate override."""

    def __init__(self, client: OpenAIResponsesJSONClient | None = None) -> None:
        self.client = client or OpenAIResponsesJSONClient()

    def draft(self, request: FormulationRequest) -> StudyDraft:
        payload = {
            "user_question": request.user_question,
            "business_context": request.business_context,
            "available_fields": request.available_fields or [],
        }
        data = self.client.create_json(
            system_prompt=(
                "You are the formulation agent for a causal analytics workflow. "
                "Convert ambiguous stakeholder language into candidate causal study fields. "
                "Do not make causal conclusions. Do not claim an effect. "
                "Surface ambiguity and ask clarifying questions when fields are underspecified."
            ),
            user_payload=payload,
            schema_name="study_draft",
            schema=study_draft_json_schema(),
        )
        draft = study_draft_from_dict(data, raw_question=request.user_question)
        can_estimate = formulation_can_estimate(
            treatment_candidates=draft.treatment_candidates,
            outcome_candidates=draft.outcome_candidates,
            population_candidates=draft.population_candidates,
            unit_candidates=draft.unit_candidates,
            causal_claim_risk=draft.causal_claim_risk,
        )
        if _asks_to_prove(request.user_question.lower(), request.user_question):
            can_estimate = False
            draft.draft_status = "blocked"
        else:
            draft.draft_status = "ready" if can_estimate else "needs_clarification"
        draft.can_estimate = can_estimate
        draft.recommended_next_action = (
            "Proceed to data discovery and design selection."
            if can_estimate
            else "Ask clarification before data discovery or estimation."
        )
        if can_estimate:
            draft.blocked_reason = ""
            draft.scoping_recommendations = []
        return draft


class FormulationAgent:
    def __init__(self, provider: FormulationProvider | None = None) -> None:
        self.provider = provider or RuleBasedFormulationProvider()

    def draft(self, request: FormulationRequest) -> StudyDraft:
        return self.provider.draft(request)

    def refine(self, request: FormulationRefinementRequest) -> StudyDraft:
        """Handle stakeholder clarification without allowing unsupported estimation."""

        if _is_noncommittal_clarification(request.stakeholder_response):
            return block_for_scoping(
                request.prior_draft,
                "Stakeholder could not define the causal estimand after clarification.",
                request.available_fields or [],
            )
        return self.provider.draft(
            FormulationRequest(
                user_question=f"{request.prior_draft.raw_question}\nClarification: {request.stakeholder_response}",
                business_context="stakeholder clarification response",
                available_fields=request.available_fields,
            )
        )


def formulation_can_estimate(
    treatment_candidates: list[FieldCandidate],
    outcome_candidates: list[FieldCandidate],
    population_candidates: list[FieldCandidate],
    unit_candidates: list[FieldCandidate],
    causal_claim_risk: CausalClaimRisk,
) -> bool:
    return (
        _top_confidence(treatment_candidates) >= MIN_CORE_CONFIDENCE
        and _top_confidence(outcome_candidates) >= MIN_CORE_CONFIDENCE
        and _top_confidence(population_candidates) >= MIN_CONTEXT_CONFIDENCE
        and _top_confidence(unit_candidates) >= MIN_CONTEXT_CONFIDENCE
        and causal_claim_risk.risk_level != "high"
    )


def block_for_scoping(draft: StudyDraft, reason: str, available_fields: list[str] | None = None) -> StudyDraft:
    fields = available_fields or []
    candidate_metrics = _candidate_metric_recommendations(fields)
    return StudyDraft(
        raw_question=draft.raw_question,
        draft_status="blocked",
        treatment_candidates=draft.treatment_candidates,
        outcome_candidates=draft.outcome_candidates,
        population_candidates=draft.population_candidates,
        time_window_candidates=draft.time_window_candidates,
        unit_candidates=draft.unit_candidates,
        decision_candidates=draft.decision_candidates,
        ambiguity_flags=[
            *draft.ambiguity_flags,
            AmbiguityFlag("estimand", "high", reason),
        ],
        clarifying_questions=draft.clarifying_questions,
        causal_claim_risk=CausalClaimRisk(
            "high",
            [reason, "The workflow must not choose a business-critical outcome definition on behalf of the stakeholder."],
            ["the policy caused harm", "the intervention worked", "the intervention failed"],
        ),
        recommended_next_action="Run metric discovery/scoping before causal estimation.",
        can_estimate=False,
        blocked_reason=reason,
        scoping_recommendations=[
            "Profile candidate treatment definitions and merchant-level outcome metrics.",
            "Document tradeoffs between short-term revenue, order volume, churn, margin, and quality metrics.",
            "Ask a business owner to approve one primary outcome, population, and analysis window before estimation.",
            *candidate_metrics,
        ],
    )


def _top_confidence(candidates: list[FieldCandidate]) -> float:
    return max((candidate.confidence for candidate in candidates), default=0)


def _is_noncommittal_clarification(response: str) -> bool:
    normalized = response.strip().lower()
    if not normalized:
        return True
    patterns = [
        "i don't know",
        "i dont know",
        "not sure",
        "you decide",
        "whatever",
        "up to you",
        "no idea",
        "不知道",
        "不清楚",
        "不确定",
        "你自己看",
        "随便",
        "都行",
        "你决定",
    ]
    return any(pattern in normalized for pattern in patterns)


def _candidate_metric_recommendations(fields: list[str]) -> list[str]:
    metric_tokens = ["gmv", "revenue", "order", "churn", "margin", "complaint", "retention", "conversion"]
    matches = [field for field in fields if any(token in field.lower() for token in metric_tokens)]
    if not matches:
        return []
    return [f"Candidate metrics visible in available fields: {', '.join(matches[:8])}."]


def _best_field(fields: list[str], tokens: list[str]) -> str | None:
    for token in tokens:
        for field in fields:
            if token in field.lower():
                return field
    return None


def _asks_to_prove(lower_question: str, original_question: str) -> bool:
    normalized = lower_question.replace("?", " ").replace(".", " ").replace(",", " ")
    return "prove" in normalized.split() or "证明" in original_question


def study_draft_from_dict(data: dict[str, Any], raw_question: str | None = None) -> StudyDraft:
    return StudyDraft(
        raw_question=str(data.get("raw_question") or raw_question or ""),
        draft_status=str(data.get("draft_status", "needs_clarification")),
        treatment_candidates=_field_candidates(data.get("treatment_candidates", []), "treatment"),
        outcome_candidates=_field_candidates(data.get("outcome_candidates", []), "outcome"),
        population_candidates=_field_candidates(data.get("population_candidates", []), "population"),
        time_window_candidates=_field_candidates(data.get("time_window_candidates", []), "time_window"),
        unit_candidates=_field_candidates(data.get("unit_candidates", []), "unit"),
        decision_candidates=_field_candidates(data.get("decision_candidates", []), "decision"),
        ambiguity_flags=[
            AmbiguityFlag(
                field_name=str(item.get("field_name", "")),
                severity=str(item.get("severity", "medium")),
                message=str(item.get("message", "")),
            )
            for item in data.get("ambiguity_flags", [])
        ],
        clarifying_questions=[
            ClarifyingQuestion(
                field_name=str(item.get("field_name", "")),
                question=str(item.get("question", "")),
                why_it_matters=str(item.get("why_it_matters", "")),
                options=[str(option) for option in item.get("options", [])],
            )
            for item in data.get("clarifying_questions", [])
        ],
        causal_claim_risk=CausalClaimRisk(
            risk_level=str(data.get("causal_claim_risk", {}).get("risk_level", "high")),
            reasons=[str(reason) for reason in data.get("causal_claim_risk", {}).get("reasons", [])],
            blocked_claim_language=[
                str(item) for item in data.get("causal_claim_risk", {}).get("blocked_claim_language", [])
            ],
        ),
        recommended_next_action=str(data.get("recommended_next_action", "Ask clarification before estimation.")),
        can_estimate=bool(data.get("can_estimate", False)),
        blocked_reason=str(data.get("blocked_reason", "")),
        scoping_recommendations=[str(item) for item in data.get("scoping_recommendations", [])],
    )


def _field_candidates(items: list[dict[str, Any]], default_field_name: str) -> list[FieldCandidate]:
    return [
        FieldCandidate(
            field_name=str(item.get("field_name", default_field_name)),
            value=str(item.get("value", "")),
            confidence=float(item.get("confidence", 0)),
            evidence=str(item.get("evidence", "")),
            source=str(item.get("source", "llm")),
        )
        for item in items
    ]


def study_draft_json_schema() -> dict[str, Any]:
    candidate = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "field_name": {"type": "string"},
            "value": {"type": "string"},
            "confidence": {"type": "number", "minimum": 0, "maximum": 1},
            "evidence": {"type": "string"},
            "source": {"type": "string"},
        },
        "required": ["field_name", "value", "confidence", "evidence", "source"],
    }
    ambiguity = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "field_name": {"type": "string"},
            "severity": {"type": "string", "enum": ["low", "medium", "high"]},
            "message": {"type": "string"},
        },
        "required": ["field_name", "severity", "message"],
    }
    clarification = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "field_name": {"type": "string"},
            "question": {"type": "string"},
            "why_it_matters": {"type": "string"},
            "options": {"type": "array", "items": {"type": "string"}},
        },
        "required": ["field_name", "question", "why_it_matters", "options"],
    }
    return {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "raw_question": {"type": "string"},
            "draft_status": {"type": "string", "enum": ["ready", "needs_clarification", "blocked"]},
            "treatment_candidates": {"type": "array", "items": candidate},
            "outcome_candidates": {"type": "array", "items": candidate},
            "population_candidates": {"type": "array", "items": candidate},
            "time_window_candidates": {"type": "array", "items": candidate},
            "unit_candidates": {"type": "array", "items": candidate},
            "decision_candidates": {"type": "array", "items": candidate},
            "ambiguity_flags": {"type": "array", "items": ambiguity},
            "clarifying_questions": {"type": "array", "items": clarification},
            "causal_claim_risk": {
                "type": "object",
                "additionalProperties": False,
                "properties": {
                    "risk_level": {"type": "string", "enum": ["low", "medium", "high"]},
                    "reasons": {"type": "array", "items": {"type": "string"}},
                    "blocked_claim_language": {"type": "array", "items": {"type": "string"}},
                },
                "required": ["risk_level", "reasons", "blocked_claim_language"],
            },
            "recommended_next_action": {"type": "string"},
            "can_estimate": {"type": "boolean"},
            "blocked_reason": {"type": "string"},
            "scoping_recommendations": {"type": "array", "items": {"type": "string"}},
        },
        "required": [
            "raw_question",
            "draft_status",
            "treatment_candidates",
            "outcome_candidates",
            "population_candidates",
            "time_window_candidates",
            "unit_candidates",
            "decision_candidates",
            "ambiguity_flags",
            "clarifying_questions",
            "causal_claim_risk",
            "recommended_next_action",
            "can_estimate",
            "blocked_reason",
            "scoping_recommendations",
        ],
    }
