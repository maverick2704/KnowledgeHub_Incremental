from ..ingestion.indexer import DATABASE, open_collection
from ..services.reliability import read_database
from ..retrieval.evidence import cite_passage, search_claim_evidence
from ..retrieval.filters import ACCESS_BY_ROLE
from ..tools.claims import get_claim_details
from ..tools.policy import lookup_policy_coverage
from ..tools.schemas import ClaimInput


MAX_TOOL_CALLS = 5
MAX_PASSAGES = 5


def search_knowledge(claim, policy_result, access_levels):
    if (DATABASE / "chroma.sqlite3").is_file():
        collection = open_collection()
        if read_database(collection.count):
            return {
                "ok": True,
                "passages": search_claim_evidence(collection, claim, policy_result, access_levels, sop_limit=3),
            }
    return {"ok": False, "error_code": "KNOWLEDGE_BASE_UNAVAILABLE", "passages": []}


def research_claim(claim_id: str, role: str):
    claim_id = ClaimInput(claim_id=claim_id).claim_id
    if role not in ACCESS_BY_ROLE:
        raise ValueError("Unknown research role.")

    calls = []
    errors = []

    def call(tool, *args):
        if len(calls) >= MAX_TOOL_CALLS:
            raise RuntimeError("Research tool call limit reached.")
        result = tool(*args)
        entry = {"tool": tool.__name__, "status": "completed" if result["ok"] else "error"}
        if not result["ok"]:
            entry["error_code"] = result["error_code"]
            errors.append(entry)
        calls.append(entry)
        return result

    findings = []
    evidence = []
    claim_result = call(get_claim_details, claim_id)
    status = "claim_not_found"
    if claim_result["ok"]:
        claim = claim_result["claim"]
        policy = call(lookup_policy_coverage, claim["policy_number"], claim["incident_date"], claim["damage_type"])
        search = call(search_knowledge, claim, policy, ACCESS_BY_ROLE[role])
        evidence = [
            {"citation": cite_passage(passage), "excerpt": passage["text"]}
            for passage in search["passages"][:MAX_PASSAGES]
        ]
        findings.append({
            "statement": (
                f'{claim_id} is {claim["claim_status"].replace("_", " ")}. '
                f'The record describes {claim["damage_type"].replace("_", " ")} '
                f'on {claim["incident_date"]} under {claim["policy_number"]}.'
            ),
            "sources": [{"tool": "get_claim_details", "record_id": claim_id}],
        })
        if policy["ok"]:
            policy_docs = {clause.split(" ", 1)[0] for clause in policy["applicable_clauses"]}
            related_citations = [
                item["citation"] for item in evidence if item["citation"]["document_id"] in policy_docs
            ]
            findings.append({
                "statement": f'Coverage check: {policy["coverage_result"].replace("_", " ")}. {policy["reason"]}',
                "sources": [{
                    "tool": "lookup_policy_coverage", "record_id": claim["policy_number"],
                    "rule_ids": policy["rule_ids"], "applicable_clauses": policy["applicable_clauses"],
                }],
                "related_citations": related_citations,
            })
        missing = [item.replace("_", " ") for item in claim["evidence_missing"]]
        if missing:
            findings.append({
                "statement": f"The claim record flags these evidence items: {', '.join(missing)}.",
                "sources": [{"tool": "get_claim_details", "record_id": claim_id}],
            })
        status = "completed" if not errors and evidence else "partial"

    return {
        "claim_id": claim_id,
        "status": status,
        "findings": findings,
        "evidence": evidence,
        "tool_calls": calls,
        "tool_call_count": len(calls),
        "max_tool_calls": MAX_TOOL_CALLS,
        "errors": errors,
    }
