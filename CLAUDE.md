# beautiful-cli-rust — agent instructions

<!-- model-routing:ollama -->
## Model routing (Claude Code + Ollama)

Runbook: `ai-coding-playbook/CLAUDE_CODE_ROUTING_MODELS_OLLAMA.md`.

- Tier aliases resolve through `~/.claude/settings.json`: `opus` = escalation
  (`deepseek-v4-pro:cloud`), `sonnet` = workhorse (`glm-5.3-flash:cloud`),
  `haiku` = cheap digging (`minimax-m3.1-flash:cloud`).
- Consult the `advisor` subagent before locking a plan, when the same error
  reappears twice, and before declaring a task done. Pass concrete context
  (plan, diff, test output) — not the whole repo.
- Escalate with `/model opus` for design decisions or after two failed
  attempts; return to `sonnet` when the task is done.
- All code, comments, tests, specs, and documentation are generated in English.

## The playbook contract

This repository implements
[`PLAYBOOK_CLI_RUST.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_CLI_RUST.md).
It never redefines it: the playbook is the source of truth, and a divergence
here is a bug in this repository, not a new rule. Read the master playbook
first, then the stack playbook, then the shared contracts
(`PLAYBOOK_SECURITY.md`, `PLAYBOOK_TESTS.md`, `PLAYBOOK_URLS.md`,
`PLAYBOOK_AUDIT.md`, `PLAYBOOK_CLAUDE_CODE.md`).

The `lints/` pack is the machine-checkable half of that contract. When a
skill and the lints disagree, the lints win and the skill is the bug.

## Rust toolchain

```bash
cargo fmt --all -- --check
cargo clippy --workspace --all-targets --all-features -- -D warnings
cargo test --workspace
```

Idiomatic Rust (naming, `Result` ergonomics, iterator choices, lifetimes) is
`beautiful-rust`'s job; that pack owns `clippy.toml`. This repository's lint
pack covers only the CLI contracts clippy cannot see: the exit-code table,
the stdout/stderr split, TTY gating, terminal sanitizing, the `platform/`
boundary, secrets, shell invocation and path containment.

## graphify

This project has a knowledge graph at graphify-out/ with god nodes, community structure, and cross-file relationships.

Rules:
- For codebase questions, first run `graphify query "<question>"` when graphify-out/graph.json exists. Use `graphify path "<A>" "<B>"` for relationships and `graphify explain "<concept>"` for focused concepts. These return a scoped subgraph, usually much smaller than GRAPH_REPORT.md or raw grep output.
- If graphify-out/wiki/index.md exists, use it for broad navigation instead of raw source browsing.
- Read graphify-out/GRAPH_REPORT.md only for broad architecture review or when query/path/explain do not surface enough context.
- After modifying code, run `graphify update .` to keep the graph current (AST-only, no API cost).
