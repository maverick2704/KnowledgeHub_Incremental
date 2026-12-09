# Day 35 — Gemini Function Calling and Three Claims Tools

**Business objective:** The assistant must fetch authoritative claim facts and apply deterministic rules rather than inventing claim data or relying on an LLM's guess.

## Implement these exact tools

### Tool A — `get_claim_details(claim_id: str)`
Example input: `{"claim_id":"CLM-1004"}`.
Success returns the claim's ID, policy number, incident date, status, vehicle type, damage type, reported description and stored estimate. Unknown ID returns `{"ok":false,"error_code":"CLAIM_NOT_FOUND"}`.

### Tool B — `lookup_policy_coverage(policy_number: str, incident_date: str, damage_type: str)`
Example input: `{"policy_number":"POLICY-5004","incident_date":"2026-10-18","damage_type":"front_bumper"}`.
Return policy-active-on-date, `coverage_result` (`covered`, `not_covered`, `needs_review`), applicable clause IDs, exclusions checked, deterministic rule IDs and explanation. Implement the decision table in Python over synthetic policy data. Do not ask Gemini to decide coverage.

### Tool C — `calculate_repair_estimate(damage_type: str, vehicle_type: str, severity: str)`
Example input: `{"damage_type":"front_bumper","vehicle_type":"hatchback","severity":"moderate"}`.
Use `data/synthetic_db/rate_card.json`; return line items, parts, labour, tax (if modelled), total, currency and assumptions. Identical inputs must yield identical totals.

## Tasks
1. Create Pydantic request schemas and unit tests for all three functions before connecting Gemini.
2. Register Tools A and B as Gemini function declarations with descriptions that state when each must be called.
3. Implement the function-call cycle: Gemini proposes call -> application validates -> application executes -> tool result is returned to Gemini -> Gemini drafts explanation.
4. Add Tool C and test a prompt that requires all three tools.
5. Log tool name, validated arguments, status, duration and error code. Do not log secrets.

## Demo prompts
- “Review claim CLM-1004. What is its current status and does the policy appear to cover the reported front-bumper damage on the incident date?”
- “For CLM-1004, also provide an indicative repair estimate.”
- “Review claim CLM-9999.” Must return not found, not invented details.

**Acceptance:** correct tool selection; deterministic results; invalid dates/types rejected; model explains returned facts and labels assessment preliminary.

**Deliverables:** three tested tools, Gemini function-calling adapter, logs, schemas and demo transcript.
