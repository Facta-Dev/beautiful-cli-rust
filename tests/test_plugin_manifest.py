#!/usr/bin/env python3
"""Contract tests: the plugin manifests must agree with each other and with
the folders on disk.

The checker (scripts/check-skill.py) gates name/version/marketplace naming
but does NOT cross-check .claude-plugin/plugin.json's skills[] list against
the skills/ tree; these tests pin that pairing in both directions.
Read-only on the real repo.
"""

from __future__ import annotations

import json
import unittest
from pathlib import Path

from tests._support import (
    AGENTS_MARKETPLACE_JSON,
    CLAUDE_PLUGIN_JSON,
    MARKETPLACE_JSON,
    PLUGIN_JSON,
    REPO_ROOT,
    SKILLS_DIR,
)


def load(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def skill_dirs() -> list:
    return sorted(p.name for p in SKILLS_DIR.iterdir() if (p / "SKILL.md").is_file())


class ManifestPairing(unittest.TestCase):
    def test_the_skills_list_matches_the_folders_both_directions(self):
        declared = [Path(s).name for s in load(CLAUDE_PLUGIN_JSON)["skills"]]
        self.assertEqual(skill_dirs(), sorted(declared))

    def test_the_root_and_claude_manifests_agree_on_name_and_version(self):
        portable = load(PLUGIN_JSON)
        claude = load(CLAUDE_PLUGIN_JSON)
        self.assertEqual(claude["name"], portable["name"])
        self.assertEqual(claude["version"], portable["version"])

    def test_the_marketplace_name_matches_the_plugin(self):
        self.assertEqual(
            load(CLAUDE_PLUGIN_JSON)["name"], load(MARKETPLACE_JSON)["name"]
        )

    def test_every_marketplace_entry_matches_the_plugin_name(self):
        name = load(CLAUDE_PLUGIN_JSON)["name"]
        for entry in load(MARKETPLACE_JSON)["plugins"]:
            self.assertEqual(name, entry["name"])

    def test_the_agents_marketplace_matches_the_plugin(self):
        name = load(CLAUDE_PLUGIN_JSON)["name"]
        agents = load(AGENTS_MARKETPLACE_JSON)
        self.assertEqual(name, agents["name"])
        self.assertEqual(name, agents["plugins"][0]["name"])


class PortableManifestTest(unittest.TestCase):
    def test_only_the_schema_keys_are_present(self):
        allowed = {
            "$schema",
            "name",
            "version",
            "description",
            "author",
            "homepage",
            "repository",
            "license",
            "keywords",
            "extensions",
        }
        self.assertEqual(set(), set(load(PLUGIN_JSON)) - allowed)

    def test_the_schema_is_the_portable_one(self):
        self.assertEqual(
            "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
            load(PLUGIN_JSON)["$schema"],
        )

    def test_the_name_is_a_valid_portable_name(self):
        self.assertEqual("beautiful-cli-rust", load(PLUGIN_JSON)["name"])

    def test_the_keywords_cover_the_stack(self):
        keywords = load(PLUGIN_JSON)["keywords"]
        for expected in ("cli", "rust", "ratatui", "crossterm", "exit-codes", "tui"):
            self.assertIn(expected, keywords)


class InterfaceTest(unittest.TestCase):
    def setUp(self):
        self.interface = load(PLUGIN_JSON)["extensions"]["com.openai"]["interface"]

    def test_the_text_fields_are_within_their_limits(self):
        limits = {
            "displayName": 30,
            "shortDescription": 30,
            "longDescription": 4000,
            "developerName": 80,
            "category": 80,
        }
        for key, limit in limits.items():
            self.assertIn(key, self.interface)
            self.assertLessEqual(len(self.interface[key]), limit, key)

    def test_the_capabilities_are_within_their_limits(self):
        capabilities = self.interface["capabilities"]
        self.assertLessEqual(len(capabilities), 20)
        for item in capabilities:
            self.assertLessEqual(len(item), 120)

    def test_the_default_prompts_are_unique_and_within_their_limits(self):
        prompts = self.interface["defaultPrompt"]
        self.assertLessEqual(len(prompts), 3)
        self.assertEqual(len(prompts), len(set(prompts)))
        for prompt in prompts:
            self.assertLessEqual(len(prompt), 128)

    def test_the_four_urls_are_https(self):
        for key in ("websiteURL", "supportURL", "privacyPolicyURL"):
            self.assertTrue(self.interface[key].startswith("https://"), key)

    def test_the_brand_color_is_a_hex_triplet(self):
        color = self.interface["brandColor"]
        self.assertRegex(color, r"^#[0-9a-fA-F]{6}$")

    def test_the_icons_exist_and_are_square(self):
        for key in ("composerIcon", "logo"):
            path = self.interface[key]
            self.assertTrue(path.startswith("./"))
            image = REPO_ROOT / path[2:]
            self.assertTrue(image.is_file())
            header = image.read_bytes()[:24]
            self.assertEqual(b"\x89PNG\r\n\x1a\n", header[:8])
            width = int.from_bytes(header[16:20], "big")
            height = int.from_bytes(header[20:24], "big")
            self.assertEqual(width, height)
            self.assertGreaterEqual(width, 48)


if __name__ == "__main__":
    unittest.main()
