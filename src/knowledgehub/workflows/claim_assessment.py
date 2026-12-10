from functools import wraps
from time import perf_counter
from typing import TypedDict

from langgraph.graph import END, START, StateGraph

from ..ingestion.indexer import DATABASE, open_collection
from ..retrieval.filters import ACCESS_BY_ROLE
from ..retrieval.search import search_rankings
from ..tools.claims import get_claim_details
from ..tools.estimates import calculate_repair_estimate
from ..tools.policy import lookup_policy_coverage
from ..tools.schemas import ClaimInput


class AssessmentState(TypedDict, total=False):
    claim_id: str
    role: str
    claim: dict
    policy_result: dict
    retrieved_evidence: list[dict]
    estimate: dict
    preliminary_report: dict
    missing_information: list[str]
    errors: list[dict]
    trace: list[dict]
    status: str


def load_claim(state: AssessmentState):
    result = get_claim_details(state["claim_id"])
    if not result["ok"]:
        return {"status": "claim_not_found", "errors": [result], "step_summary": "Claim ID not found."}
    return {"claim": result["claim"], "step_summary": "Stored claim loaded."}


def check_policy(state: AssessmentState):
    claim = state["claim"]
    result = lookup_policy_coverage(claim["policy_number"], claim["incident_date"], claim["damage_type"])
    update = {"policy_result": result, "step_summary": result.get("coverage_result", "Policy lookup failed.")}
    if not result["ok"]:
        update["errors"] = [*state["errors"], result]
    return update


def retrieve_evidence(state: AssessmentState):
    if not (DATABASE / "chroma.sqlite3").is_file():
        return missing_index(state)
    collection = open_collection()
    if not collection.count():
        return missing_index(state)

    claim = state["claim"]
    damage = claim["damage_type"].replace("_", " ")
    scope = ACCESS_BY_ROLE[state["role"]]
    policy_ids = list(dict.fromkeys(
        clause.split(" ", 1)[0] for clause in state["policy_result"].get("applicable_clauses", [])
    ))
    policy_query = f"motor policy coverage {damage} {state['policy_result'].get('reason', '')}"
    sop_query = f"required claim evidence {damage} {' '.join(claim['evidence_missing'])}".replace("_", " ")
    policy_matches = search_rankings(
        collection, policy_query, ["policy"], 2, method="bm25",
        access_levels=scope, document_ids=policy_ids,
    )["bm25"]
    sop_matches = search_rankings(
        collection, sop_query, ["sop"], 2, method="bm25", access_levels=scope,
    )["bm25"]
    evidence = policy_matches + sop_matches
    return {"retrieved_evidence": evidence, "step_summary": f"Found {len(evidence)} allowed passages."}


def missing_index(state: AssessmentState):
    error = {"error_code": "KNOWLEDGE_BASE_UNAVAILABLE", "message": "Run document ingestion to retrieve evidence."}
    return {"errors": [*state["errors"], error], "step_summary": "Knowledge base unavailable."}


def calculate_estimate(state: AssessmentState):
    claim = state["claim"]
    estimate = calculate_repair_estimate(claim["damage_type"], claim["vehicle_type"], claim["severity"])
    update = {"estimate": estimate, "step_summary": "Rate-card estimate calculated."}
    if not estimate["ok"]:
        update["errors"] = [*state["errors"], estimate]
        update["step_summary"] = "Rate-card estimate unavailable."
    return update


def prepare_assessment(state: AssessmentState):
    claim = state["claim"]
    policy = state["policy_result"]
    required = [item for item in claim["evidence_missing"] if not item.endswith("_if_required")]
    conditional = [item for item in claim["evidence_missing"] if item.endswith("_if_required")]
    citations = [
        {"chunk_id": chunk["chunk_id"], **{
            field: chunk["metadata"][field]
            for field in ("document_id", "title", "source_type", "page", "section")
            if field in chunk["metadata"]
        }}
        for chunk in state["retrieved_evidence"]
    ]
    report = {
        "claim_id": claim["claim_id"],
        "claim_status": claim["claim_status"],
        "summary": claim["reported_description"],
        "policy_active_on_incident_date": policy.get("policy_active_on_incident_date"),
        "coverage_result": policy.get("coverage_result"),
        "policy_result": policy,
        "citations": citations,
        "missing_information": required,
        "conditional_evidence": conditional,
        "estimate": state["estimate"],
        "uncertainty": policy.get("reason", "Policy coverage could not be checked."),
        "human_review_required": True,
    }
    return {"missing_information": required, "preliminary_report": report,
            "step_summary": "Preliminary report prepared."}


def route_assessment(state: AssessmentState):
    if state["policy_result"].get("policy_active_on_incident_date") is not True:
        status = "needs_review"
        recommendation = "Ask a reviewer to check the policy period or obtain the policy record."
    elif state["missing_information"]:
        status = "needs_information"
        recommendation = "Request the missing mandatory evidence before progressing."
    elif state["errors"] or not state["retrieved_evidence"]:
        status = "needs_review"
        recommendation = "Ask a reviewer to check the incomplete assessment."
    else:
        status = "ready_for_human_review"
        recommendation = "Send the preliminary assessment to a reviewer."
    report = {**state["preliminary_report"], "status": status, "recommendation": recommendation}
    return {"status": status, "preliminary_report": report, "step_summary": recommendation}


def with_trace(node):
    @wraps(node)
    def run(state):
        started = perf_counter()
        update = node(state)
        step = {
            "node": node.__name__,
            "duration_ms": round((perf_counter() - started) * 1000, 2),
            "status": "error" if "errors" in update else "completed",
            "summary": update.pop("step_summary"),
        }
        return {**update, "trace": [*state["trace"], step]}
    return run


def next_after_lookup(state: AssessmentState):
    return "check_policy" if "claim" in state else END


def build_graph():
    graph = StateGraph(AssessmentState)
    for node in (load_claim, check_policy, retrieve_evidence, calculate_estimate,
                 prepare_assessment, route_assessment):
        graph.add_node(node.__name__, with_trace(node))
    graph.add_edge(START, "load_claim")
    graph.add_conditional_edges("load_claim", next_after_lookup, {"check_policy": "check_policy", END: END})
    graph.add_edge("check_policy", "retrieve_evidence")
    graph.add_edge("retrieve_evidence", "calculate_estimate")
    graph.add_edge("calculate_estimate", "prepare_assessment")
    graph.add_edge("prepare_assessment", "route_assessment")
    graph.add_edge("route_assessment", END)
    return graph.compile()


assessment_graph = build_graph()


def run_assessment(claim_id: str, role: str):
    request = ClaimInput(claim_id=claim_id)
    if role not in ACCESS_BY_ROLE:
        raise ValueError("Unknown assessment role.")
    return assessment_graph.invoke({
        "claim_id": request.claim_id, "role": role, "trace": [], "errors": [],
        "retrieved_evidence": [],
    }, config={"recursion_limit": 10})



def assessment_response(state: AssessmentState):
    report = state.get("preliminary_report", {"claim_id": state["claim_id"], "status": state["status"]})
    return {**report, "errors": state["errors"], "trace": state["trace"]}



def assess_claim(claim_id: str, role: str):
    return assessment_response(run_assessment(claim_id, role))
