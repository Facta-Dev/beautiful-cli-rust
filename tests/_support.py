"""Shared test helpers: the repository root and the paths the tests touch."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]

PLUGIN_JSON = REPO_ROOT / "plugin.json"
CLAUDE_PLUGIN_JSON = REPO_ROOT / ".claude-plugin" / "plugin.json"
MARKETPLACE_JSON = REPO_ROOT / ".claude-plugin" / "marketplace.json"
AGENTS_MARKETPLACE_JSON = REPO_ROOT / ".agents" / "plugins" / "marketplace.json"
SKILLS_DIR = REPO_ROOT / "skills"
ENGINE = REPO_ROOT / "lints" / "engine.py"
FIXTURES = REPO_ROOT / "lints" / "fixtures"
CHECK_SKILL = REPO_ROOT / "scripts" / "check-skill.py"
CHECK_EXAMPLES = REPO_ROOT / "scripts" / "check-examples.py"
CHECK_LINTS = REPO_ROOT / "scripts" / "check-lints.sh"
PACKAGE_SCRIPT = REPO_ROOT / "scripts" / "package-openai-plugin.py"
LEDGER = REPO_ROOT / "scripts" / "examples.json"

SKILL_NAMES = ("cli-rust-best-practices", "cli-rust-port", "cli-rust-review")


def load_module(name: str, path: Path) -> Any:
    """Import a script by path so the tests exercise the shipped file."""
    spec = importlib.util.spec_from_file_location(name, path)
    if spec is None or spec.loader is None:
        raise RuntimeError("cannot load %s" % path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module
