#!/usr/bin/env python3
"""Skill contract tests: the three skills exist, name their triggers, cite
the playbook, keep their reference digests linked, and stay under the line
budget.

Read-only on the real repo.
"""

from __future__ import annotations

import re
import unittest

from tests._support import ENGINE, REPO_ROOT, SKILL_NAMES, SKILLS_DIR, load_module

MAX_BODY_LINES = 500


def _split(text: str):
    """Return (frontmatter, body) for a SKILL.md."""
    match = re.match(r"^---[ \t]*\r?\n", text)
    if match is None:
        return "", text
    rest = text[match.end():]
    second = re.search(r"(?m)^---[ \t]*\r?$", rest)
    if second is None:
        return rest, ""
    return rest[: second.start()], rest[second.end():]


def frontmatter_of(text: str) -> str:
    return _split(text)[0]


def body_of(text: str) -> str:
    return _split(text)[1]


class SkillPresenceTest(unittest.TestCase):
    def test_the_three_skills_exist_with_the_expected_names(self):
        for name in SKILL_NAMES:
            skill = SKILLS_DIR / name / "SKILL.md"
            self.assertTrue(skill.is_file(), "%s is missing" % name)
            self.assertIn("name: %s" % name, frontmatter_of(skill.read_text(encoding="utf-8")))

    def test_no_extra_skill_ships(self):
        found = sorted(p.name for p in SKILLS_DIR.iterdir() if (p / "SKILL.md").is_file())
        self.assertEqual(sorted(SKILL_NAMES), found)


class DescriptionTest(unittest.TestCase):
    def test_each_description_names_its_triggers(self):
        triggers = {
            "cli-rust-best-practices": ("rust", "cargo", "clap", "exit code"),
            "cli-rust-port": ("port", "migrate", "convert", "rewrite"),
            "cli-rust-review": ("review", "audit", "code review"),
        }
        for name, words in triggers.items():
            text = (SKILLS_DIR / name / "SKILL.md").read_text(encoding="utf-8")
            description = " ".join(frontmatter_of(text).split()).lower()
            for word in words:
                self.assertIn(word.lower(), description, "%s: %r missing" % (name, word))

    def test_each_description_is_within_the_limit(self):
        for name in SKILL_NAMES:
            text = (SKILLS_DIR / name / "SKILL.md").read_text(encoding="utf-8")
            description = frontmatter_of(text)
            self.assertLessEqual(len(description), 1400, name)


class PlaybookCitationTest(unittest.TestCase):
    def test_each_skill_cites_the_rust_playbook(self):
        for name in SKILL_NAMES:
            text = (SKILLS_DIR / name / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("PLAYBOOK_CLI_RUST.md", text, name)

    def test_each_skill_names_a_playbook_section(self):
        for name in SKILL_NAMES:
            text = (SKILLS_DIR / name / "SKILL.md").read_text(encoding="utf-8")
            self.assertRegex(text, r"§\d", "%s cites no section" % name)


class ReferenceDigestTest(unittest.TestCase):
    def test_the_best_practices_skill_ships_the_five_digests(self):
        digests = sorted(
            p.name for p in (SKILLS_DIR / "cli-rust-best-practices" / "references").glob("*.md")
        )
        self.assertEqual(
            [
                "cli-contract.md",
                "platform-and-security.md",
                "rust-cli-architecture.md",
                "testing-and-release.md",
                "tui-and-terminal.md",
            ],
            digests,
        )

    def test_no_digest_is_an_orphan(self):
        skill = SKILLS_DIR / "cli-rust-best-practices"
        text = (skill / "SKILL.md").read_text(encoding="utf-8")
        for digest in (skill / "references").glob("*.md"):
            self.assertIn(digest.name, text, "%s is not linked" % digest.name)

    def test_the_other_two_skills_ship_no_digest(self):
        for name in ("cli-rust-port", "cli-rust-review"):
            self.assertFalse((SKILLS_DIR / name / "references").exists(), name)


class LineBudgetTest(unittest.TestCase):
    def test_no_skill_body_exceeds_the_budget(self):
        for name in SKILL_NAMES:
            text = (SKILLS_DIR / name / "SKILL.md").read_text(encoding="utf-8")
            body = body_of(text)
            self.assertLessEqual(
                len(body.splitlines()), MAX_BODY_LINES, "%s is too long" % name
            )


class CrossSkillContractTest(unittest.TestCase):
    def test_each_skill_names_the_other_two(self):
        for name in SKILL_NAMES:
            text = (SKILLS_DIR / name / "SKILL.md").read_text(encoding="utf-8")
            for other in SKILL_NAMES:
                if other != name:
                    self.assertIn(other, text, "%s does not mention %s" % (name, other))


class LintRuleCitationTest(unittest.TestCase):
    def test_each_skill_cites_the_lint_pack(self):
        for name in SKILL_NAMES:
            text = (SKILLS_DIR / name / "SKILL.md").read_text(encoding="utf-8")
            self.assertIn("lints/", text, name)

    def test_a_skill_that_names_a_rule_cites_its_section(self):
        """A rule named in a skill must be pinned to the playbook section
        it restates, so a finding cites a section and not just a rule id."""
        engine = load_module("cli_rust_engine", ENGINE)
        by_id = {rule.id: rule for rule in engine.RULES}
        for name in SKILL_NAMES:
            skill = SKILLS_DIR / name
            body = (skill / "SKILL.md").read_text(encoding="utf-8")
            for digest in (skill / "references").glob("*.md"):
                body += digest.read_text(encoding="utf-8")
            for rule_id, rule in by_id.items():
                if "`%s`" % rule_id not in body:
                    continue
                for reference in re.findall(r"§\s*(\d+(?:\.\d+)?)", rule.section):
                    self.assertIn(
                        "§%s" % reference,
                        body,
                        "%s names %s but never cites §%s" % (name, rule_id, reference),
                    )
                for letter in re.findall(r"Appendix\s+([A-J])", rule.section):
                    self.assertIn(
                        "Appendix %s" % letter,
                        body,
                        "%s names %s but never cites Appendix %s"
                        % (name, rule_id, letter),
                    )


if __name__ == "__main__":
    unittest.main()
