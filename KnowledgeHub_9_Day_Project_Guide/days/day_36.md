# Day 36 — LangGraph Claim Assessment Workflow

**Business objective:** Convert the separate tool demo into a controlled workflow that performs a repeatable preliminary assessment and exposes its execution state.

## State fields
`claim_id`, `claim`, `policy_result`, `retrieved_evidence`, `estimate`, `preliminary_report`, `missing_information`, `errors`, `status`.

## Required nodes
1. `load_claim`: calls `get_claim_details`.
2. `check_policy`: calls `lookup_policy_coverage`.
3. `retrieve_evidence`: calls Day 33/34 retrieval with role filters.
4. `calculate_estimate`: calls `calculate_repair_estimate`.
5. `prepare_assessment`: produces structured report with summary, policy result, citations, missing evidence, estimate and uncertainty.
6. `route_assessment`: chooses route using structured state fields, not free-form model text.

## Required routes
- Claim not found -> controlled error and END.
- Policy inactive on incident date -> `needs_review`.
- Mandatory evidence missing -> `needs_information`.
- Otherwise -> `ready_for_human_review`.

All cases still require human review. These routes determine the reason and next action, not whether the model can settle a claim.

## Tasks
1. Implement each node as a separately testable function.
2. Build the StateGraph with START, normal edges and conditional edges.
3. Add a maximum-step/recursion guard.
4. Add checkpoint persistence and execution trace (node, duration, status, safe output summary).
5. Expose `POST /claims/{claim_id}/preliminary-assessment`.
6. Return structured output with claim ID, policy status, coverage result, citations, missing information, estimate, recommendation and status.

**Acceptance:** known claim runs expected nodes; unknown claim exits early; expired policy and missing evidence route correctly; no node overwrites authoritative claim facts; execution is bounded and inspectable.

**Demo:** Run CLM-1004 and an expired-policy claim; show graph, state and trace.

**Deliverables:** graph, typed state, routing tests, API endpoint and trace.
