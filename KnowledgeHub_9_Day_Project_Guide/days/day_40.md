# Day 40 — Evaluation, Regression and Production-Ready Release Candidate

**Business objective:** Prove the whole KnowledgeHub application is grounded, traceable, testable and safe enough for a controlled internal pilot using synthetic data.

## Tasks
1. Assemble evaluation suite:
   - 20 RAG golden questions;
   - 10 tool-call test cases;
   - 8 graph-routing cases;
   - 3 human-review branch cases;
   - 5 reliability/failure cases.
2. Keep scorecards separate:
   - Retrieval: Recall@5, MRR, optionally nDCG@5.
   - Answers: citation validity, faithfulness, relevance, abstention accuracy.
   - Tools: correct selection, schema validity, deterministic result accuracy.
   - Workflow: route correctness, bounded steps, checkpoint/resume, audit completeness.
   - Reliability: retry cap, timeout, idempotency and fallback.
3. Run regression tests whenever prompts, chunking, embedding model, retrieval settings or tool descriptions change. Save a baseline report and compare new results.
4. Complete production-readiness checklist: environment-based config, secret handling, structured logs and correlation IDs, role checks before retrieval/tool execution, safe errors, input limits, bounded calls, audit events, health endpoint, Dockerfile, Chroma rebuild/backup instructions and synthetic-data retention/deletion approach.
5. Run the integrated scenario:
   - officer opens CLM-1004;
   - claim tool returns facts;
   - coverage tool checks incident date and damage type;
   - RAG retrieves policy/SOP evidence;
   - estimate tool calculates indicative amount;
   - specialists create structured preliminary report;
   - graph creates review request and pauses;
   - reviewer overrides or requests information with reason;
   - graph resumes and audit records outcome.
6. Prepare architecture diagram, workflow/sequence diagram, API list, evaluation summary, test results, limitations and a short walkthrough.

**Final acceptance:** fresh setup works from README; ingestion and ChromaDB retrieval reproducible; end-to-end scenario works; no autonomous settlement; citations valid or abstention; tools deterministic; review pause/resume audited; MCP tools discoverable; retries/fallback/streaming tested.

**Demo:** use the 10–12 minute sequence in `guides/final_demo_and_rubric.md`.

**Deliverables:** complete KnowledgeHub release candidate, tests, evaluation report, setup/Docker instructions, architecture and demo.
