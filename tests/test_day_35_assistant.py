import sys
import unittest
from pathlib import Path
from unittest.mock import patch

from fastapi.testclient import TestClient
from google.genai import types

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from knowledgehub.agents.claims_assistant import run_claim_review
from knowledgehub.api.main import app


def model_response(part):
    return types.GenerateContentResponse(candidates=[
        types.Candidate(content=types.Content(role="model", parts=[part]))
    ])


def call_tool(name, **args):
    return model_response(types.Part(function_call=types.FunctionCall(name=name, args=args)))


class Day35AssistantTest(unittest.TestCase):
    def test_api_passes_three_tool_results_back_to_gemini(self):
        replies = iter([
            call_tool("get_claim_details", claim_id="CLM-1004"),
            call_tool("lookup_policy_coverage", policy_number="POLICY-5004",
                      incident_date="2026-10-18", damage_type="front_bumper"),
            call_tool("calculate_repair_estimate", damage_type="front_bumper",
                      vehicle_type="hatchback", severity="moderate"),
            model_response(types.Part(text="Coverage needs review. The indicative estimate is INR 29,500.")),
        ])
        tool_responses = []

        def generate(history, first_turn):
            if not first_turn:
                tool_responses.append(history[-1].parts[0].function_response.response)
            return next(replies)

        def review(question):
            return run_claim_review(question, generate)

        with patch("knowledgehub.api.access.get_setting", return_value="test-key"), \
             patch("knowledgehub.api.main.review_claim", side_effect=review):
            client = TestClient(app, headers={"X-KnowledgeHub-Key": "test-key"})
            reply = client.post("/claims/assistant", json={
                "question": "Review CLM-1004 and give me a repair estimate.",
            })
            self.assertEqual(reply.status_code, 200)
            self.assertEqual(reply.json()["status"], "preliminary")
            self.assertEqual(client.get("/claims/CLM-9999").status_code, 404)
            self.assertEqual(client.get("/claims/CLM-1004").json()["claim"]["claim_id"], "CLM-1004")

        self.assertEqual(tool_responses[0]["claim"]["claim_status"], "under_review")
        self.assertEqual(tool_responses[1]["coverage_result"], "needs_review")
        self.assertEqual(tool_responses[2]["total"], 29500)

    def test_unknown_claim_returns_controlled_error(self):
        def generate(history, first_turn):
            self.assertTrue(first_turn)
            return call_tool("get_claim_details", claim_id="CLM-9999")

        result = run_claim_review("Review CLM-9999", generate)
        self.assertEqual(result["status"], "claim_not_found")
        self.assertEqual(result["tool_results"][0]["result"]["error_code"], "CLAIM_NOT_FOUND")

    def test_model_cannot_switch_to_a_different_claim(self):
        def generate(history, first_turn):
            return call_tool("get_claim_details", claim_id="CLM-1001")

        result = run_claim_review("Review CLM-1004", generate)
        self.assertEqual(result["status"], "incomplete")
        self.assertEqual(len(result["tool_results"]), 5)
        for item in result["tool_results"]:
            self.assertEqual(item["result"]["error_code"], "CLAIM_ARGUMENT_MISMATCH")
