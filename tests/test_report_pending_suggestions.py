import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from lqe_report_suggestions import pending_report_candidates, select_report_suggestion


class ReportPendingSuggestionsTests(unittest.TestCase):
    def setUp(self):
        self.final = {"excluded_ids": [{"id": 1, "reason_codes": ["TONE_UNCERTAIN"]}]}
        self.candidates = {
            "routes": [{"id": 1, "risk_route": "independent_verifier"}],
            "entries": [{"id": 1, "candidate_digest": "digest", "reference_target": "แก้ไขแล้ว"}],
        }
        self.review = {"verdicts": [{
            "id": 1, "candidate_digest": "digest", "decision": "human_required",
            "reason_codes": ["TONE_UNCERTAIN"],
            "semantic_verification": {"subjects": {"status": "pass"}, "tone": {"status": "uncertain"}},
            "rule_verifications": [{"rule_id": "rule", "status": "pass"}],
        }]}
        self.full = {"mode": "full", "minor_edits_allowed": True}
        self.optimized = {"mode": "optimized", "minor_edits_allowed": False}
        self.issues = [{"severity": "Minor", "needs_confirmation": True, "edit": None}]

    def project(self):
        return pending_report_candidates(self.final, self.candidates, self.review)

    def select(self, *, policy=None, issues=None, entry=None, protected=False, accepted=None, pending=None):
        return select_report_suggestion(
            {"id": 1}, entry or {}, self.issues if issues is None else issues,
            protected, policy or self.full, accepted or {}, self.project() if pending is None else pending,
        )

    def test_uncertain_candidate_is_report_only(self):
        before = copy.deepcopy((self.final, self.candidates, self.review))
        pending = self.project()
        self.assertEqual(pending[1]["reference_target"], "แก้ไขแล้ว")
        self.assertEqual((self.final, self.candidates, self.review), before)
        text, status, note = self.select()
        self.assertEqual((text, status), ("แก้ไขแล้ว", "建议待确认"))
        self.assertIn("未通过独立验收", note)
        self.assertIn("TONE_UNCERTAIN", note)

    def test_rejected_candidate_not_shown(self):
        self.review["verdicts"][0]["decision"] = "reject"
        self.assertEqual(self.project(), {})
        self.assertEqual(self.select()[0], "")

    def test_hard_reject_not_shown(self):
        self.candidates["routes"][0]["risk_route"] = "hard_reject"
        self.assertEqual(self.project(), {})

    def test_explicit_semantic_failure_not_shown(self):
        self.review["verdicts"][0]["semantic_verification"]["subjects"]["status"] = "fail"
        self.assertEqual(self.project(), {})

    def test_explicit_rule_failure_not_shown(self):
        self.review["verdicts"][0]["rule_verifications"][0]["status"] = "fail"
        self.assertEqual(self.project(), {})

    def test_uncertain_rule_can_be_reported(self):
        verdict = self.review["verdicts"][0]
        verdict["semantic_verification"]["tone"]["status"] = "pass"
        verdict["rule_verifications"][0]["status"] = "uncertain"
        self.assertIn(1, self.project())

    def test_no_uncertain_check_not_shown(self):
        self.review["verdicts"][0]["semantic_verification"]["tone"]["status"] = "pass"
        self.assertEqual(self.project(), {})

    def test_digest_mismatch_not_shown(self):
        self.review["verdicts"][0]["candidate_digest"] = "stale"
        self.assertEqual(self.project(), {})

    def test_missing_candidate_or_review_not_shown(self):
        self.assertEqual(pending_report_candidates(self.final, self.candidates, None), {})
        self.candidates["entries"] = []
        self.assertEqual(self.project(), {})

    def test_accepted_and_protected_priority(self):
        self.assertEqual(self.select(accepted={1: "accepted"}), ("accepted", "建议待确认", ""))
        self.assertEqual(self.select(protected=True, accepted={1: "accepted"}), ("", "已保护", ""))

    def test_existing_local_correction_priority(self):
        self.assertEqual(self.select(entry={"corrected": "safe"}), ("safe", "部分修正，仍需确认", ""))
        issues = [{"severity": "Minor", "needs_confirmation": False, "edit": {}}]
        self.assertEqual(self.select(entry={"corrected": "safe"}, issues=issues), ("safe", "可直接采用", ""))

    def test_optimized_and_clean_segments_unchanged(self):
        self.assertEqual(self.select(policy=self.optimized)[0], "")
        self.assertEqual(self.select(policy=self.optimized, issues=[{"severity": "Major"}])[0], "")
        self.assertEqual(self.select(issues=[]), ("", "", ""))


if __name__ == "__main__":
    unittest.main()
