import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from knowledgehub.api.main import app
from knowledgehub.ingestion.indexer import open_collection
from knowledgehub.workflows.claim_assessment import assess_claim


class Day36Test(unittest.TestCase):
    def test_assessment_routes_and_evidence_access(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder)
            store = open_collection(database)
            store.add(
                ids=["POL-001-chunk-0", "POL-001-chunk-1", "SOP-002-chunk-0"],
                documents=["Motor policy coverage for front bumper damage.",
                           "Restricted motor policy coverage for front bumper damage.",
                           "Claim evidence includes photos of front bumper damage."],
                embeddings=[[1, 0], [1, 0], [1, 0]],
                metadatas=[
                    {"document_id": "POL-001", "source_type": "policy", "access_level": "shared", "page": 1},
                    {"document_id": "POL-001", "source_type": "policy", "access_level": "claims_reviewer", "page": 2},
                    {"document_id": "SOP-002", "source_type": "sop", "access_level": "shared", "page": 1},
                ],
            )
            workflow = "knowledgehub.workflows.claim_assessment"
            with patch(f"{workflow}.DATABASE", database), \
                 patch(f"{workflow}.open_collection", return_value=store), \
                 patch("knowledgehub.api.access.get_setting", return_value="test-key"):
                client = TestClient(app, headers={"X-KnowledgeHub-Key": "test-key"})
                response = client.post("/claims/CLM-1004/preliminary-assessment")
                self.assertEqual(response.status_code, 200)
                report = response.json()
                self.assertEqual(report["status"], "ready_for_human_review")
                self.assertTrue(report["human_review_required"])
                self.assertEqual(report["estimate"]["total"], 29500)
                self.assertEqual(report["conditional_evidence"], ["police_report_if_required"])
                self.assertEqual([c["chunk_id"] for c in report["citations"]],
                                 ["POL-001-chunk-0", "SOP-002-chunk-0"])
                self.assertEqual([step["node"] for step in report["trace"]], [
                    "load_claim", "check_policy", "retrieve_evidence",
                    "calculate_estimate", "prepare_assessment", "route_assessment",
                ])
                expired = assess_claim("CLM-1005", "claims_officer")
                self.assertEqual(expired["status"], "needs_review")
                self.assertFalse(expired["policy_active_on_incident_date"])
                missing = assess_claim("CLM-1003", "claims_officer")
                self.assertEqual(missing["status"], "needs_information")
                self.assertEqual(missing["missing_information"], ["close_up_damage_photos"])
                unknown = client.post("/claims/CLM-9999/preliminary-assessment")
                self.assertEqual(unknown.status_code, 404)
                self.assertEqual([step["node"] for step in unknown.json()["trace"]], ["load_claim"])
