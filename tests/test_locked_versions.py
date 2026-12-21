"""Version badges require exact, internally consistent npm lockfile resolutions."""
import importlib.util
import json
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("badges", Path(__file__).resolve().parents[1] / "scripts" / "badges.py")
badges = importlib.util.module_from_spec(spec)
spec.loader.exec_module(badges)


class LockedVersionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "README.md").write_text("# Example\n\nKeep this paragraph.\n", encoding="utf-8")

    def fixture(self, requested="^18.0.0", lock_version="18.2.0", lock_requested=None, lockfile_version=3):
        manifest = {"dependencies": {"react": requested}}
        lock = {
            "name": "fixture",
            "lockfileVersion": lockfile_version,
            "packages": {
                "": {"dependencies": {"react": requested if lock_requested is None else lock_requested}},
                "node_modules/react": {"version": lock_version}
            }
        }
        (self.root / "package.json").write_text(json.dumps(manifest), encoding="utf-8")
        (self.root / "package-lock.json").write_text(json.dumps(lock), encoding="utf-8")

    def test_exact_resolution_is_labeled_as_locked(self):
        self.fixture()
        self.assertEqual(badges.locked_versions(self.root), {"React": "18.2.0"})
        self.assertIn("React 18.2.0 (locked)", badges.generate(self.root))

    def test_manifest_range_alone_is_not_a_version(self):
        (self.root / "package.json").write_text('{"dependencies":{"react":"^18.0.0"}}')
        self.assertEqual(badges.locked_versions(self.root), {})
        rendered = badges.generate(self.root)
        self.assertIn("React", rendered)
        self.assertNotIn("18.0.0", rendered)

    def test_mismatch_does_not_claim_version(self):
        self.fixture(lock_requested="^17.0.0")
        self.assertEqual(badges.locked_versions(self.root), {})

    def test_nonnumeric_resolution_is_not_claimed(self):
        self.fixture(lock_version="file:../react")
        self.assertEqual(badges.locked_versions(self.root), {})

    def test_old_lock_format_is_not_claimed(self):
        self.fixture(lockfile_version=1)
        self.assertEqual(badges.locked_versions(self.root), {})

    def test_malformed_dependency_section_is_safe(self):
        self.fixture()
        (self.root / "package.json").write_text('{"dependencies":["react"]}')
        self.assertEqual(badges.locked_versions(self.root), {})

    def test_repeated_generation_is_stable(self):
        self.fixture()
        self.assertTrue(badges.apply(self.root, write=True)[0])
        original = (self.root / "README.md").read_text()
        self.assertFalse(badges.apply(self.root, write=True)[0])
        self.assertEqual(original, (self.root / "README.md").read_text())
        self.assertIn("Keep this paragraph.", original)


if __name__ == "__main__":
    unittest.main()