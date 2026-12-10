from .data import load_data
from .schemas import ClaimInput


def get_claim_details(claim_id: str):
    claim_id = ClaimInput(claim_id=claim_id).claim_id
    for claim in load_data("claims.json"):
        if claim["claim_id"] == claim_id:
            return {"ok": True, "claim": claim}
    return {"ok": False, "error_code": "CLAIM_NOT_FOUND", "message": f"No claim found for {claim_id}."}
