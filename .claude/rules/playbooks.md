---
paths:
  - "skills/**"
  - "lints/**"
  - "tests/**"
  - "examples/**"
  - "scripts/**"
---

# Playbooks for `beautiful-cli-rust` — load on demand

Before editing a skill, lint rule, test or doc, read the playbook that
governs it. Do not `@`-import a playbook: this rule is the routing entry and
the always-on instruction set stays inside the harness budget.

- [`PLAYBOOK_MASTER.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_MASTER.md) — the master index, precedence
  and cross-playbook invariants (`§3` is the constitution).
- [`PLAYBOOK_BACKEND.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_BACKEND.md) — the shared backend, SDK and
  data contract.
- [`PLAYBOOK_CLI_RUST.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_CLI_RUST.md) — the Rust CLI/TUI contract this repo implements.
- [`PLAYBOOK_BLUEPRINT.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_BLUEPRINT.md) — the pre-code design contract this repository builds from.
- [`PLAYBOOK_SECURITY.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_SECURITY.md) — shared contract.
- [`PLAYBOOK_TESTS.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_TESTS.md) — shared contract.
- [`PLAYBOOK_URLS.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_URLS.md) — shared contract.
- [`PLAYBOOK_AUDIT.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_AUDIT.md) — shared contract.
- [`PLAYBOOK_CLAUDE_CODE.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_CLAUDE_CODE.md) — the kit contract.

The set is split into `_PART<n>` files where needed; `PLAYBOOK_MASTER.md` and
`manifest.json` in the playbook repo map each part. The copies in
`playbooks/` are byte-identical mirrors of the upstream files and are never
edited here: a change to a playbook happens upstream, and the copy is
replaced, not patched.

## Cross-repo relationship (1:n)

The playbook set is one contract with sixteen implementations. The **1** is
[`ai-coding-playbook`](https://github.com/Facta-Dev/ai-coding-playbook); the
**n** are the sixteen Beautiful repositories. This repository is one of the n
and implements [`PLAYBOOK_CLI_RUST.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_CLI_RUST.md).

- **n → 1**: this repo implements the contract; it never redefines it. The
  master, the stack playbook and the shared contracts are the source of truth.
  A divergence is a bug in this repo, not a new rule.
- **1 → n**: a contract change in the playbook requires an impact check in
  this repo and in the other implementations before release.
- A gap found here is reported upstream as an issue or a patch; it is not
  patched silently in this repo.

The normative rule and the registry are in
[`PLAYBOOK_MASTER_PART3.md` §12](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_MASTER_PART3.md).
