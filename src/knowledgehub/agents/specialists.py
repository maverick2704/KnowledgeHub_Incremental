from typing import TypedDict


class PolicyFindings(TypedDict):
    policy_number: str
    applicable_clauses: list[str]
    exclusions_checked: list[str]
    conflicts: list[str]
    missing_policy_sources: list[str]
    citations: list[dict]


class EvidenceFindings(TypedDict):
    claim_type: str
    required_evidence: list[str]
    present: list[str]
    missing: list[str]
    conditional: list[str]
    next_step: str
    citations: list[dict]


def check_policy_findings(claim, policy_result, citations) -> PolicyFindings:
    clauses = policy_result.get("applicable_clauses", [])
    expected_sources = {clause.split(" ", 1)[0] for clause in clauses}
    policy_citations = [
        citation for citation in citations if citation["source_type"] == "policy"
        and citation["document_id"] in expected_sources
    ]
    conflicts = []
    if policy_result.get("policy_active_on_incident_date") is False and policy_result.get("coverage_result") == "covered":
        conflicts.append("Coverage result conflicts with the inactive policy status.")
    return {
        "policy_number": claim["policy_number"],
        "applicable_clauses": clauses,
        "exclusions_checked": policy_result.get("exclusions_checked", []),
        "conflicts": conflicts,
        "missing_policy_sources": sorted(expected_sources - {c["document_id"] for c in policy_citations}),
        "citations": policy_citations,
    }


def check_evidence_findings(claim, missing, conditional, passages, citations) -> EvidenceFindings:
    requirements = []
    evidence_ids = set()
    headings = {"required evidence", "required information", "pre-assignment checks"}
    for passage in passages:
        if passage["metadata"]["source_type"] != "sop":
            continue
        reading_requirements = False
        for line in passage["text"].splitlines():
            line = line.strip()
            if line.lower() in headings:
                reading_requirements = True
            elif line.lower() in {"procedure", "control points", "escalation"}:
                reading_requirements = False
            elif reading_requirements and line:
                requirements.append(line.removeprefix("- "))
                evidence_ids.add(passage["chunk_id"])
    return {
        "claim_type": "motor",
        "required_evidence": list(dict.fromkeys(requirements)),
        "present": claim["evidence_present"],
        "missing": missing,
        "conditional": conditional,
        "next_step": "Request the recorded missing items." if missing else "Send the evidence checklist to the reviewer.",
        "citations": [citation for citation in citations if citation["chunk_id"] in evidence_ids],
    }
