#!/usr/bin/env python3
"""Tests for scripts/check-skill.py: frontmatter, links, orphans, manifests.

Read-only on the real repo, plus a few temporary repositories that carry a
deliberate defect so the checker's error paths are proven to fire.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests._support import CHECK_SKILL, REPO_ROOT, load_module

checker = load_module("check_skill", CHECK_SKILL)


def write(root: Path, relative: str, text: str) -> Path:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def minimal_repo(root: Path) -> None:
    """A repository that passes the checker, used as the mutation base."""
    write(
        root,
        ".claude-plugin/plugin.json",
        json.dumps({"name": "demo", "version": "0.1.0", "description": "d"}),
    )
    write(
        root,
        ".claude-plugin/marketplace.json",
        json.dumps({"name": "demo", "plugins": [{"name": "demo"}]}),
    )
    write(
        root,
        "skills/demo/SKILL.md",
        "---\nname: demo\ndescription: A demo skill.\n---\n\n# Demo\n",
    )
    write(root, "README.md", "# Demo\n")


class RealRepositoryTest(unittest.TestCase):
    def test_the_shipped_repository_passes(self):
        problems = checker.check_repo(REPO_ROOT)
        errors = [p for p in problems if p.level == "error"]
        self.assertEqual([], errors, "\n".join(str(p) for p in errors))

    def test_the_three_skills_are_present(self):
        for name in ("cli-rust-best-practices", "cli-rust-port", "cli-rust-review"):
            self.assertTrue((REPO_ROOT / "skills" / name / "SKILL.md").is_file())


class FrontmatterTest(unittest.TestCase):
    def test_a_missing_frontmatter_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            minimal_repo(root)
            write(root, "skills/demo/SKILL.md", "# Demo\n")
            problems = checker.check_repo(root)
            self.assertTrue(
                any("frontmatter" in p.message for p in problems),
                problems,
            )

    def test_the_name_must_equal_the_folder_name(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            minimal_repo(root)
            write(
                root,
                "skills/demo/SKILL.md",
                "---\nname: other\ndescription: A demo skill.\n---\n\n# Demo\n",
            )
            problems = checker.check_repo(root)
            self.assertTrue(
                any("must equal the folder name" in p.message for p in problems),
                problems,
            )

    def test_an_unknown_frontmatter_key_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            minimal_repo(root)
            write(
                root,
                "skills/demo/SKILL.md",
                "---\nname: demo\ndescription: A demo skill.\nversion: 2\n---\n\n# Demo\n",
            )
            problems = checker.check_repo(root)
            self.assertTrue(
                any("unknown frontmatter key" in p.message for p in problems),
                problems,
            )

    def test_an_over_long_description_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            minimal_repo(root)
            write(
                root,
                "skills/demo/SKILL.md",
                "---\nname: demo\ndescription: %s\n---\n\n# Demo\n" % ("x" * 1100),
            )
            problems = checker.check_repo(root)
            self.assertTrue(
                any("description exceeds" in p.message for p in problems),
                problems,
            )


class LinkTest(unittest.TestCase):
    def test_a_broken_relative_link_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            minimal_repo(root)
            write(
                root,
                "skills/demo/SKILL.md",
                "---\nname: demo\ndescription: A demo skill.\n---\n\n"
                "See [missing](references/missing.md).\n",
            )
            problems = checker.check_repo(root)
            self.assertTrue(
                any("broken link" in p.message for p in problems), problems
            )

    def test_an_orphan_reference_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            minimal_repo(root)
            write(root, "skills/demo/references/digest.md", "# Digest\n")
            problems = checker.check_repo(root)
            self.assertTrue(
                any("orphan reference" in p.message for p in problems), problems
            )

    def test_a_linked_reference_is_not_an_orphan(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            minimal_repo(root)
            write(root, "skills/demo/references/digest.md", "# Digest\n")
            write(
                root,
                "skills/demo/SKILL.md",
                "---\nname: demo\ndescription: A demo skill.\n---\n\n"
                "See [digest](references/digest.md).\n",
            )
            problems = checker.check_repo(root)
            self.assertFalse(
                any("orphan reference" in p.message for p in problems), problems
            )


class ManifestTest(unittest.TestCase):
    def test_the_marketplace_name_must_match_the_plugin(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            minimal_repo(root)
            write(
                root,
                ".claude-plugin/marketplace.json",
                json.dumps({"name": "other", "plugins": [{"name": "other"}]}),
            )
            problems = checker.check_repo(root)
            self.assertTrue(
                any("does not match" in p.message for p in problems), problems
            )

    def test_the_changelog_needs_a_version_section(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            minimal_repo(root)
            write(root, "CHANGELOG.md", "# Changelog\n\nNothing yet.\n")
            problems = checker.check_repo(root)
            self.assertTrue(
                any("Unreleased" in p.message for p in problems), problems
            )

    def test_the_changelog_needs_the_compare_link(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            minimal_repo(root)
            write(
                root,
                "CHANGELOG.md",
                "# Changelog\n\n## [0.1.0]\n\n- First.\n",
            )
            problems = checker.check_repo(root)
            self.assertTrue(
                any("compare link" in p.message for p in problems), problems
            )


class CommandLineTest(unittest.TestCase):
    def test_a_clean_repository_exits_zero(self):
        result = subprocess.run(
            [sys.executable, str(CHECK_SKILL), str(REPO_ROOT)],
            capture_output=True,
            text=True,
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)

    def test_a_missing_path_exits_one(self):
        result = subprocess.run(
            [sys.executable, str(CHECK_SKILL), "/nonexistent/path"],
            capture_output=True,
            text=True,
        )
        self.assertEqual(1, result.returncode)


if __name__ == "__main__":
    unittest.main()
