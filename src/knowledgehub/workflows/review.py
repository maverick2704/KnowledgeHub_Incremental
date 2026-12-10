from datetime import datetime, timezone
from threading import Lock
from typing import Literal, TypedDict
from uuid import uuid4

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from pydantic import BaseModel, ConfigDict, Field, model_validator

from ..agents.specialists import EvidenceFindings, PolicyFindings, check_evidence_findings, check_policy_findings
from .claim_assessment import AssessmentState, assessment_response, run_assessment


class ReviewDecision(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    decision: Literal["approve", "override", "request_more_information"]
    reviewer_id: str = Field(min_length=1, max_length=80)
    reason: str | None = Field(default=None, max_length=1000)
    recommendation: str | None = Field(default=None, max_length=1000)
    missing_items: list[str] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def validate_decision(self):
        if self.decision == "override":
            if not self.reason or len(self.reason) < 10 or not self.recommendation:
                raise ValueError("An override needs a new recommendation and a reason of at least 10 characters.")
        if any(not item.strip() for item in self.missing_items):
            raise ValueError("Missing evidence items must contain text.")
        return self


class ReviewState(TypedDict, total=False):
    assessment: AssessmentState
    review_id: str
    policy_findings: PolicyFindings
    evidence_findings: EvidenceFindings
    review_request: dict
    reviewer_decision: dict


def policy_specialist(state: ReviewState):
    assessment = state["assessment"]
    report = assessment["preliminary_report"]
    return {"policy_findings": check_policy_findings(
        assessment["claim"], assessment["policy_result"], report["citations"],
    )}


def evidence_specialist(state: ReviewState):
    assessment = state["assessment"]
    report = assessment["preliminary_report"]
    return {"evidence_findings": check_evidence_findings(
        assessment["claim"], report["missing_information"], report["conditional_evidence"],
        assessment["retrieved_evidence"], report["citations"],
    )}


def create_review_request(state: ReviewState):
    assessment = state["assessment"]
    report = assessment_response(assessment)
    report["specialist_findings"] = {
        "policy": state["policy_findings"],
        "evidence": state["evidence_findings"],
    }
    return {"review_request": {
        "review_id": state["review_id"],
        "claim_id": report["claim_id"],
        "status": "pending_human_review",
        "original_recommendation": report["recommendation"],
        "rationale": report["uncertainty"],
        "evidence_references": report["citations"],
        "preliminary_report": report,
        "audit": [{
            "event": "submitted_for_review",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "old_status": report["status"],
            "new_status": "pending_human_review",
        }],
    }}


def await_review(state: ReviewState):
    decision = interrupt({"review_id": state["review_id"], "status": "pending_human_review"})
    return {"reviewer_decision": decision}


def apply_decision(state: ReviewState):
    request = state["review_request"]
    review = state["reviewer_decision"]
    decision = review["decision"]
    status = {
        "approve": "approved_for_progression",
        "override": "recommendation_overridden",
        "request_more_information": "needs_information",
    }[decision]
    event = {
        "event": "review_decision_recorded",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "reviewer_id": review["reviewer_id"],
        "old_status": request["status"],
        "new_status": status,
        "decision": decision,
        "reason": review["reason"],
        "recommendation": review["recommendation"],
        "missing_items": review["missing_items"],
    }
    return {"review_request": {
        **request, "status": status, "reviewer_decision": event,
        "audit": [*request["audit"], event],
    }}


def build_review_graph():
    graph = StateGraph(ReviewState)
    steps = (policy_specialist, evidence_specialist, create_review_request, await_review, apply_decision)
    for step in steps:
        graph.add_node(step.__name__, step)
    path = [START, *(step.__name__ for step in steps), END]
    for start, end in zip(path, path[1:]):
        graph.add_edge(start, end)
    return graph.compile(checkpointer=InMemorySaver())


class IdempotencyConflict(ValueError):
    pass


class ReviewStore:
    def __init__(self):
        self.graph = build_review_graph()
        self.case_by_review = {}
        self.review_by_key = {}
        self.lock = Lock()

    def config(self, review_id):
        return {"configurable": {"thread_id": review_id}, "recursion_limit": 10}

    def submit(self, claim_id, role, idempotency_key=None):
        key = (role, idempotency_key) if idempotency_key else None
        with self.lock:
            if key in self.review_by_key:
                review_id = self.review_by_key[key]
                if self.case_by_review[review_id] != claim_id:
                    raise IdempotencyConflict("This idempotency key already belongs to another claim.")
                return self.graph.get_state(self.config(review_id)).values["review_request"]

            assessment = run_assessment(claim_id, role)
            if assessment["status"] == "claim_not_found":
                return assessment_response(assessment)
            review_id = str(uuid4())
            result = self.graph.invoke({"review_id": review_id, "assessment": assessment}, self.config(review_id))
            self.case_by_review[review_id] = claim_id
            if key:
                self.review_by_key[key] = review_id
            return result["review_request"]

    def get(self, review_id):
        with self.lock:
            if review_id not in self.case_by_review:
                raise KeyError(review_id)
            return self.graph.get_state(self.config(review_id)).values["review_request"]

    def decide(self, review_id, decision: ReviewDecision):
        with self.lock:
            if review_id not in self.case_by_review:
                raise KeyError(review_id)
            config = self.config(review_id)
            request = self.graph.get_state(config).values["review_request"]
            if request["status"] != "pending_human_review":
                raise RuntimeError("A reviewer has already decided this request.")
            data = decision.model_dump()
            if decision.decision == "request_more_information":
                data["missing_items"] = decision.missing_items or request["preliminary_report"]["missing_information"]
                if not data["missing_items"]:
                    raise ValueError("Provide at least one missing item.")
            result = self.graph.invoke(Command(resume=data), config)
            return result["review_request"]

    def audit(self, case_id):
        with self.lock:
            events = []
            for review_id, claim_id in self.case_by_review.items():
                if claim_id == case_id:
                    request = self.graph.get_state(self.config(review_id)).values["review_request"]
                    events.extend({"review_id": review_id, **event} for event in request["audit"])
            return sorted(events, key=lambda event: event["timestamp"])
