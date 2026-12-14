"""Coerência entre VERSION, CHANGELOG, SKILL.md e o programa."""
from pathlib import Path
import re
import unittest

ROOT = Path(__file__).resolve().parents[1]


class ReleaseMetadata(unittest.TestCase):
    def setUp(self):
        self.version = (ROOT / "VERSION").read_text(encoding="utf-8").strip()

    def test_version_format(self):
        self.assertRegex(self.version, r"^\d+\.\d+\.\d+$")

    def test_program_matches_version(self):
        source = (ROOT / "scripts" / "prepare_pdb.py").read_text(encoding="utf-8")
        match = re.search(r'^VERSION = "([^"]+)"', source, re.M)
        self.assertIsNotNone(match)
        self.assertEqual(match.group(1), self.version)

    def test_changelog_has_version(self):
        changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
        self.assertIn(f"## {self.version} ", changelog)

    def test_skill_name_is_valid(self):
        text = (ROOT / "SKILL.md").read_text(encoding="utf-8")
        front = text.split("---", 2)[1]
        name = re.search(r"^name:\s*(\S+)\s*$", front, re.M).group(1)
        self.assertRegex(name, r"^[a-z0-9]+(-[a-z0-9]+)*$")
        self.assertLessEqual(len(name), 64)
        self.assertEqual(name, "receptor-docking-mfcc-prep")


if __name__ == "__main__":
    unittest.main()
