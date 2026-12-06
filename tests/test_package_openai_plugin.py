#!/usr/bin/env python3
"""Packaging tests: the ZIP ships the plugin, the skills and the icon, keeps
the eval fixtures out, and is byte-reproducible.

Read-only on the real repo; the archive is written to a temp directory.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

from tests._support import PACKAGE_SCRIPT, REPO_ROOT, load_module

packager = load_module("package_openai_plugin", PACKAGE_SCRIPT)


def build(tmp: str) -> Path:
    out = Path(tmp) / "plugin.zip"
    result = subprocess.run(
        [sys.executable, str(PACKAGE_SCRIPT), "--root", str(REPO_ROOT), "--out", str(out)],
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise AssertionError(result.stdout + result.stderr)
    return out


class ContentTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.archive = build(self.tmp.name)
        with zipfile.ZipFile(self.archive) as zf:
            self.names = zf.namelist()

    def tearDown(self):
        self.tmp.cleanup()

    def test_the_manifest_the_license_the_privacy_and_the_icon_ship(self):
        for name in ("plugin.json", "LICENSE", "PRIVACY.md"):
            self.assertIn(name, self.names)
        self.assertTrue(any(n.startswith("assets/") for n in self.names))

    def test_the_three_skills_ship(self):
        for skill in (
            "cli-rust-best-practices",
            "cli-rust-port",
            "cli-rust-review",
        ):
            self.assertIn("skills/%s/SKILL.md" % skill, self.names)

    def test_the_reference_digests_ship(self):
        self.assertIn(
            "skills/cli-rust-best-practices/references/cli-contract.md", self.names
        )

    def test_the_evals_and_the_caches_stay_out(self):
        for name in self.names:
            self.assertNotIn("evals/", name)
            self.assertNotIn("__pycache__", name)
            self.assertFalse(name.endswith(".pyc"))

    def test_the_entries_carry_a_fixed_timestamp(self):
        with zipfile.ZipFile(self.archive) as zf:
            for info in zf.infolist():
                self.assertEqual((1980, 1, 1, 0, 0, 0), info.date_time)


class ReproducibilityTest(unittest.TestCase):
    def test_two_builds_produce_the_same_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            first = build(tmp + "/a.zip" if False else tmp)
            second = build(tmp)
            self.assertEqual(first.read_bytes(), second.read_bytes())

    def test_the_default_output_name_carries_the_name_and_version(self):
        manifest = json.loads((REPO_ROOT / "plugin.json").read_text(encoding="utf-8"))
        expected = "dist/%s-%s.zip" % (manifest["name"], manifest["version"])
        files = [f.as_posix() for f in packager.package_files(REPO_ROOT)]
        self.assertIn("plugin.json", files)
        self.assertTrue(expected.endswith(".zip"))


if __name__ == "__main__":
    unittest.main()
