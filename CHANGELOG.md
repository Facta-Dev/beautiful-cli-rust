# Changelog

All notable changes to this project are listed here. Versions follow
[Semantic Versioning](https://semver.org/), and the version lives in
`.claude-plugin/plugin.json`.

## [Unreleased]

- Added an Open Code Review (`ocr`) pre-pass to the `review` skill: `ocr delegate preview|rule` selects the reviewable files and seeds the rule set, and a native `ocr review --model <tier>` pass can fold its line-level findings into the verdict.
- Nothing yet.

## [0.1.0]

### Added

- **Three skills for cross-platform Rust CLIs and TUIs.**
  `cli-rust-best-practices` steers new code toward a headless core with
  TUI, print, JSON and stream-JSON frontends; stdout as data and stderr as
  diagnostics; a versioned exit-code table; TTY-aware behavior; the
  terminal lifecycle guard; untrusted-text sanitization; the `platform/`
  boundary; and the unbreakable layer contract.
  `cli-rust-review` reviews a command, parser, output path, TUI, or diff and
  ranks architecture and stream/exit contracts first. `cli-rust-port` ports
  shell scripts, legacy CLIs, or a web flow to a structured Rust CLI.
- **A stdlib-Python lint pack.** `lints/engine.py` scans Rust sources with
  11 rules, each carrying its `PLAYBOOK_CLI_RUST.md` section:
  `exit-code-contract`, `stdout-data-only`, `tty-gated-input`,
  `tui-requires-tty`, `escape-sanitizer`, `no-panic-production`,
  `unsafe-isolated`, `os-boundary`, `secrets-redacted`, `command-args-only`
  and `path-containment`. These are the CLI contracts clippy cannot see.
- **Proof that every rule fires.** `lints/fixtures/` holds one deliberate
  violation and one clean control per rule, and `scripts/check-lints.sh`
  runs the matrix.
- **A skill validator, an example checker, and a test suite.**
  `scripts/check-skill.py` checks frontmatter, links and the plugin
  manifests; `scripts/check-examples.py` validates every `rust` block in the
  docs against the engine; `tests/` covers the engine, the checker, the
  plugin metadata, the skill wording and the packaging.
- **A worked review.** `examples/review-cli-rust.md` shows the report shape
  and the architecture-first ranking on a small Rust `deploy` command.

[Unreleased]: https://github.com/Facta-Dev/beautiful-cli-rust/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/Facta-Dev/beautiful-cli-rust/releases/tag/v0.1.0
