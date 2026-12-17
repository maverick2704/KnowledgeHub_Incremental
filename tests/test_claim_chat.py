import json
from pathlib import Path
import sys
from unittest.mock import patch
from uuid import uuid4

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from knowledgehub.agents.claim_chat import ClaimChat, Route
from knowledgehub.rag.answers import DraftAnswer
from knowledgehub.services.reliability import GeminiUnavailable
from knowledgehub.workflows.review import ReviewDecision, ReviewStore


QUESTIONS = json.loads((ROOT / "data/evaluation/claim_chat_questions.json").read_text())


@pytest.mark.parametrize("case", QUESTIONS, ids=[case["agent"] + "-" + str(i) for i, case in enumerate(QUESTIONS)])
def test_supervisor_delegates_golden_questions(case):
    source = "policy" if case["agent"] == "policy" else "sop"
    passage = {"chunk_id": "sample", "text": "Example passage",
               "metadata": {"document_id": "EXAMPLE", "source_type": source}}
    with patch("knowledgehub.agents.claim_chat.generate", side_effect=[
        Route(agent=case["agent"]),
        DraftAnswer(answer="An evidence-based answer.", cited_chunk_ids=["sample"], abstained=False),
    ]), patch("knowledgehub.agents.claim_chat.search_knowledge",
              return_value={"ok": True, "passages": [passage]}):
        reply = ClaimChat().ask(uuid4(), "CLM-1003", case["question"], "claims_officer", lambda _: [])
    assert reply["agent"] == case["agent"]
    if case["agent"] != "history":
        assert reply["citations"][0]["chunk_id"] == "sample"
    else:
        assert "no recorded reviewer decision" in reply["answer"]


def test_short_memory_stays_in_one_role_and_session():
    chat = ClaimChat()
    session = uuid4()
    with patch("knowledgehub.agents.claim_chat.generate", return_value=Route(agent="history")) as model:
        for active_session, role in [(session, "claims_officer"), (session, "claims_officer"),
                                     (uuid4(), "claims_officer"), (session, "claims_reviewer")]:
            chat.ask(active_session, "CLM-1003", "What did the reviewer say?", role, lambda _: [])
    histories = [call.args[1]["history"] for call in model.call_args_list]
    assert [len(history) for history in histories] == [0, 1, 0, 0]


def test_tool_failure_falls_back_to_record_and_emits_callback():
    with patch("knowledgehub.agents.claim_chat.generate", side_effect=GeminiUnavailable()), \
         patch("knowledgehub.agents.claim_chat.search_knowledge",
               return_value={"ok": False, "error_code": "KNOWLEDGE_BASE_UNAVAILABLE"}):
        reply = ClaimChat().ask(uuid4(), "CLM-1003", "What is missing?", "claims_officer", lambda _: [])
    assert reply["degraded"]
    assert "close up damage photos" in reply["answer"]
    assert {"event": "tool_failed", "name": "search_knowledge"} in reply["events"]


def test_checkpoint_and_case_memory_survive_reopen(tmp_path):
    database = tmp_path / "reviews.sqlite3"
    first = ReviewStore(database)
    pending = first.submit("CLM-1003", "claims_officer", "same-key")
    review_id = pending["review_id"]
    saved = first.checkpoint(review_id)
    assert saved["next_steps"] == ["await_review"]
    first.connection.close()

    reopened = ReviewStore(database)
    assert reopened.checkpoint(review_id) == saved
    assert reopened.submit("CLM-1003", "claims_officer", "same-key")["review_id"] == review_id
    reopened.decide(review_id, ReviewDecision(decision="request_more_information",
                                             reviewer_id="reviewer"))
    assert reopened.checkpoint(review_id)["next_steps"] == []
    reopened.connection.close()

    third = ReviewStore(database)
    with patch("knowledgehub.agents.claim_chat.generate", return_value=Route(agent="history")):
        reply = ClaimChat().ask(uuid4(), "CLM-1003", "What did the reviewer ask for?",
                                "claims_officer", third.audit)
    assert "close up damage photos" in reply["answer"]
    assert len(third.audit("CLM-1003")) == 2
    third.connection.close()


def test_general_claim_question_gets_a_short_overview():
    with patch("knowledgehub.agents.claim_chat.generate") as model:
        reply = ClaimChat().ask(uuid4(), "CLM-1004", "Tell me about this claim",
                                "claims_officer", lambda _: [])
    model.assert_not_called()
    assert reply["agent"] == "claim_details"
    assert all(value in reply["answer"] for value in ("CLM-1004", "POLICY-5004", "₹42,000"))
    assert "Evidence present" not in reply["answer"]


def test_summary_question_gets_a_short_summary():
    with patch("knowledgehub.agents.claim_chat.generate") as model:
        reply = ClaimChat().ask(uuid4(), "CLM-1001", "Summarize this claim in 2 lines",
                                "claims_officer", lambda _: [])
    model.assert_not_called()
    assert reply["agent"] == "claim_details"
    assert "registered" in reply["answer"]
    assert "₹12,000" in reply["answer"]
    assert "Evidence present" not in reply["answer"]


def test_explicit_full_details_still_shows_the_stored_record():
    with patch("knowledgehub.agents.claim_chat.generate") as model:
        reply = ClaimChat().ask(uuid4(), "CLM-1004", "I want the whole detail of this claim",
                                "claims_officer", lambda _: [])
    model.assert_not_called()
    assert all(value in reply["answer"] for value in ("CLM-1004", "POLICY-5004", "₹42,000"))
    assert "Evidence present" in reply["answer"]
