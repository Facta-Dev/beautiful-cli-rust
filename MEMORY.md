# MEMORY.md — beautiful-cli-rust

Durable operational memory for this repo: decisions, constraints and
pointers. One fact per line under the right heading; no transcripts, no
secrets.

## Protocol

This repo follows the memory-ops rule (`.claude/rules/memory-ops.md`):
for structural questions consult the indexes before grep/read — CodeGraph
(`.codegraph/`, `codegraph explore "<question>"`) and Graphify
(`graphify-out/graph.json`, `graphify query "<question>"`). The
knowledge-sync hook keeps both fresh after edits.

## Decisions

- This repository is a skills pack, not a product: three published skills
  plus a lint pack. It ships no Rust crate of its own.
- `PLAYBOOK_CLI_RUST.md` is the source of truth. This repo implements it and
  never redefines it; a gap found here is reported upstream.
- The lint engine is stdlib-only Python on purpose: it must run in any CI
  runner without a Rust toolchain, so the CLI rules can be checked in a
  repository that has no cargo yet.
- The lint pack covers only what clippy cannot see. Idiomatic Rust is
  `beautiful-rust`'s job (`clippy.toml`); duplicating it here would give
  users two gates for one rule.
- The skill prefix is `cli-rust-`, so the pack coexists with `cli-`
  (`beautiful-cli`) and `rust-` (`beautiful-rust`) in one plugin directory.

## Constraints

- A SKILL.md body stays under 500 lines; the detail lives in `references/`.
- Every lint rule keeps a failing fixture and a passing fixture, and cites
  the playbook section it restates.
- Four gates stay green: `check-skill.py`, `check-lints.sh`,
  `check-examples.py`, and the unittest suite.
- The suite is `unittest.TestCase` based so both `pytest` and
  `python3 -I -m unittest discover -s tests -t .` collect it.

## Pointers

- `skills/cli-rust-best-practices/SKILL.md` — the contract the other two
  skills cite.
- `skills/cli-rust-best-practices/references/` — the five digests.
- `lints/engine.py` — the 11 rules; `lints/README.md` — the rule table and
  the heuristic limits.
- `scripts/examples.json` — the ledger of deliberately skipped doc blocks.
