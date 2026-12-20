from datetime import date
import json
import logging
from time import perf_counter
from uuid import UUID, uuid4
from typing import Literal

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse, StreamingResponse
from google.genai.errors import APIError
from pydantic import BaseModel, Field, ValidationError, field_validator

from ..agents.claims_assistant import review_claim
from ..agents.claim_chat import ClaimChat
from ..agents.knowledge_chat import lookup_record, route_question
from ..ingestion.indexer import DATABASE, open_collection
from ..services.observability import request_id_context
from ..services.reliability import DatabaseTimeout, GeminiUnavailable, read_database
from ..rag.answers import ask_question
from ..retrieval.filters import ACCESS_BY_ROLE
from ..tools.claims import get_claim_details
from ..tools.data import load_data
from ..workflows.claim_assessment import assess_claim, initial_assessment
from ..workflows.evidence_research import research_claim
from ..workflows.progress import stream_assessment
from ..workflows.review import ClaimAlreadySubmitted, IdempotencyConflict, ReviewDecision, ReviewStore
from .access import get_role, require_officer, require_reviewer


app = FastAPI(title="KnowledgeHub")
request_log = logging.getLogger("uvicorn.error.knowledgehub")


@app.middleware("http")
async def log_request(request: Request, call_next):
    request_id = str(uuid4())
    token = request_id_context.set(request_id)
    started = perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        response.headers["X-Request-ID"] = request_id
        return response
    finally:
        request_id_context.reset(token)
        route = request.scope.get("route")
        request_log.info(json.dumps({
            "request_id": request_id,
            "method": request.method,
            "route": getattr(route, "path", None),
            "status": status,
            "duration_ms": round((perf_counter() - started) * 1000, 2),
        }))


@app.get("/health")
def health():
    indexed = (DATABASE / "chroma.sqlite3").is_file()
    if indexed:
        indexed = bool(read_database(open_collection().count))
    return JSONResponse(
        status_code=200 if indexed else 503,
        content={"status": "ready" if indexed else "needs_ingestion"},
    )


@app.exception_handler(DatabaseTimeout)
@app.exception_handler(GeminiUnavailable)
async def service_unavailable(request: Request, error: Exception):
    return JSONResponse(status_code=503, content={"detail": str(error)})


class KnowledgeQuery(BaseModel):
    question: str = Field(min_length=1, max_length=2000)
    source_types: list[Literal["policy", "sop", "historical_claim"]] | None = None
    department: str | None = None
    version: str | None = None
    as_of: date | None = None
    top_k: int = Field(default=8, ge=1, le=20)
    session_id: str | None = None  # Accepted for the API contract. No history is stored.
    retrieval_method: Literal["dense", "bm25", "hybrid"] = "hybrid"

    @field_validator("question", mode="before")
    @classmethod
    def strip_question(cls, value):
        return value.strip() if isinstance(value, str) else value


@app.post("/knowledge/query")
def query_knowledge(request: KnowledgeQuery, role: str = Depends(get_role)):
    if not (DATABASE / "chroma.sqlite3").is_file():
        raise HTTPException(503, "Run Day 32 ingestion to create the knowledge base.")
    collection = open_collection()
    if not read_database(collection.count):
        raise HTTPException(503, "The knowledge base is empty. Run Day 32 ingestion.")
    try:
        filters = {
            "access_levels": ACCESS_BY_ROLE[role],
            "department": request.department,
            "version": request.version,
            "as_of": request.as_of.isoformat() if request.as_of else None,
        }
        answer = ask_question(
            collection, request.question, request.source_types,
            request.top_k, request.retrieval_method, **filters,
        )
        return {
            **answer,
            "applied_filters": {"role": role, "source_types": request.source_types, **filters},
        }
    except APIError as error:
        raise HTTPException(502, f"Gemini request failed (status {error.code}).") from error
    except ValueError as error:
        raise HTTPException(503, "Check the Gemini key and answer model settings.") from error


class ClaimQuestion(BaseModel):
    question: str = Field(min_length=1, max_length=2000)


@app.get("/claims")
def claim_mailbox(role: str = Depends(require_officer)):
    by_claim = {review["claim_id"]: review for review in reviews.active_reviews()}
    return {"claims": [
        {**claim, "review": by_claim.get(claim["claim_id"])}
        for claim in load_data("claims.json")
    ]}


@app.get("/claims/{claim_id}")
def claim_details(claim_id: str, role: str = Depends(get_role)):
    try:
        result = get_claim_details(claim_id)
    except ValidationError as error:
        raise HTTPException(422, "Use a claim ID such as CLM-1004.") from error
    if not result["ok"]:
        raise HTTPException(404, detail=result)
    return result


@app.post("/claims/assistant")
def claims_assistant(request: ClaimQuestion, role: str = Depends(get_role)):
    try:
        return review_claim(request.question)
    except APIError as error:
        raise HTTPException(502, f"Gemini request failed (status {error.code}).") from error
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@app.post("/claims/{claim_id}/preliminary-assessment")
def preliminary_assessment(claim_id: str, role: str = Depends(require_officer)):
    try:
        report = assess_claim(claim_id, role)
    except ValidationError as error:
        raise HTTPException(422, "Use a claim ID such as CLM-1004.") from error
    if report["status"] == "claim_not_found":
        return JSONResponse(status_code=404, content=report)
    return report


