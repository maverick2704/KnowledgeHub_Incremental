import json
from pathlib import Path
import sys

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from knowledgehub.api.main import app
from knowledgehub.config.settings import get_setting


def main():
    claim_id = "CLM-1004"
    officer = {"X-KnowledgeHub-Key": get_setting("KNOWLEDGEHUB_CLAIMS_OFFICER_KEY")}
    reviewer = {"X-KnowledgeHub-Key": get_setting("KNOWLEDGEHUB_CLAIMS_REVIEWER_KEY")}
    with TestClient(app) as client:
        client.get("/health").raise_for_status()
        claim = client.get(f"/claims/{claim_id}", headers=officer).raise_for_status().json()["claim"]
        review = client.post(f"/claims/{claim_id}/submit-for-review", headers={
            **officer, "Idempotency-Key": "day40-local-demo",
        }).raise_for_status().json()
        report = review["preliminary_report"]
        assert review["status"] == "pending_human_review"
        assert report["coverage_result"] == "needs_review" and report["estimate"]["total"] == 29500
        assert {citation["source_type"] for citation in report["citations"]} == {"policy", "sop"}
        assert report["specialist_findings"]["policy"]["citations"]
        assert report["specialist_findings"]["evidence"]["required_evidence"]

        decision = client.post(f'/reviews/{review["review_id"]}/decision', headers=reviewer, json={
            "decision": "override",
            "reviewer_id": "demo-reviewer",
            "recommendation": "Verify close-up photos before arranging inspection.",
            "reason": "Only a front-view photo is confirmed in the claim record.",
        }).raise_for_status().json()
        audit = client.get(f"/cases/{claim_id}/audit", headers=reviewer).raise_for_status().json()
        assert decision["status"] == "recommendation_overridden"
        assert decision["original_recommendation"] == review["original_recommendation"]
        assert [event["event"] for event in audit["events"]] == ["submitted_for_review", "review_decision_recorded"]
        print(json.dumps({
            "claim_id": claim["claim_id"], "claim_status": claim["claim_status"],
            "coverage_result": report["coverage_result"], "estimate_inr": report["estimate"]["total"],
            "citations": report["citations"], "trace": [step["node"] for step in report["trace"]],
            "review_status": [review["status"], decision["status"]],
            "original_recommendation": decision["original_recommendation"],
            "reviewer_recommendation": decision["reviewer_decision"]["recommendation"],
            "audit": audit["events"],
        }, indent=2))


if __name__ == "__main__":
    main()
