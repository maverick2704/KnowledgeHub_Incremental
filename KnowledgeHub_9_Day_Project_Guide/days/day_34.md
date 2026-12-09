# Day 34 — Enterprise Filters, Conversational Retrieval and Knowledge Relationships

**Business objective:** Officers need role-appropriate information and must be able to ask follow-up questions without repeating context. Session histories must never leak across users.

## Tasks
1. Implement filters for `source_type`, `department`, `effective_date`/version and `access_level`. For this exercise, `claims_officer` can see `shared` and `claims_officer`; `claims_reviewer` can see those plus `claims_reviewer`. Missing/unknown role must fail closed. Apply filters before context reaches Gemini.
2. Test three-turn conversation:
   - “What is covered under the comprehensive motor policy?”
   - “What about theft?”
   - “Does that still apply if the policy expired before the incident?”
   Implement a query contextualiser that rewrites follow-ups into standalone retrieval queries, while the answer generator still receives the original question.
3. Store context by `session_id`. Prove Session B cannot retrieve Session A's messages. The role/session values must come from trusted application context, not arbitrary prompt text.
4. Build a lightweight knowledge relationship graph in JSON or NetworkX: at least 10 entities and 12 edges. Include Policy, Coverage, Exclusion, Deductible, SOP, EvidenceType, ClaimType and DamageType. Example: `POL-001 -> INCLUDES -> OwnDamageCoverage`; `OwnDamageCoverage -> EXCLUDES -> WearAndTear`; `SOP-002 -> REQUIRES -> AccidentPhotographs`.
5. Implement `find_related_entities(entity_name)` and use one-hop related terms to expand a retrieval query. Preserve access filters during graph expansion.
6. Return applied filters and rewritten query in the query response for debugging.

## Acceptance checks
- Restricted content never reaches unauthorised users.
- Missing role returns no restricted content.
- Follow-up resolves the correct prior topic.
- Sessions remain isolated.
- Entity relationships return expected neighbours and do not bypass filters.

**Demo:** Show role-filtered retrieval, three-turn conversation, cross-session negative test and graph-assisted query expansion.

**Deliverables:** filter layer, session context, query contextualiser, lightweight graph and tests.
