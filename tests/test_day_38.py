import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from knowledgehub.api.main import app
from knowledgehub.ingestion.indexer import open_collection


class Day38Test(unittest.TestCase):
    def test_research_cap_citations_and_access(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder)
            collection = open_collection(database)
            docs = [
                ("POL-001", "policy", "shared"),
                ("POL-003", "policy", "shared"),
                ("SOP-001", "sop", "shared"),
                ("SOP-002", "sop", "shared"),
                ("SOP-003", "sop", "shared"),
                ("SOP-004", "sop", "shared"),
                ("SOP-005", "sop", "claims_reviewer"),
            ]
            collection.add(
                ids=[f"{doc_id}-chunk-0" for doc_id, _, _ in docs],
                documents=["Required claim evidence and front bumper coverage."] * len(docs),
                embeddings=[[1.0, 0.0]] * len(docs),
                metadatas=[
                    {"document_id": doc_id, "source_type": source, "access_level": level, "page": 1}
                    for doc_id, source, level in docs
                ],
            )
            workflow = "knowledgehub.workflows.evidence_research"
            with patch(f"{workflow}.DATABASE", database), \
                 patch(f"{workflow}.open_collection", return_value=collection), \
                 patch("knowledgehub.api.access.get_setting", return_value="officer-key"):
                client = TestClient(app)
                route = "/claims/CLM-1004/evidence-research"
                headers = {"X-KnowledgeHub-Key": "officer-key"}
                self.assertEqual(client.post(route).status_code, 401)
                response = client.post(route, headers=headers)
                self.assertEqual(response.status_code, 200)
                result = response.json()
                self.assertEqual(result["status"], "completed")
                self.assertEqual(result["tool_call_count"], 3)
                self.assertEqual(result["max_tool_calls"], 5)
                self.assertEqual([call["tool"] for call in result["tool_calls"]], [
                    "get_claim_details", "lookup_policy_coverage", "search_knowledge",
                ])
                self.assertEqual(len(result["evidence"]), 5)
                citations = [row["citation"] for row in result["evidence"]]
                self.assertNotIn("SOP-005", {citation["document_id"] for citation in citations})
                self.assertTrue(all(finding["sources"] for finding in result["findings"]))
                self.assertTrue(all(citation in citations for citation in result["findings"][1]["related_citations"]))

                missing = client.post("/claims/CLM-9999/evidence-research", headers=headers)
                self.assertEqual(missing.status_code, 404)
                self.assertEqual(missing.json()["tool_call_count"], 1)
                self.assertEqual(missing.json()["errors"][0]["error_code"], "CLAIM_NOT_FOUND")
                invalid = client.post("/claims/invalid/evidence-research", headers=headers)
                self.assertEqual(invalid.status_code, 422)
