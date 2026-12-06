#!/usr/bin/env python3
"""Tests for scripts/check-examples.py: Rust blocks, the ledger, the engine.

Read-only on the real repo, plus a temporary repository that carries a
deliberate violation so the error path is proven to fire.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from tests._support import CHECK_EXAMPLES, LEDGER, REPO_ROOT, load_module

examples = load_module("check_examples", CHECK_EXAMPLES)


class RealRepositoryTest(unittest.TestCase):
    def test_the_shipped_repository_passes(self):
        problems, checked, skipped = examples.check_repo(REPO_ROOT)
        errors = [p for p in problems if p.level == "error"]
        self.assertEqual([], errors, "\n".join(str(p) for p in errors))
        self.assertGreater(checked, 0, "no Rust block was validated")

    def test_the_ledger_is_valid_json_with_a_files_map(self):
        data = json.loads(LEDGER.read_text(encoding="utf-8"))
        self.assertIsInstance(data, dict)
        self.assertIn("files", data)
        self.assertIsInstance(data["files"], dict)


class BlockExtractionTest(unittest.TestCase):
    def test_fenced_blocks_are_found_with_their_language(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            doc = root / "README.md"
            doc.write_text(
                "# Doc\n\n```rust\nfn main() {}\n```\n\n"
                "```bash\necho hi\n```\n",
                encoding="utf-8",
            )
            blocks = examples.find_blocks(root, doc)
            self.assertEqual(2, len(blocks))
            self.assertEqual("rust", blocks[0].lang)
            self.assertEqual("bash", blocks[1].lang)

    def test_the_first_code_line_is_the_first_non_blank_line(self):
        self.assertEqual("fn main() {}", examples.first_code_line("\n\nfn main() {}\n"))


class LedgerTest(unittest.TestCase):
    def test_a_skip_needs_a_reason(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            doc = root / "README.md"
            doc.write_text("# Doc\n\n```rust\nfn main() {}\n```\n", encoding="utf-8")
            (root / "scripts").mkdir(parents=True, exist_ok=True)
            (root / "scripts" / "examples.json").write_text(
                json.dumps(
                    {
                        "files": {
                            "README.md": {
                                "blocks": {"1": {"first_line": "fn main() {}", "skip": ""}}
                            }
                        }
                    }
                ),
                encoding="utf-8",
            )
            harness, problems = examples.load_harness(root)
            blocks = examples.find_blocks(root, doc)
            problems.extend(examples.apply_harness(root, blocks, harness))
            self.assertTrue(
                any("skip needs a reason" in p.message for p in problems), problems
            )

    def test_a_first_line_pin_must_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            doc = root / "README.md"
            doc.write_text("# Doc\n\n```rust\nfn main() {}\n```\n", encoding="utf-8")
            (root / "scripts").mkdir(parents=True, exist_ok=True)
            (root / "scripts" / "examples.json").write_text(
                json.dumps(
                    {
                        "files": {
                            "README.md": {
                                "blocks": {"1": {"first_line": "fn other() {}"}}
                            }
                        }
                    }
                ),
                encoding="utf-8",
            )
            harness, problems = examples.load_harness(root)
            blocks = examples.find_blocks(root, doc)
            problems.extend(examples.apply_harness(root, blocks, harness))
            self.assertTrue(
                any("does not match" in p.message for p in problems), problems
            )


class EngineValidationTest(unittest.TestCase):
    def test_a_block_that_violates_a_rule_is_an_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            doc = root / "README.md"
            doc.write_text(
                "# Doc\n\n```rust\nfn main() { std::process::exit(42); }\n```\n",
                encoding="utf-8",
            )
            blocks = examples.find_blocks(root, doc)
            problems = examples.validate_blocks(root, blocks)
            self.assertTrue(problems)
            self.assertIn("exit-code-contract", problems[0].message)

    def test_a_clean_block_is_accepted(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            doc = root / "README.md"
            doc.write_text(
                "# Doc\n\n```rust\nfn main() { let _ = 1; }\n```\n",
                encoding="utf-8",
            )
            blocks = examples.find_blocks(root, doc)
            self.assertEqual([], examples.validate_blocks(root, blocks))


class CommandLineTest(unittest.TestCase):
    def test_the_shipped_repository_exits_zero(self):
        result = subprocess.run(
            [sys.executable, str(CHECK_EXAMPLES), str(REPO_ROOT)],
            capture_output=True,
            text=True,
        )
        self.assertEqual(0, result.returncode, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
