"""Recognize explicit record requests before handing off to the existing chat or search."""

import re

from ..tools.data import load_data


def route_question(question, active_claim):
    wording = question.lower()
    claims = set(re.findall(r"\bCLM\s*-\s*([0-9]+)\b", question, re.I))
    policies = set(re.findall(r"\bPOLICY[\s-]+([0-9]+)\b", question, re.I))
    if len(claims) + len(policies) > 1:
        return "clarify", "Please ask about one claim or policy at a time."
    if policies:
        return "policy_record", f"POLICY-{policies.pop()}"
    if claims:
        return "claim", f"CLM-{claims.pop()}"
    if re.search(r"\b(rate card|labour rates|labor rates|severity multipliers)\b", wording):
        return "rate_card", None
    if re.search(r"\b(coverage rules|rule IDs|decision table)\b", wording, re.I):
        return "coverage_rules", None
    if re.fullmatch(r"(hi|hello|hey|good morning|good afternoon)[!. ]*", wording):
        return "greeting", "Hi! Ask about a claim, a policy number, or a procedure."
    if re.search(
        r"\b(?:what did|what was|which items did).{0,35}\b(?:review|reviewer).{0,25}\b(?:request|ask|need)|"
        r"\b(?:review|reviewer) requested\b|\b(?:latest )?review decision\b",
        wording,
    ):
        if active_claim:
            return "claim", active_claim
        return "clarify", "Which claim do you mean? Include a claim ID such as CLM-1004."
    if re.search(r"\b(this claim|the claim|this case|the case|reviewer|review decision|my claim)\b", wording):
        if active_claim:
            return "claim", active_claim
        return "clarify", "Which claim do you mean? Include a claim ID such as CLM-1004."
    if active_claim and re.search(
        r"\b(missing|they request|still need|which photos|what evidence|is it covered|was it active|what about)\b",
        wording,
    ):
        return "claim", active_claim
    return "documents", None


def lookup_record(route, identifier):
    if route == "policy_record":
        policy = next((row for row in load_data("policies.json") if row["policy_number"] == identifier), None)
        if policy is None:
            return f"No policy record found for {identifier}.", None
        answer = (
            f"**{identifier}** is a {policy['policy_type'].replace('_', ' ')} policy. "
            f"It runs from **{policy['effective_date']}** to **{policy['expiry_date']}** "
            f"and has a **₹{policy['deductible_inr']:,}** deductible. "
            f"Its policy wording is **{policy['document_id']}**."
        )
        return answer, policy
    if route == "coverage_rules":
        rules = load_data("coverage_rules.json")
        return "\n".join(f"- **{rule['rule_id']}** — {rule['reason']}" for rule in rules["rules"]), rules
    card = load_data("rate_card.json")
    return f"**{card['rate_card_id']}** lists parts, labour rates, severity multipliers, and tax.", card
