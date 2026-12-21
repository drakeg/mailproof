"""Regression tests for structured audit and local exception policy."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("audit", Path(__file__).resolve().parents[1] / "scripts" / "audit.py")
audit_module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(audit_module)


class AuditTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_reports_missing_documents_and_failure(self):
        report = audit_module.audit(self.root)
        self.assertEqual(report["status"], "fail")
        self.assertIn("README.md", report["missing"])
        self.assertEqual(report["exceptions"], [])
        self.assertEqual(report["errors"], [])

    def test_valid_exemption_is_reported_not_hidden(self):
        (self.root / ".madmallard-standards.json").write_text(json.dumps({
            "version": 1, "ignore_missing": ["SECURITY.md"], "reason": "Inherited corporate policy"
        }))
        report = audit_module.audit(self.root)
        self.assertIn("SECURITY.md", report["exceptions"])
        self.assertNotIn("SECURITY.md", report["missing"])
        self.assertEqual(report["status"], "fail")

    def test_all_exemptions_result_in_pass(self):
        (self.root / ".madmallard-standards.json").write_text(json.dumps({
            "version": 1, "ignore_missing": list(audit_module.REQUIRED),
            "reason": "Test fixture only"
        }))
        report = audit_module.audit(self.root)
        self.assertEqual(report["status"], "pass")
        self.assertEqual(report["missing"], [])
        self.assertEqual(set(report["exceptions"]), set(audit_module.REQUIRED))

    def test_missing_reason_fails_closed(self):
        (self.root / ".madmallard-standards.json").write_text(
            '{"version":1,"ignore_missing":["README.md"]}'
        )
        report = audit_module.audit(self.root)
        self.assertEqual(report["status"], "fail")
        self.assertIn("README.md", report["missing"])
        self.assertTrue(report["errors"])

    def test_malformed_json_fails_closed(self):
        (self.root / ".madmallard-standards.json").write_text("{")
        self.assertEqual(audit_module.audit(self.root)["status"], "fail")
        self.assertTrue(audit_module.audit(self.root)["errors"])

    def test_unknown_and_duplicate_exemptions_refused(self):
        (self.root / ".madmallard-standards.json").write_text(json.dumps({
            "version": 1, "ignore_missing": ["README.md", "README.md", "other.txt"],
            "reason": "Tests"
        }))
        report = audit_module.audit(self.root)
        self.assertEqual(report["exceptions"], [])
        self.assertEqual(report["status"], "fail")
        self.assertTrue(any("duplicate" in e for e in report["errors"]))
        self.assertTrue(any("unsupported" in e for e in report["errors"]))

    def test_complete_repo_passes_without_exemptions(self):
        for filename in audit_module.REQUIRED:
            (self.root / filename).write_text("# Present\n")
        self.assertEqual(audit_module.audit(self.root)["status"], "pass")

    def test_non_object_policy_fails_closed(self):
        (self.root / ".madmallard-standards.json").write_text("[]")
        self.assertTrue(audit_module.audit(self.root)["errors"])


if __name__ == "__main__":
    unittest.main()