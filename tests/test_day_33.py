import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from knowledgehub.api import main as api
from knowledgehub.ingestion.indexer import open_collection
from knowledgehub.rag.answers import DraftAnswer, answer_from_chunks
from knowledgehub.retrieval.search import search_rankings


class Day33Test(unittest.TestCase):
    def test_hybrid_api_and_citation_validation(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder)
            collection = open_collection(database)
            chunk_id = "POL-002-chunk-0"
            collection.add(
                ids=[chunk_id, "HIST-001-chunk-0"],
                documents=["Third-party-only excludes damage to your vehicle.", "Vehicle repair case."],
                embeddings=[[1.0, 0.0], [0.0, 1.0]],
                metadatas=[
                    {"document_id": "POL-002", "source_type": "policy", "page": 1, "access_level": "shared"},
                    {"document_id": "HIST-001", "source_type": "historical_claim", "page": 1},
                ],
            )

            def ask(store, question, source_types, top_k, method, **filters):
                rankings = search_rankings(
                    store, question, source_types, top_k,
                    embed=lambda texts, task: [[1.0, 0.0]], method=method, **filters,
                )
                for chunks in rankings.values():
                    self.assertEqual([chunk["chunk_id"] for chunk in chunks], [chunk_id])
                return answer_from_chunks(
                    question, rankings[method], method,
                    generate=lambda question, chunks: DraftAnswer(
                        answer="The policy excludes damage to your vehicle.",
                        cited_chunk_ids=[chunk_id],
                        abstained=False,
                    ),
                )

            with patch("knowledgehub.api.access.get_setting", return_value="test-key"), \
                 patch.object(api, "DATABASE", database), \
                 patch.object(api, "open_collection", return_value=collection), \
                 patch.object(api, "ask_question", side_effect=ask):
                client = TestClient(api.app, headers={"X-KnowledgeHub-Key": "test-key"})
                response = client.post("/knowledge/query", json={
                    "question": "Does third-party cover damage to my vehicle?",
                    "source_types": ["policy"],
                })
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["citations"], [{
                    "chunk_id": chunk_id, "document_id": "POL-002",
                    "source_type": "policy", "page": 1,
                }])
                self.assertEqual(client.post("/knowledge/query", json={"question": " "}).status_code, 422)

            result = answer_from_chunks(
                "Who is the assigned surveyor?", response.json()["retrieved_chunks"], "hybrid",
                generate=lambda question, chunks: DraftAnswer(
                    answer="A made-up name.", cited_chunk_ids=["missing-chunk"], abstained=False,
                ),
            )
            self.assertTrue(result["abstained"])
            self.assertEqual(result["citations"], [])


if __name__ == "__main__":
    unittest.main()
