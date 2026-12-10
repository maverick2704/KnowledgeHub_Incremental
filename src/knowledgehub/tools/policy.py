from datetime import date

from .data import load_data
from .schemas import CoverageInput


def lookup_policy_coverage(policy_number: str, incident_date: str, damage_type: str):
    request = CoverageInput(
        policy_number=policy_number, incident_date=incident_date, damage_type=damage_type,
    )
    policy = next(
        (row for row in load_data("policies.json") if row["policy_number"] == request.policy_number),
        None,
    )
    if policy is None:
        return {"ok": False, "error_code": "POLICY_NOT_FOUND"}

    start = date.fromisoformat(policy["effective_date"])
    end = date.fromisoformat(policy["expiry_date"])
    cancelled = policy["cancelled_effective_date"]
    day = request.incident_date
    active = start <= day <= end and (not cancelled or day < date.fromisoformat(cancelled))
    clauses = []
    exclusions = []
    rule_id = None
    if not start <= day <= end:
        rule_id = "PERIOD-001"
        clauses = ["POL-006 §1"]
    elif cancelled and day >= date.fromisoformat(cancelled):
        rule_id = "CANCEL-001"
        clauses = ["POL-006 §3"]
    elif policy["policy_type"] == "third_party_only":
        rule_id = "TP-OWN-001"
        clauses = ["POL-002 §2"]
        exclusions = ["Own-vehicle damage under third-party-only cover"]
    elif policy["policy_type"] == "comprehensive":
        # These damage labels describe the insured vehicle in the training dataset.
        if damage_type in {"wear_and_tear", "engine_failure", "mechanical_breakdown"}:
            rule_id = "WEAR-001"
            clauses = ["POL-001 §5", "POL-003 §3"]
            exclusions = ["Wear and tear or standalone mechanical breakdown"]
        elif damage_type == "theft":
            rule_id = "THEFT-001"
            clauses = ["POL-001 §3", "POL-004 §1", "POL-004 §3"]
        elif damage_type == "fire_damage":
            rule_id = "FIRE-001"
            clauses = ["POL-001 §3", "POL-004 §2", "POL-004 §3"]
        elif damage_type in {"front_bumper", "rear_bumper", "rear_door", "front_fender", "side_mirror"}:
            rule_id = "OD-ACC-001"
            clauses = ["POL-001 §2", "POL-003 §2"]

    rules = load_data("coverage_rules.json")["rules"]
    rule = next((row for row in rules if row["rule_id"] == rule_id), None)
    return {
        "ok": True,
        "policy_active_on_incident_date": active,
        "coverage_result": rule["result"] if rule else "needs_review",
        "applicable_clauses": clauses,
        "exclusions_checked": exclusions,
        "rule_ids": [rule_id] if rule_id else [],
        "reason": rule["reason"] if rule else "No explicit training rule matches. Refer for review.",
    }
