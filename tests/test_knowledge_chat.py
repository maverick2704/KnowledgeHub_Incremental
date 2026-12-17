import sys
from pathlib import Path
from uuid import uuid4

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from knowledgehub.agents.knowledge_chat import route_question
from knowledgehub.api import main
from knowledgehub.workflows.review import ReviewDecision, ReviewStore


def test_lookup_and_global_document_routing():
    assert route_question("What photos are required after an accident?", None)[0] == "documents"
    request = main.KnowledgeChatQuestion(question="What's the deductible on POLICY-5001?", session_id=uuid4())
    reply = main.knowledge_chat(request, "claims_officer")
    assert reply["record"]["deductible_inr"] == 2000
    assert reply["claim_id"] is None


def test_officer_sees_review_update_in_same_chat(monkeypatch):
    store = ReviewStore()
    monkeypatch.setattr(main, "reviews", store)
    session = uuid4()
    request = main.KnowledgeChatQuestion(
        question="What did the review request?", active_claim="CLM-1003", session_id=session,
    )
    assert "no recorded" in main.knowledge_chat(request, "claims_officer")["answer"]
    review = store.submit("CLM-1003", "claims_officer")
    store.decide(review["review_id"], ReviewDecision(
        decision="request_more_information", reviewer_id="demo", missing_items=["close_up_damage_photos"],
    ))
    answer = main.knowledge_chat(request, "claims_officer")
    assert "close up damage photos" in answer["answer"]
    assert answer["claim_id"] == "CLM-1003"
    store.connection.close()
