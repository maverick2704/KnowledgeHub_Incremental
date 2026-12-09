# Implementation Skeletons and Exact Contracts

## Ingestion

```python
def ingest_file(path: str, source_type: str) -> list[Document]:
    docs = load_document(path)
    docs = normalise_documents(docs)
    docs = attach_and_validate_metadata(docs)
    return split_documents(docs)

def index_chunks(chunks: list[Document]) -> dict:
    # Embed with the selected Gemini embedding model.
    # Persist text, vectors and metadata in ChromaDB.
    # Use deterministic IDs: {document_id}-chunk-{index}.
    # Return counts, skipped files and errors.
    ...
```

Acceptance: at least 19 documents indexed; required metadata on every chunk; malformed metadata rejected; re-ingestion does not create duplicates; fresh process can reopen persistent ChromaDB and retrieve provenance.

## Retrieval

```python
def retrieve(query, filters=None, top_k=8):
    dense = chroma_search(query, filters=filters, k=top_k)
    lexical = bm25_search(query, filters=filters, k=top_k)
    fused = reciprocal_rank_fusion([dense, lexical], rrf_k=60)
    return cross_encoder_rerank(query, fused, top_n=5)
```

RRF:
```python
def rrf(rankings, k=60):
    scores = {}
    for ranking in rankings:
        for rank, item in enumerate(ranking, start=1):
            scores[item.id] = scores.get(item.id, 0) + 1 / (k + rank)
    return sorted(scores, key=scores.get, reverse=True)
```

Answer response must include `answer`, `citations`, `retrieved_chunks`, `retrieval_method`, `rewritten_query` (if used) and `abstained`. A citation must refer to a passage actually supplied to the LLM. If evidence is insufficient, abstain.

## Exact tool specifications

### 1. get_claim_details
Input: `{"claim_id":"CLM-1004"}`
Output success: `{"ok":true,"claim":{"claim_id":"CLM-1004","policy_number":"POLICY-5004","incident_date":"2026-10-18","claim_status":"under_review","vehicle_type":"hatchback","damage_type":"front_bumper","reported_description":"Front bumper damaged in a low-speed collision","estimated_damage_amount":42000}}`
Not found: `{"ok":false,"error_code":"CLAIM_NOT_FOUND","message":"No claim found for CLM-9999"}`

### 2. lookup_policy_coverage
Input: `{"policy_number":"POLICY-5004","incident_date":"2026-10-18","damage_type":"front_bumper"}`
Output fields: `ok`, `policy_active_on_incident_date`, `coverage_result`, `applicable_clauses`, `exclusions_checked`, `rule_ids`, `reason`.
Coverage result is deterministic Python output: `covered`, `not_covered` or `needs_review`.

### 3. calculate_repair_estimate
Input: `{"damage_type":"front_bumper","vehicle_type":"hatchback","severity":"moderate"}`
Output fields: `currency`, `line_items`, `labour`, `tax`, `total`, `assumptions`. Use a fixed JSON rate card. Same input must produce same total.

### Gemini function calling sequence
Expose `get_claim_details` and `lookup_policy_coverage` first. Then implement:
1. Gemini proposes a function call.
2. Application validates arguments using Pydantic.
3. Application executes the Python function.
4. Application sends the function result back to Gemini.
5. Gemini drafts a user-facing explanation grounded in that result.

Demo prompt: “Review claim CLM-1004. Tell me its current status and whether the reported front-bumper damage appears covered on the incident date.”
Expected: claim lookup first; coverage lookup uses returned policy number/date/damage type second. Test unknown `CLM-9999`; the model must not invent a record.

## LangGraph outline

```python
builder = StateGraph(ClaimAssessmentState)
builder.add_node("load_claim", load_claim)
builder.add_node("check_policy", check_policy)
builder.add_node("retrieve_evidence", retrieve_evidence)
builder.add_node("calculate_estimate", calculate_estimate)
builder.add_node("prepare_assessment", prepare_assessment)
builder.add_node("create_review_request", create_review_request)
builder.add_edge(START, "load_claim")
builder.add_conditional_edges("load_claim", route_after_load, {
    "continue": "check_policy", "not_found": END
})
builder.add_edge("check_policy", "retrieve_evidence")
builder.add_edge("retrieve_evidence", "calculate_estimate")
builder.add_edge("calculate_estimate", "prepare_assessment")
builder.add_edge("prepare_assessment", "create_review_request")
builder.add_edge("create_review_request", END)
graph = builder.compile(checkpointer=checkpointer)
```
Extend with current LangGraph interrupt/checkpoint/resume APIs on Day 37; pin and document package versions.

## Human review
`ReviewDecision` fields: `review_id`, `decision` (`approve`, `override`, `request_more_information`), `reviewer_id`, `reason` (minimum 10 characters).
- approve: reviewer accepts the preliminary recommendation for progression; not claim settlement.
- override: require reason; preserve both original and revised recommendation.
- request_more_information: record missing items and keep case open.
Every decision records timestamp, reviewer, previous status, new status and reason.

## MCP
Expose `get_claim_details`, `lookup_policy_coverage`, `search_knowledge(query, source_types=None, top_k=5)`. MCP server calls the same Python service functions as the graph. A separate client lists tool schemas and invokes at least two tools.

## Reliability and streaming
Set explicit timeouts. Retry only transient errors (timeouts/rate limits/temporary service errors), max 2 retries with bounded backoff. Never retry validation, not-found or permission errors. Add idempotency key for review creation. Stream safe events: `claim_loaded`, `policy_checked`, `evidence_retrieved`, `estimate_calculated`, `review_required`, `completed`, `failed`. Never stream hidden chain-of-thought.

## Minimum test cases
Unknown claim; expired policy; excluded damage; missing evidence; empty retrieval; role-filtered document; invalid tool arguments; transient failure and retry cap; reviewer override preserves original recommendation; duplicate review request idempotency; session A cannot see session B history.
