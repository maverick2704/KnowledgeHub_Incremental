# KnowledgeHub — Nine-Day Incremental AI Application

## Scenario

Build **KnowledgeHub**, an internal Motor Claims Resolution Assistant for fictional insurer **Northstar Assurance**. Claims officers currently search policy wording, operating procedures and old case summaries manually. KnowledgeHub brings those sources together, answers questions with citations, retrieves structured claim information, checks policy rules, calculates indicative repair estimates and prepares a preliminary assessment for a human reviewer.

The application is decision support only. It must never autonomously approve, reject or settle a real insurance claim. All documents, people, policies, claims and rates must be synthetic. Do not use real customer PII.

## What must work by Day 40

An officer can:
1. Search policy documents, SOPs and historical claim summaries.
2. Ask grounded questions and receive citations or a clear abstention.
3. Use dense retrieval, BM25, Reciprocal Rank Fusion and cross-encoder reranking.
4. Filter sources by metadata and role.
5. Ask follow-up questions with isolated session context.
6. Open a synthetic claim and invoke validated business tools.
7. Generate a structured preliminary claim assessment.
8. Route uncertain/missing-evidence cases for human review.
9. Pause and resume the workflow after a reviewer decision.
10. Inspect an audit trail, tool logs and evaluation results.

## One project, nine increments

| Day | Increment | Demonstration |
|---|---|---|
| 32 | Document ingestion + persistent ChromaDB | Ingest, inspect metadata and retrieve chunks |
| 33 | Grounded RAG + hybrid retrieval + reranking + evaluation | Cited answers and retrieval comparison |
| 34 | Metadata access filters + conversational context + knowledge relationships | Role-filtered search and follow-up questions |
| 35 | Gemini function calling + business tools | Claim lookup, coverage check and repair estimate |
| 36 | LangGraph workflow | End-to-end preliminary assessment graph |
| 37 | Specialist agents + human review + memory boundaries | Pause, reviewer decision, resume and audit |
| 38 | MCP server/client + bounded evidence research | Discover and invoke tools through MCP |
| 39 | Reliability + streaming + Google ADK comparison | Retry, fallback, progress events and comparison |
| 40 | Evaluation + regression + production readiness | Integrated release-candidate demo |

Do not create a separate project each day. Extend the same repository and preserve all previous functionality.

## Synthetic data to create

Create at least:
- **6 policy documents:** comprehensive motor, third-party-only, own-damage, theft/fire, deductibles/depreciation, effective dates/renewal/cancellation.
- **5 SOPs:** claim registration, accident evidence/photos, surveyor assignment, estimate validation, escalation/fraud indicators.
- **8 historical claim summaries:** varied claim/damage/policy types, outcomes, reason summaries and repair amount bands.
- **10 structured claims** in JSON or SQLite: include active, pending documents, under review and closed claims; include one policy expired before incident and one missing-evidence case.

Historical cases are contextual examples, not binding policy rules.

## Required document metadata

Every indexed chunk must retain:
```json
{
  "document_id": "POL-001",
  "source_type": "policy",
  "title": "Comprehensive Motor Policy",
  "effective_date": "2026-01-01",
  "version": "1.0",
  "department": "motor_claims",
  "access_level": "claims_officer"
}
```
Use ISO dates. Include `page` or `section` where available. Metadata belongs on every chunk.

## Required business tools

- `get_claim_details(claim_id: str) -> dict`: returns synthetic claim record or `CLAIM_NOT_FOUND`.
- `lookup_policy_coverage(policy_number: str, incident_date: str, damage_type: str) -> dict`: deterministic Python rules return `covered`, `not_covered` or `needs_review`, plus policy period, clauses, exclusions and rule IDs.
- `calculate_repair_estimate(damage_type: str, vehicle_type: str, severity: str) -> dict`: deterministic rate-card calculation with line items and total.
- `search_knowledge(query: str, source_types: list[str] | None, top_k: int) -> list[dict]`: returns passages with citation metadata.
- `create_review_request(claim_id, recommendation, rationale, evidence) -> dict`.
- `record_review_decision(review_id, decision, reviewer_id, reason) -> dict`: accepts `approve`, `override` or `request_more_information`.

Use Pydantic input validation and stable error codes. LLMs may request tools; only application code executes validated functions. Policy decisions must not be made by free-form LLM reasoning.

## End-to-end scenario

Use `CLM-1004` for the main demonstration:
1. Officer opens the claim.
2. `get_claim_details` returns policy number, incident date, damage type and status.
3. `lookup_policy_coverage` applies deterministic synthetic policy rules.
4. RAG retrieves relevant policy clauses and SOP steps from ChromaDB/BM25.
5. `calculate_repair_estimate` returns an indicative amount from a fixed sample rate card.
6. Specialist nodes prepare a preliminary report with citations, missing evidence and uncertainty.
7. Workflow creates a review request and pauses.
8. Reviewer approves progression, overrides with a reason, or requests more information.
9. Workflow resumes and audit history records the outcome.

## Suggested repository

```text
knowledgehub/
├── .env.example  .gitignore  README.md  requirements.txt
├── data/raw/{policies,sops,historical_claims}/
├── data/synthetic_db/{claims,policies,rate_card}.json
├── data/processed/
├── chroma_db/
├── notebooks/{01_ingestion,02_retrieval_rag,03_evaluation}.ipynb
├── src/
│   ├── config/
│   ├── ingestion/{loaders,metadata,chunking,indexer}.py
│   ├── retrieval/{dense,lexical,fusion,reranker,filters}.py
│   ├── rag/{prompts,chain}.py
│   ├── tools/{claims,policy,estimates}.py
│   ├── agents/
│   ├── workflows/{state,claim_graph}.py
│   ├── memory/
│   ├── mcp/{server,client}.py
│   ├── services/
│   ├── api/
│   └── observability/
└── tests/{unit,integration,evaluation}/
```

Create folders progressively. Experiment in notebooks first, then move validated reusable code into `src/`. Keep API, business rules, retrieval and orchestration separate. ChromaDB is the only vector database in scope; do not use pgvector.

## API surface

Implement these endpoints by the end:
- `POST /documents/ingest`
- `POST /knowledge/query`
- `GET /claims/{claim_id}`
- `POST /claims/{claim_id}/preliminary-assessment`
- `POST /claims/{claim_id}/submit-for-review`
- `POST /reviews/{review_id}/decision`
- `GET /cases/{case_id}/audit`

A simple UI is acceptable; the backend behaviour and demonstration evidence matter more than visual polish.
