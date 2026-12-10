from datetime import datetime, timezone
import json
import logging
from uuid import uuid4

from .claim_assessment import assessment_graph, assessment_response
from .review import evidence_specialist, policy_specialist


logger = logging.getLogger("uvicorn.error.knowledgehub")
STEP_EVENTS = {
    "load_claim": "claim_loaded",
    "check_policy": "policy_checked",
    "retrieve_evidence": "evidence_retrieved",
    "calculate_estimate": "estimate_calculated",
}


def stream_assessment(initial_state):
    execution_id = str(uuid4())
    claim_id = initial_state["claim_id"]

    def event(name, message, **fields):
        data = {"event": name, "claim_id": claim_id, "execution_id": execution_id,
                "timestamp": datetime.now(timezone.utc).isoformat(), "message": message, **fields}
        return f"event: {name}\ndata: {json.dumps(data)}\n\n"

    seen = 0
    try:
        for state in assessment_graph.stream(initial_state, config={"recursion_limit": 10}, stream_mode="values"):
            for step in state["trace"][seen:]:
                name = STEP_EVENTS.get(step["node"])
                if name and step["status"] == "completed":
                    yield event(name, step["summary"])
            seen = len(state["trace"])

        report = assessment_response(state)
        if report["errors"]:
            yield event("failed", "The assessment ended with an error. See the report for details.", report=report)
            return

        specialist_state = {"assessment": state}
        report["specialist_findings"] = {
            "policy": policy_specialist(specialist_state)["policy_findings"],
            "evidence": evidence_specialist(specialist_state)["evidence_findings"],
        }
        yield event("specialists_completed", "The policy and evidence checks are complete.")
        yield event("review_required", report["recommendation"])
        yield event("completed", "Preliminary assessment is ready.", report=report)
    except Exception:
        logger.exception("Assessment stream failed (execution_id=%s)", execution_id)
        yield event("failed", "The assessment could not be completed.")
