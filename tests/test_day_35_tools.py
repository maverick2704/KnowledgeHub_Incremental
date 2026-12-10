import sys
import unittest
from pathlib import Path

from pydantic import ValidationError

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from knowledgehub.tools.claims import get_claim_details
from knowledgehub.tools.estimates import calculate_repair_estimate
from knowledgehub.tools.policy import lookup_policy_coverage


class Day35ToolsTest(unittest.TestCase):
    def test_claim_lookup(self):
        self.assertEqual(get_claim_details("CLM-1004")["claim"]["policy_number"], "POLICY-5004")
        self.assertEqual(get_claim_details("CLM-9999")["error_code"], "CLAIM_NOT_FOUND")

    def test_policy_rules(self):
        for policy, day, damage, rule, active in [
            ("POLICY-5004", "2026-10-18", "front_bumper", "OD-ACC-001", True),
            ("POLICY-5005", "2026-02-12", "side_mirror", "PERIOD-001", False),
            ("POLICY-5002", "2026-03-18", "front_bumper", "TP-OWN-001", True),
            ("POLICY-5007", "2026-08-01", "front_fender", "CANCEL-001", False),
        ]:
            with self.subTest(rule=rule):
                result = lookup_policy_coverage(policy, day, damage)
                self.assertEqual(result["rule_ids"], [rule])
                self.assertEqual(result["coverage_result"], "needs_review" if rule == "OD-ACC-001" else "not_covered")
                self.assertEqual(result["policy_active_on_incident_date"], active)
        with self.assertRaises(ValidationError):
            lookup_policy_coverage("POLICY-5004", "2026-02-30", "front_bumper")

    def test_repair_estimate(self):
        estimate = calculate_repair_estimate("front_bumper", "hatchback", "moderate")
        self.assertEqual(estimate["total"], 29500)
        self.assertEqual(estimate, calculate_repair_estimate("front_bumper", "hatchback", "moderate"))
        self.assertEqual(calculate_repair_estimate("theft", "hatchback", "minor")["error_code"], "ESTIMATE_UNAVAILABLE")
        with self.assertRaises(ValidationError):
            calculate_repair_estimate("unknown_part", "hatchback", "minor")
