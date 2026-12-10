import json
from pathlib import Path
import sys
import tempfile
from threading import Event
import unittest
from unittest.mock import Mock, patch

from fastapi.testclient import TestClient
from google.genai.errors import APIError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from knowledgehub.api.main import app
from knowledgehub.ingestion.indexer import open_collection
from knowledgehub.rag.answers import answer_from_chunks, ask_question
from knowledgehub.services.reliability import DatabaseTimeout, GeminiUnavailable, call_gemini, read_database
from knowledgehub.workflows.review import ReviewStore


class Day39Test(unittest.TestCase):
    def test_temporary_timeout_retries_and_stops_after_three_attempts(self):
        with patch("knowledgehub.services.reliability.sleep") as delay:
            recovers = Mock(side_effect=[TimeoutError(), "ok"])
            self.assertEqual(call_gemini(recovers), "ok")
            self.assertEqual(recovers.call_count, 2)
            fails = Mock(side_effect=TimeoutError())
            with self.assertRaises(GeminiUnavailable):
                call_gemini(fails)
            self.assertEqual(fails.call_count, 3)
            self.assertEqual([call.args[0] for call in delay.call_args_list], [0.25, 0.25, 0.5])

    def test_non_transient_failures_are_not_retried(self):
        for status in (400, 403, 404):
            with self.subTest(status=status):
                call = Mock(side_effect=APIError(status, {"error": {"message": "Rejected"}}))
                with self.assertRaises(APIError):
                    call_gemini(call)
                self.assertEqual(call.call_count, 1)

    def test_chroma_reads_have_a_wait_limit(self):
        unblock = Event()
        try:
            with patch("knowledgehub.services.reliability.DATABASE_TIMEOUT_SECONDS", 0.01):
                with self.assertRaises(DatabaseTimeout):
                    read_database(unblock.wait)
        finally:
            unblock.set()

    def test_unavailable_generation_returns_allowed_citations(self):
        chunk = {"chunk_id": "POL-001-chunk-0", "text": "A policy passage.",
                 "metadata": {"document_id": "POL-001", "page": 1}}
        response = answer_from_chunks(
            "Coverage?", [chunk], "bm25", generate=Mock(side_effect=GeminiUnavailable()),
        )
        self.assertTrue(response["abstained"])
        self.assertFalse(response["generation_available"])
        self.assertEqual(response["citations"][0]["chunk_id"], chunk["chunk_id"])
        with patch("knowledgehub.rag.answers.search_rankings",
                   side_effect=[GeminiUnavailable(), {"bm25": [chunk]}]) as search:
            response = ask_question(None, "Coverage?", access_levels=["shared"])
        self.assertEqual(response["retrieval_method"], "bm25")
        self.assertFalse(response["generation_available"])
        self.assertEqual(search.call_args.kwargs["access_levels"], ["shared"])

    def test_stream_and_idempotency(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder)
            index = open_collection(database)
            index.add(
                ids=["POL-001-chunk-0", "SOP-002-chunk-0"],
                documents=["Motor policy coverage for front bumper damage.",
                           "Required Evidence\nClose-up photographs of damage."],
                embeddings=[[1.0, 0.0], [1.0, 0.0]],
                metadatas=[
                    {"source_type": "policy", "access_level": "shared", "document_id": "POL-001"},
                    {"source_type": "sop", "access_level": "shared", "document_id": "SOP-002"},
                ],
            )
            reviews = ReviewStore()
            with patch("knowledgehub.api.access.get_setting", return_value="officer-key"), \
                 patch("knowledgehub.api.main.reviews", reviews), \
                 patch("knowledgehub.workflows.claim_assessment.DATABASE", database), \
                 patch("knowledgehub.workflows.claim_assessment.open_collection", return_value=index):
                client = TestClient(app, headers={"X-KnowledgeHub-Key": "officer-key"})
                response = client.get("/claims/CLM-1004/assessment-stream")
                self.assertEqual(response.status_code, 200)
                events = [json.loads(line[6:]) for line in response.text.splitlines() if line.startswith("data: ")]
                self.assertEqual([event["event"] for event in events], [
                    "claim_loaded", "policy_checked", "evidence_retrieved", "estimate_calculated",
                    "specialists_completed", "review_required", "completed",
                ])
                self.assertEqual(len({event["execution_id"] for event in events}), 1)
                self.assertEqual(events[-1]["report"]["estimate"]["total"], 29500)
                failed = client.get("/claims/CLM-9999/assessment-stream").text
                self.assertIn("event: failed", failed)
                self.assertNotIn("event: completed", failed)
                self.assertEqual(client.get("/claims/invalid/assessment-stream").status_code, 422)

                headers = {"Idempotency-Key": "day39-demo"}
                first = client.post("/claims/CLM-1004/submit-for-review", headers=headers).json()
                second = client.post("/claims/CLM-1004/submit-for-review", headers=headers).json()
                self.assertEqual(first["review_id"], second["review_id"])
                self.assertEqual(len(reviews.audit("CLM-1004")), 1)
                conflict = client.post("/claims/CLM-1003/submit-for-review", headers=headers)
                self.assertEqual(conflict.status_code, 409)
