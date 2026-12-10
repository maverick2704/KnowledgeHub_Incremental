import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from pydantic import ValidationError

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from knowledgehub.agents.claims_assistant import TOOLS
from knowledgehub.api.main import app
from knowledgehub.ingestion.indexer import ingest_all, open_collection
from knowledgehub.workflows.claim_assessment import assess_claim


CASES = json.loads((ROOT / "data/evaluation/day_40_cases.json").read_text())


class Day40Test(unittest.TestCase):
    def assert_fields(self, expected, result):
        for field, value in expected.items():
            if isinstance(value, dict):
                self.assert_fields(value, result[field])
            else:
                self.assertEqual(value, result[field])

    def test_ten_tool_cases(self):
        for case in CASES["tools"]:
            with self.subTest(case=case["id"], tool=case["tool"]):
                schema, tool, _ = TOOLS[case["tool"]]
                try:
                    arguments = schema.model_validate(case["input"]).model_dump(mode="json")
                    result = tool(**arguments)
                except ValidationError:
                    result = {"error_code": "VALIDATION_ERROR"}
                self.assert_fields(case["expected"], result)
                if result.get("ok") and case["tool"] == "calculate_repair_estimate":
                    self.assertEqual(result, tool(**arguments))

    def test_eight_routes_on_a_fresh_index(self):
        with tempfile.TemporaryDirectory() as folder:
            database = Path(folder)
            report = ingest_all(database=database, embed=lambda texts: [[1.0, 0.0] for _ in texts])
            self.assertEqual(report["documents"], 19)
            self.assertEqual(report["errors"], [])
            with patch("knowledgehub.workflows.claim_assessment.DATABASE", database):
                for case in CASES["routes"]:
                    with self.subTest(claim=case["claim_id"]):
                        result = assess_claim(case["claim_id"], "claims_officer")
                        self.assertEqual(result["status"], case["status"])
                        self.assertTrue(result["human_review_required"])
                        self.assertEqual(len(result["trace"]), 6)

            with patch("knowledgehub.api.main.DATABASE", database), \
                 patch("knowledgehub.api.main.open_collection", return_value=open_collection(database)):
                response = TestClient(app).get("/health")
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.json()["status"], "ready")
                self.assertTrue(response.headers.get("X-Request-ID"))

    def test_health_reports_when_index_is_missing(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch("knowledgehub.api.main.DATABASE", Path(folder)):
                response = TestClient(app).get("/health")
                self.assertEqual(response.status_code, 503)
                self.assertEqual(response.json()["status"], "needs_ingestion")
