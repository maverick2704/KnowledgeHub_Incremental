import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from knowledgehub.api import main as api
from knowledgehub.ingestion.indexer import open_collection


class Day34Test(unittest.TestCase):
    def test_roles_and_metadata_filtering(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder)
            collection = open_collection(database)
            collection.add(
                ids=["POL-001-chunk-0", "HIST-001-chunk-0"],
                documents=["Shared motor coverage.", "Reviewer motor coverage example."],
                embeddings=[[1.0, 0.0], [0.0, 1.0]],
                metadatas=[
                    {"source_type": "policy", "access_level": "shared",
                     "department": "motor_claims", "version": "1.0", "effective_date": "2026-12-09"},
                    {"source_type": "historical_claim", "access_level": "claims_reviewer",
                     "department": "review", "version": "2.0", "effective_date": "2026-12-10"},
                ],
            )
            keys = {
                "KNOWLEDGEHUB_CLAIMS_OFFICER_KEY": "officer-key",
                "KNOWLEDGEHUB_CLAIMS_REVIEWER_KEY": "reviewer-key",
            }
            with patch("knowledgehub.api.access.get_setting", side_effect=keys.__getitem__), \
                 patch.object(api, "DATABASE", database), \
                 patch.object(api, "open_collection", return_value=collection), \
                 patch("knowledgehub.rag.answers.answer_from_chunks",
                       side_effect=lambda question, chunks, method: {"retrieved_chunks": chunks}):
                client = TestClient(api.app)
                question = {"question": "motor coverage", "retrieval_method": "bm25"}

                self.assertEqual(client.post("/knowledge/query", json=question).status_code, 401)
                bad_key = {"X-KnowledgeHub-Key": "claims_reviewer"}
                self.assertEqual(client.post("/knowledge/query", json=question, headers=bad_key).status_code, 401)

                officer = {"X-KnowledgeHub-Key": "officer-key"}
                response = client.post("/knowledge/query", json={**question, "role": "claims_reviewer"}, headers=officer)
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["applied_filters"]["role"], "claims_officer")
                self.assertEqual(len(response.json()["retrieved_chunks"]), 1)

                reviewer = {"X-KnowledgeHub-Key": "reviewer-key"}
                response = client.post("/knowledge/query", json=question, headers=reviewer)
                self.assertEqual(len(response.json()["retrieved_chunks"]), 2)
                response = client.post("/knowledge/query", json={
                    **question, "department": "review", "version": "2.0", "as_of": "2026-12-10",
                }, headers=reviewer)
                self.assertEqual([chunk["chunk_id"] for chunk in response.json()["retrieved_chunks"]],
                                 ["HIST-001-chunk-0"])
                response = client.post("/knowledge/query", json={
                    **question, "source_types": ["historical_claim"], "as_of": "2026-12-09",
                }, headers=reviewer)
                self.assertEqual(response.json()["retrieved_chunks"], [])
