# Day 39 — Reliability, Streaming and Google ADK Comparison

**Business objective:** Make the application resilient and transparent during execution. Officers should see progress and failures must not create duplicate review requests or false success states.

## Tasks
1. Set explicit timeouts for Gemini generation/function calling, embeddings, MCP calls and database calls.
2. Retry only transient failures (timeouts, rate limits, temporary service errors), with maximum 2 retries and bounded backoff. Do not retry validation errors, not-found, permission denied or deterministic business-rule outcomes.
3. Add idempotency key to review-request creation. Repeating the same request with the same key must not create duplicate review records.
4. If Gemini remains unavailable after retries, return retrieved citations plus a clear generation-unavailable message. Never claim the tool succeeded if it failed.
5. Stream safe progress events: `claim_loaded`, `policy_checked`, `evidence_retrieved`, `estimate_calculated`, `specialists_completed`, `review_required`, `completed`, `failed`. Include claim ID, execution ID, timestamp and short user-safe message. Never stream hidden chain-of-thought.
6. Build a small Google ADK proof of concept for only this workflow: input claim ID; tools `get_claim_details` and `search_knowledge`; output concise claim context summary with citations.
7. Compare LangGraph and ADK: tool registration, invocation, session/state, control flow, and suitability for this use case. Do not rebuild all of KnowledgeHub in ADK.

## Failure simulations
- One transient timeout then success.
- Repeated timeout beyond retry cap.
- Invalid claim ID (no retry).
- Gemini unavailable (fallback with citations).
- Same review request submitted twice (one stored request only).

**Acceptance:** max two retries; non-transient errors not retried; duplicate prevented; event order correct; failures not shown as completed; ADK POC returns equivalent business output.

**Demo:** streamed successful assessment, transient recovery, exhausted retry and ADK comparison.

**Deliverables:** retry/timeout policy, fallback, idempotency test, streaming endpoint/UI, ADK POC and comparison note.
