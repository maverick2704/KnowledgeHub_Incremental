from .search import search_rankings


def search_claim_evidence(collection, claim, policy_result, access_levels, sop_limit=2):
    """Find at most two policy passages and a small number of SOP passages."""
    damage = claim["damage_type"].replace("_", " ")
    policy_ids = list(dict.fromkeys(
        clause.split(" ", 1)[0] for clause in policy_result.get("applicable_clauses", [])
    ))
    policy_query = f"motor policy coverage {damage} {policy_result.get('reason', '')}"
    missing = " ".join(claim["evidence_missing"]).replace("_", " ")
    sop_query = f"required claim evidence {damage} {missing}"

    policy = search_rankings(
        collection, policy_query, ["policy"], 2, method="bm25",
        access_levels=access_levels, document_ids=policy_ids,
    )["bm25"]
    procedures = search_rankings(
        collection, sop_query, ["sop"], sop_limit, method="bm25", access_levels=access_levels,
    )["bm25"]
    return policy + procedures


def cite_passage(passage):
    return {"chunk_id": passage["chunk_id"], **{
        field: passage["metadata"][field]
        for field in ("document_id", "title", "source_type", "page", "section")
        if field in passage["metadata"]
    }}