DATABASE.parent.mkdir(parents=True, exist_ok=True)
reviews = ReviewStore(DATABASE.parent / "reviews.sqlite3")


@app.post("/claims/reset")
def reset_claims(role: str = Depends(require_officer)):
    return {"reset_reviews": reviews.reset()}


@app.post("/claims/{claim_id}/submit-for-review", status_code=201)
def submit_for_review(
    claim_id: str, role: str = Depends(require_officer),
    idempotency_key: str | None = Header(default=None, min_length=1, max_length=128),
):
    try:
        review = reviews.submit(claim_id, role, idempotency_key)
    except (ClaimAlreadySubmitted, IdempotencyConflict) as error:
        raise HTTPException(409, str(error)) from error
    except ValidationError as error:
        raise HTTPException(422, "Use a claim ID such as CLM-1004.") from error
    if review["status"] == "claim_not_found":
        return JSONResponse(status_code=404, content=review)
    return review


@app.get("/reviews")
def pending_reviews(role: str = Depends(require_reviewer)):
    return {"reviews": [
        review for review in reviews.active_reviews()
        if review["status"] == "pending_human_review"
    ]}


@app.get("/reviews/{review_id}")
def read_review(review_id: str, role: str = Depends(require_reviewer)):
    try:
        return reviews.get(review_id)
    except KeyError as error:
        raise HTTPException(404, "Review request not found.") from error


@app.get("/reviews/{review_id}/checkpoint")
def review_checkpoint(review_id: str, role: str = Depends(require_reviewer)):
    try:
        return reviews.checkpoint(review_id)
    except KeyError as error:
        raise HTTPException(404, "Review checkpoint not found.") from error


@app.post("/reviews/{review_id}/decision")
def decide_review(review_id: str, decision: ReviewDecision, role: str = Depends(require_reviewer)):
    try:
        return reviews.decide(review_id, decision)
    except KeyError as error:
        raise HTTPException(404, "Review request not found.") from error
    except RuntimeError as error:
        raise HTTPException(409, str(error)) from error
    except ValueError as error:
        raise HTTPException(422, str(error)) from error


@app.get("/cases/{case_id}/audit")
def case_audit(case_id: str, role: str = Depends(require_reviewer)):
    return {"case_id": case_id, "events": reviews.audit(case_id)}


@app.post("/claims/{claim_id}/evidence-research")
def evidence_research(claim_id: str, role: str = Depends(get_role)):
    try:
        report = research_claim(claim_id, role)
    except ValidationError as error:
        raise HTTPException(422, "Use a claim ID such as CLM-1004.") from error
    if report["status"] == "claim_not_found":
        return JSONResponse(status_code=404, content=report)
    return report



@app.get("/claims/{claim_id}/assessment-stream")
def assessment_stream(claim_id: str, role: str = Depends(require_officer)):
    try:
        state = initial_assessment(claim_id, role)
    except ValidationError as error:
        raise HTTPException(422, "Use a claim ID such as CLM-1004.") from error
    return StreamingResponse(stream_assessment(state), media_type="text/event-stream")


class ClaimChatQuestion(ClaimQuestion):
    session_id: UUID
    question: str = Field(min_length=1, max_length=2000)

    @field_validator("question")
    @classmethod
    def require_question(cls, value):
        if not value.strip():
            raise ValueError("Enter a question.")
        return value.strip()


claim_chat = ClaimChat()


@app.post("/claims/{claim_id}/chat")
def chat_about_claim(claim_id: str, request: ClaimChatQuestion, role: str = Depends(get_role)):
    try:
        return claim_chat.ask(request.session_id, claim_id, request.question, role, reviews.audit)
    except ValidationError as error:
        raise HTTPException(422, "Use a claim ID such as CLM-1004.") from error
    except KeyError as error:
        raise HTTPException(404, "Claim not found.") from error


class KnowledgeChatQuestion(ClaimChatQuestion):
    active_claim: str | None = Field(default=None, pattern=r"^CLM-[0-9]+$")
    source_types: list[Literal["policy", "sop", "historical_claim"]] | None = None
    retrieval_method: Literal["dense", "bm25", "hybrid"] = "hybrid"


@app.post("/knowledge/chat")
def knowledge_chat(request: KnowledgeChatQuestion, role: str = Depends(get_role)):
    route, target = route_question(request.question, request.active_claim)
    response = {"agent": route, "claim_id": request.active_claim, "citations": [],
                "events": [], "degraded": False}
    if route == "claim":
        result = chat_about_claim(target, request, role)
        return {**response, **result, "claim_id": target}
    if route == "documents":
        result = query_knowledge(KnowledgeQuery(
            question=request.question, source_types=request.source_types,
            retrieval_method=request.retrieval_method,
        ), role)
        return {**response, **result, "degraded": not result.get("generation_available", True)}
    if route in {"policy_record", "rate_card", "coverage_rules"}:
        answer, record = lookup_record(route, target)
        return {**response, "answer": answer, "record": record}
    return {**response, "answer": target}
