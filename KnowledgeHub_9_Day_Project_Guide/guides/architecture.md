# Architecture and Workflow

```text
Officer / Reviewer UI
        |
     FastAPI
        |
        +---- Authentication, role and session context
        |
 Application Services
   |                |
Knowledge Service  Claim Assessment Service
   |                |
Query contextualise LangGraph StateGraph
   |                |
Dense ChromaDB      +-- load_claim
BM25                +-- check_policy
RRF                 +-- retrieve_evidence
Cross-encoder       +-- calculate_estimate
Metadata filters    +-- policy specialist
Gemini answer       +-- evidence specialist
                    +-- assessment coordinator
                    +-- human-review interrupt
                    +-- audit/finalise
        |
Shared Python tool/service functions
        |
MCP Server <----> MCP Client / other internal assistant

Ingestion:
Files -> loaders -> normalisation -> metadata validation -> chunking
      -> Gemini embeddings -> persistent ChromaDB
      -> BM25 corpus/index -> ingestion report

Persistence:
- ChromaDB: chunk vectors, text and metadata.
- JSON/SQLite: synthetic claims, policies, rate card and review requests.
- LangGraph checkpointer: resumable execution state.
- Audit store: append-only event records (SQLite/JSON is sufficient).
```

## Component boundaries

| Component | Owns | Does not own |
|---|---|---|
| ChromaDB | Vector persistence and metadata | Coverage decisions |
| BM25 | Lexical retrieval | Answer generation |
| RRF/reranker | Ranking passages | Access control |
| Gemini | Query interpretation and grounded drafting | Authoritative claim facts |
| Python tools | Structured lookups and deterministic rules | Free-form reasoning |
| LangGraph | State, nodes, routing, pause/resume | Hidden business rules in prompts |
| MCP | Tool discovery and standard invocation | Duplicate business logic |
| Human reviewer | Authorised review decision | Silent overwrite of AI recommendation |

## LangGraph state

```python
class ClaimAssessmentState(TypedDict):
    claim_id: str
    claim: dict | None
    policy_result: dict | None
    retrieved_evidence: list[dict]
    estimate: dict | None
    specialist_findings: dict
    preliminary_report: dict | None
    missing_information: list[str]
    review_request: dict | None
    reviewer_decision: dict | None
    errors: list[dict]
    status: str
```

## Required graph nodes
`load_claim`, `check_policy`, `retrieve_evidence`, `calculate_estimate`,
`policy_specialist`, `evidence_specialist`, `prepare_assessment`,
`create_review_request`, `await_human_review`, `apply_review_decision`,
`finalise_case`.

Routes:
- claim not found -> controlled error and END;
- inactive policy -> needs human review;
- mandatory evidence missing -> request more information;
- otherwise -> ready for human review.

All recommendations still require a human review. Routing changes the reason and required action; it never authorises autonomous settlement.

## Main report schema

```json
{
  "claim_id": "CLM-1004",
  "status": "pending_human_review",
  "coverage_result": "needs_review",
  "citations": [
    {"document_id": "POL-001", "section": "4.2", "chunk_id": "POL-001-chunk-04"}
  ],
  "missing_information": ["Police report"],
  "estimate": {"currency": "INR", "total": 38500},
  "preliminary_recommendation": "needs_review",
  "review_request_id": "REV-2004"
}
```
