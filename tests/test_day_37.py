import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from knowledgehub.api.main import app
from knowledgehub.workflows.review import ReviewStore


class Day37Test(unittest.TestCase):
    def test_review_branches_audit_and_isolation(self):
        store = ReviewStore()
        keys = {
            "KNOWLEDGEHUB_CLAIMS_OFFICER_KEY": "officer-key",
            "KNOWLEDGEHUB_CLAIMS_REVIEWER_KEY": "reviewer-key",
        }
        officer = {"X-KnowledgeHub-Key": "officer-key"}
        reviewer = {"X-KnowledgeHub-Key": "reviewer-key"}
        client = TestClient(app)
        with patch("knowledgehub.api.main.reviews", store), \
             patch("knowledgehub.api.access.get_setting", side_effect=keys.__getitem__):
            self.assertEqual(client.get("/reviews", headers=reviewer).json()["reviews"], [])
            self.assertEqual(client.get("/claims", headers=reviewer).status_code, 403)
            self.assertEqual(client.post("/claims/reset", headers=reviewer).status_code, 403)
            self.assertEqual(client.post("/claims/CLM-1003/submit-for-review", headers=reviewer).status_code, 403)
            submission = client.post("/claims/CLM-1003/submit-for-review", headers=officer)
            self.assertEqual(submission.status_code, 201)
            first = submission.json()
            first_id = first["review_id"]
            self.assertEqual(first["status"], "pending_human_review")
            self.assertEqual(client.get(f"/reviews/{first_id}", headers=officer).status_code, 403)
            preview = client.get(f"/reviews/{first_id}", headers=reviewer)
            self.assertEqual(preview.status_code, 200)
            self.assertEqual(preview.json()["original_recommendation"], first["original_recommendation"])

            self.assertEqual(store.graph.get_state(store.config(first_id)).next, ("await_review",))
            findings = first["preliminary_report"]["specialist_findings"]
            self.assertEqual(findings["evidence"]["missing"], ["close_up_damage_photos"])
            self.assertEqual(findings["policy"]["policy_number"], "POLICY-5003")

            second = client.post("/claims/CLM-1004/submit-for-review", headers=officer).json()
            pending = client.get("/reviews", headers=reviewer).json()["reviews"]
            self.assertEqual([item["claim_id"] for item in pending], ["CLM-1003", "CLM-1004"])
            second_path = f"/reviews/{second['review_id']}/decision"
            request = {"decision": "request_more_information", "reviewer_id": "reviewer-01"}
            first_path = f"/reviews/{first_id}/decision"
            self.assertEqual(client.post(first_path, json=request, headers=officer).status_code, 403)
            result = client.post(first_path, json=request, headers=reviewer).json()
            self.assertEqual(result["status"], "needs_information")
            self.assertEqual(result["reviewer_decision"]["missing_items"], ["close_up_damage_photos"])
            self.assertEqual(store.graph.get_state(store.config(first_id)).next, ())
            self.assertEqual(store.graph.get_state(store.config(second["review_id"])).next, ("await_review",))

            override = {"decision": "override", "reviewer_id": "reviewer-01",
                        "recommendation": "Schedule a second inspection."}
            self.assertEqual(client.post(second_path, json=override, headers=reviewer).status_code, 422)
            rejection = {"decision": "reject", "reviewer_id": "reviewer-01"}
            result = client.post(second_path, json=rejection, headers=reviewer).json()
            self.assertEqual(result["status"], "rejected")
            self.assertEqual(result["original_recommendation"], second["original_recommendation"])
            self.assertEqual(result["reviewer_decision"]["decision"], "reject")
            self.assertIsNone(result["reviewer_decision"]["recommendation"])
            self.assertEqual(client.post(second_path, json=rejection, headers=reviewer).status_code, 409)

            duplicate = client.post("/claims/CLM-1004/submit-for-review", headers=officer)
            self.assertEqual(duplicate.status_code, 409)
            third = client.post("/claims/CLM-1001/submit-for-review", headers=officer).json()
            approval = client.post(f"/reviews/{third['review_id']}/decision", headers=reviewer,
                                   json={"decision": "approve", "reviewer_id": "reviewer-02"}).json()
            self.assertEqual(approval["status"], "approved_for_progression")
            self.assertEqual(client.get("/cases/CLM-1003/audit", headers=officer).status_code, 403)
            events = client.get("/cases/CLM-1003/audit", headers=reviewer).json()["events"]
            self.assertEqual([e["event"] for e in events], ["submitted_for_review", "review_decision_recorded"])
            self.assertEqual(events[1]["old_status"], "pending_human_review")
            self.assertEqual(events[1]["new_status"], "needs_information")
            self.assertEqual(events[1]["review_id"], first_id)
            claims = client.get("/claims", headers=officer).json()["claims"]
            decided = next(item["review"] for item in claims if item["claim_id"] == "CLM-1003")
            self.assertEqual(decided["reviewer_decision"]["decision"], "request_more_information")
            self.assertEqual(client.get("/reviews", headers=reviewer).json()["reviews"], [])

            self.assertEqual(client.post("/claims/reset", headers=officer).json()["reset_reviews"], 3)
            claims = client.get("/claims", headers=officer).json()["claims"]
            self.assertTrue(all(item["review"] is None for item in claims))
            self.assertEqual(client.get(f"/reviews/{first_id}", headers=reviewer).status_code, 404)
            reopened = client.post("/claims/CLM-1003/submit-for-review", headers=officer)
            self.assertEqual(reopened.status_code, 201)
            self.assertNotEqual(reopened.json()["review_id"], first_id)
