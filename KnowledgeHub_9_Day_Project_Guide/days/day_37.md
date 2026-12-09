# Day 37 — Specialist Agents, Human Review and Memory Boundaries

**Business objective:** Separate policy interpretation from evidence checking, combine both into one preliminary report and require a human reviewer to make the next decision.

## Required specialists
- **Policy Specialist:** receives claim facts and retrieved policy passages; returns applicable clauses, exclusions, conflicts and citations. Cannot calculate estimates or approve claims.
- **Evidence Specialist:** receives claim type and SOP passages; returns required evidence, present/missing items and next process step. Cannot decide coverage.
- **Assessment Coordinator:** combines specialist outputs with structured tool results. Cannot change authoritative tool outputs.

Implement these as LangGraph nodes/subgraphs or isolated worker functions with typed outputs. Add a supervisor/router to dispatch and combine them.

## Human-review flow
1. `create_review_request` stores claim ID, preliminary recommendation, rationale and evidence references.
2. Graph pauses using LangGraph checkpoint/interrupt support.
3. Reviewer submits one of:
   - `approve`: accepts recommendation for progression to next internal step, not claim settlement;
   - `override`: changes recommendation and must supply reason;
   - `request_more_information`: records missing items and keeps case open.
4. Resume the same execution from checkpoint.
5. Preserve the original AI recommendation and store the human decision separately.
6. Record reviewer ID, timestamp, old/new status, decision and reason.

## Memory boundaries
- Graph state: current run data.
- Session memory: recent conversation for one officer session.
- Long-term case record: persisted claim/review/audit data.
Keep separate session IDs and claim IDs; do not mix one user's conversation with another's.

## Tasks
- Add specialist findings to graph state.
- Add supervisor/router and merge logic.
- Implement review persistence and pause/resume.
- Add `POST /claims/{claim_id}/submit-for-review`, `POST /reviews/{review_id}/decision`, `GET /cases/{case_id}/audit`.
- Test approve, override and request-more-information branches.

**Acceptance:** graph pauses/resumes; override requires reason and preserves original recommendation; request-more-information keeps case open; all transitions audited; sessions isolated.

**Demo:** Missing-evidence claim -> specialist findings -> pause -> reviewer requests information -> resume -> audit timeline. Show override on a second claim.

**Deliverables:** specialist workflow, review endpoints/UI, checkpoint persistence, audit trail and tests.
