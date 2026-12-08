<p align="center">
  <img src="assets/icon.png" alt="Beautiful CLI Rust: a terminal prompt on a dark field" width="160">
</p>

# Beautiful CLI Rust

Three standard [Agent Skills](https://agentskills.io) and a lint pack that
teach coding agents to write, review, port, and enforce idiomatic
**cross-platform command-line tools and terminal UIs** on Rust:

- **`cli-rust-best-practices`** loads whenever an agent writes or changes a
  Rust CLI, and steers it toward a headless core, a versioned exit-code
  contract, a safe terminal and a `platform/` boundary.
- **`cli-rust-review`** reviews existing code — a command, a clap parser, an
  output path, a TUI, or a diff — and writes a prioritized report where every
  finding cites the rule it breaks and shows the fix.
- **`cli-rust-port`** ports shell scripts, Click/Typer/cobra/commander CLIs,
  or a web flow to a structured Rust CLI with the same behavior, porting the
  original tests first.
- **`lints/`** is a stdlib-Python lint pack whose 11 rules enforce the CLI
  contracts clippy cannot see: the exit-code table, the stdout/stderr split,
  TTY gating, terminal sanitizing, the OS boundary and path containment.

They work with Claude Code, OpenAI Codex, GitHub Copilot, Cursor, Gemini CLI,
and any other agent that reads the Agent Skills format.

## The playbooks

These skills are the runnable, machine-checked enforcement of the
[facta playbooks](https://github.com/Facta-Dev/ai-coding-playbook). Start with
[`PLAYBOOK_MASTER.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_MASTER.md) — the catalog, precedence and
cross-playbook invariants — then read
[`PLAYBOOK_CLI_RUST.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_CLI_RUST.md) for this stack, and use this repository as
the worked example. The set is the master plus the platform playbooks indexed
in the playbook set's README §3, split into `_PART<n>` files where needed.
The shared contracts (`PLAYBOOK_URLS.md`, `PLAYBOOK_TESTS.md`,
`PLAYBOOK_SECURITY.md`, `PLAYBOOK_AUDIT.md`, `PLAYBOOK_CLAUDE_CODE.md`) apply
across the series.

This repository is one of the sixteen implementations of the single playbook
set (the **1:n** series: `ai-coding-playbook` is the 1, the Beautiful
repositories are the n). It implements `PLAYBOOK_CLI_RUST.md`; the playbook
governs this repository, and implementation gaps are reported upstream. The
rule is in
[`PLAYBOOK_MASTER_PART3.md` §12](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_MASTER_PART3.md).

## Why

A CLI is a public API that happens to have a terminal attached. The failures
are contracts, not syntax:

- A progress bar on stdout corrupts every pipe that consumes the command.
- An exit code changes from 1 to 2, and a CI script silently stops failing.
- A prompt in a non-TTY hangs a pipeline.
- A crashed TUI leaves the terminal in raw mode.
- A token is passed as `--token` and lands in the shell history.
- A `cfg(target_os = "windows")` in the core module breaks the Linux build.
- An `unwrap()` in a production path takes the whole process down on a
  malformed input.

Beautiful CLI Rust is the contract that catches those before review.

## Agent kit (Claude Code)

This repo carries the `cli-rust` kit plane from
[`ai-coding-playbook`](https://github.com/Facta-Dev/ai-coding-playbook):
`.claude/agents`, `.claude/skills`, `.claude/commands`, and the
`model-routing:ollama` block in `CLAUDE.md`.

## Toolchain

The repository is built and maintained with the same code-intelligence and
token stack as the Beautiful series, installed and wired by
[`ai-coding-playbook`](https://github.com/Facta-Dev/ai-coding-playbook):

| Tool | Role in this repository |
| --- | --- |
| [Archify](https://github.com/tt-a1i/archify) | Generates the repository diagrams in `docs/architecture/` as explorable HTML, typed JSON and SVG exports. |
| [Graphify](https://github.com/Graphify-Labs/graphify) | Builds the queryable knowledge graph at `graphify-out/graph.json`; `/graphify` and `graphify query` answer cross-file questions. |
| [CodeGraph](https://github.com/colbymchenry/codegraph) | Indexes symbols into `.codegraph/`; `codegraph explore`, `impact` and `affected` answer structural questions before grep. |
| [RTK](https://github.com/rtk-ai/rtk) | Token-optimized shell proxy: a `PreToolUse` hook rewrites commands and `rtk gain` reports the savings. |
| [Open Code Review](https://github.com/Facta-Dev/open-code-review) | Runs the deterministic review pre-pass: `ocr delegate` selects the reviewable files and rules, and `ocr review` adds line-level findings with a per-run model tier. |
| [claudectx](https://github.com/Horilla/claudectx) | Audits what the context loads and what it costs; `npx claudectx analyze` is read-only. |
| [Codebase Memory MCP](https://github.com/DeusData/codebase-memory-mcp) | Optional second code graph over MCP, with the startup timeouts its large binary needs. |
| [Understand Anything](https://github.com/Egonex-AI/Understand-Anything) | Codebase-comprehension plugin: layers, guided tours and the knowledge-graph dashboard. |
| [claude-code-cli-cost-tracker](https://github.com/Facta-Dev/claude-code-cli-cost-tracker) | Stop-hook accounting: per-model token totals, with USD, land in `.claude/costs.json`. |

`scripts/hooks/knowledge-sync.sh` runs `codegraph sync` and `graphify update`
after an edit and when a response ends; `scripts/hooks/cost-sync.sh` bills the
session. The `memory-ops` rule in `.claude/rules/memory-ops.md` makes the order
explicit: CodeGraph and Graphify before grep, the repository `MEMORY.md` before
re-deriving history. The indexes and the cost file are local to the checkout and
gitignored; nothing here is imported by the product build.

Install reference and the verified versions: [`PLAYBOOK_INSTALL.md` §4.2](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_INSTALL.md#42-code-intelligence-and-token-tools) and the [playbook README §4.4](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/README.md#44-the-ai-toolchain).

## Install

### Claude Code

```bash
/plugin marketplace add Facta-Dev/beautiful-cli-rust
/plugin install beautiful-cli-rust@beautiful-cli-rust
```

### OpenAI Codex and ChatGPT

The repository ships a portable `plugin.json` with the `com.openai` interface
block. Point Codex at the repository, or package it with:

```bash
python3 scripts/package-openai-plugin.py --out beautiful-cli-rust.zip
```

### Any agent

Copy `skills/cli-rust-best-practices`, `skills/cli-rust-review`, and
`skills/cli-rust-port` into your agent's skills directory. Each skill is a
`SKILL.md` plus a `references/` digest; no runtime, no network.

## A worked example

Without the skill, an agent writes a command that works in a terminal and
fails everywhere else:

```rust
// Without the skill: progress on stdout, a prompt in a pipe, exit 1 for usage.
fn main() {
    println!("Deploying...");
    let name = ask("Project name? ");
    let result = deploy(&name);
    println!("Deployed {}", result.id);
    if result.failed {
        eprintln!("error: {}", result.message);
        std::process::exit(1);
    }
}
```

Problems: the progress and the result share stdout; `ask` prompts even when
stdin is a pipe; a usage error and a server error both exit 1; the result is
printed before the failure is checked.

With the skill, the command is headless, the output goes through one port,
and the exit code is a contract:

```rust
// With the skill: parse -> use case -> output + exit code.
fn run_deploy(args: DeployArgs, io: &Container) -> ExitCode {
    let name = match args.name {
        Some(name) => name,
        None => {
            io.output.diagnostic("error: a project name is required\n");
            return ExitCode::from(2);
        }
    };
    match io.core.deploy(&name) {
        Ok(result) => {
            io.output.data(format!("{}\n", result.id));
            ExitCode::SUCCESS
        }
        Err(error) => {
            io.output.diagnostic(format!("error: {}\n", error.message));
            ExitCode::from(error.exit_code())
        }
    }
}
```

The stream, exit-code and mode contracts are in
[`skills/cli-rust-best-practices/references/cli-contract.md`](skills/cli-rust-best-practices/references/cli-contract.md).

## The architecture contract

```text
main (fast path, mode router)
  +-- cli (clap handlers)   -->  application (use cases, ports)
  +-- tui (ratatui)         -->  application public API
  +-- adapters (terminal, shell, fs, keystore, config, updater)  -->  platform
application (use cases, ports, policy, event bus)  -->  domain
```

| Layer | Owns | Must not import |
|---|---|---|
| **domain** | Entities, rules, pure types | `ratatui`, `crossterm`, `tokio`, `reqwest`, `std::fs`, `std::process` |
| **application** | Use cases, port traits, config resolver, event bus | concrete adapters, rendering, raw OS/HTTP clients |
| **cli / adapters in** | Parse, call the core, map output and exit code | the TUI module |
| **tui** | ratatui rendering, keybindings, terminal lifecycle | core internals, `std::process::exit` |
| **adapters out** | SDK, storage, keystore, shell, updater | UI widgets |
| **platform** | The only OS branch | business rules |

The unbreakable rules:

1. stdout is data; stderr is diagnostics.
2. The core never touches a terminal or `std::process`.
3. Commands never import the TUI.
4. Exit codes and output schemas are contracts.
5. Terminal state is restored on every exit path, including a panic.

## The lint pack

[`lints/engine.py`](lints/engine.py) is a stdlib-only scanner over Rust
sources. It pins:

- **The exit-code contract:** only the documented codes (`0`–`11`, `130`,
  `143`); errors travel as typed values.
- **The stream split:** stdout carries data, diagnostics go to stderr.
- **TTY gating:** stdin is read only behind `is_terminal()`; the TUI starts
  only on a terminal.
- **Sanitize-then-render:** untrusted text passes through
  `sanitize_terminal_text` before it is rendered.
- **No panicking production paths:** no `unwrap()`, `expect()`, `panic!` or
  `unreachable!` outside test code.
- **The platform boundary:** `cfg(target_os)` and `std::os::*` stay in
  `platform/`; `unsafe` stays in `platform/` with a `// SAFETY:` invariant.
- **Secrets:** no secret on argv, in a stream or in a log.
- **Command injection:** argument arrays, never a shell string.
- **Path containment:** `canonicalize()` plus a `starts_with()` check.

[`lints/fixtures/`](lints/README.md) is the violation harness: one deliberate
violation per rule and one clean control per rule.
[`scripts/check-lints.sh`](scripts/check-lints.sh) fails if a rule stays
quiet on its failing fixture or fires on its passing one.

## What it does not do

- The skills contain instructions and reference text only. They make no
  network calls and collect no data ([PRIVACY.md](PRIVACY.md)).
- When a Rust toolchain is available, the skills run `cargo`, `clippy` and
  `rustfmt` on your project; without one, they work from the code alone.
- The lint pack is a copy-in unit, not a dependency. Idiomatic Rust is
  `beautiful-rust`'s job: that pack owns `clippy.toml`.
- The skills do not replace a PTY test suite or a cross-platform CI matrix;
  they tell the agent what those must prove.

## Repository layout

```text
skills/
  cli-rust-best-practices/   SKILL.md + references/ (contract, TUI,
                             architecture, platform/security, testing)
  cli-rust-review/           SKILL.md (report format, ranking, waived gates)
  cli-rust-port/             SKILL.md (shell/legacy CLI -> Rust)
lints/
  engine.py                  the stdlib-only scanner, 11 rules
  fixtures/<rule>/{failing,passing}   one deliberate violation per rule
  README.md                  the rule table and the heuristic limits
scripts/
  check-skill.py             frontmatter, links, manifests
  check-lints.sh             every rule fires
  check-examples.py          Rust blocks validated against the engine
  examples.json              the ledger of deliberately skipped blocks
  package-openai-plugin.py
tests/                       engine, checker, manifest and packaging tests
examples/
  review-cli-rust.md         a full worked review
```

## The gates

```bash
python3 scripts/check-skill.py      # frontmatter, links, plugin manifests
bash scripts/check-lints.sh          # every rule fires on its failing fixture
python3 scripts/check-examples.py   # every rust block passes the engine
python3 -I -m unittest discover -s tests -t .
```

## Sources

- The facta Rust CLI handbook (`PLAYBOOK_CLI_RUST.md`): headless core,
  streams, exit codes, the terminal guard, the `platform/` boundary, config,
  updates.
- The POSIX/Unix CLI conventions: stdout/stderr, exit status, `--help`,
  `--version`, composability.
- The Rust ecosystem: `clap`, `ratatui`/`crossterm`, `serde`/`schemars`,
  `keyring`, `directories`, `portable-pty`.

## Contributing

Rule proposals are welcome; open an issue with the
[rule template](.github/ISSUE_TEMPLATE/propose-a-rule.yml) and a source. A
rule without a source and a failing example is a preference, not a rule. See
[CONTRIBUTING.md](CONTRIBUTING.md).

## Siblings

Beautiful CLI Rust is part of the Beautiful series for the facta playbooks, the
18 implementations of [ai-coding-playbook](https://github.com/Facta-Dev/ai-coding-playbook):
[beautiful-android](https://github.com/Facta-Dev/beautiful-android),
[beautiful-cli](https://github.com/Facta-Dev/beautiful-cli),
[beautiful-desktop-gpui](https://github.com/Facta-Dev/beautiful-desktop-gpui),
[beautiful-devops](https://github.com/Facta-Dev/beautiful-devops),
[beautiful-devops-frontend](https://github.com/Facta-Dev/beautiful-devops-frontend),
[beautiful-electron](https://github.com/Facta-Dev/beautiful-electron),
[beautiful-extension](https://github.com/Facta-Dev/beautiful-extension),
[beautiful-go](https://github.com/Facta-Dev/beautiful-go),
[beautiful-ios](https://github.com/Facta-Dev/beautiful-ios),
[beautiful-j2ee](https://github.com/Facta-Dev/beautiful-j2ee),
[beautiful-mcp](https://github.com/Facta-Dev/beautiful-mcp),
[beautiful-nodejs](https://github.com/Facta-Dev/beautiful-nodejs),
[beautiful-python](https://github.com/Facta-Dev/beautiful-python),
[beautiful-qt](https://github.com/Facta-Dev/beautiful-qt),
[beautiful-react](https://github.com/Facta-Dev/beautiful-react),
[beautiful-react-native](https://github.com/Facta-Dev/beautiful-react-native),
[beautiful-rust](https://github.com/Facta-Dev/beautiful-rust).

The playbook is the normative 1 in the 1:n series; this repository is one of the
18 implementations, and every sibling ships the same three-skill shape.

## Architecture diagrams

The repository ships eight Archify diagrams under `docs/architecture/`, generated with
[Archify](https://github.com/tt-a1i/archify) from the typed JSON source - never hand-drawn.
Regenerate the set after a structural change; cite file:line evidence; nothing under
`docs/` is imported by the build.

<p align="center"><img src="docs/architecture/c4-containers.svg" alt="C4 container diagram of beautiful-cli-rust: the agent runtime loads three agent skills over the facta playbook contract, enforced by a stdlib Python lint pack and CI gates, which shape the Rust CLI they teach - a clap command frontend and a ratatui TUI over one headless core, with adapters and the platform/ boundary as the only OS branch." width="92%"></p>

| Diagram | What it shows | SVG |
|---|---|---|
| [c4-containers](docs/architecture/c4-containers.html) | The delivery mechanism (skills, lint pack, CI gates) and the Rust CLI it teaches: command frontend, TUI, headless core, adapters, `platform/` | [svg](docs/architecture/c4-containers.svg) |
| [services-slices](docs/architecture/services-slices.architecture.html) | The module topology and the walls that keep the terminal out of the core and the OS branch out of business rules | [svg](docs/architecture/services-slices.architecture.svg) |
| [auth-algorithm](docs/architecture/auth-algorithm.workflow.html) | The credential algorithm: establish the credential, attach and call, and let the server decide | [svg](docs/architecture/auth-algorithm.workflow.svg) |
| [outbox-algorithm](docs/architecture/outbox-algorithm.workflow.html) | The synchronization path: produce, stage and commit with an atomic temp file plus rename, then flush or roll back | [svg](docs/architecture/outbox-algorithm.workflow.svg) |
| [auth-sequence](docs/architecture/auth-sequence.sequence.html) | The device-flow request end to end, with the token in the OS keystore and no secret on argv | [svg](docs/architecture/auth-sequence.sequence.svg) |
| [outbox-sequence](docs/architecture/outbox-sequence.sequence.html) | The output path in time: stdout is data, stderr is diagnostics, the exit code closes the delivery | [svg](docs/architecture/outbox-sequence.sequence.svg) |
| [database-dataflow](docs/architecture/database-dataflow.dataflow.html) | Source files through the stdlib policy engine, from the fixture matrix to one formatted finding per hit | [svg](docs/architecture/database-dataflow.dataflow.svg) |
| [runtime-lifecycle](docs/architecture/runtime-lifecycle.lifecycle.html) | The terminal states of the TerminalGuard: TTY detect, setup, the render loop, restore, and exit on panic and signal | [svg](docs/architecture/runtime-lifecycle.lifecycle.svg) |

The diagrams are conceptual and source-backed: every component, boundary and edge traces to
this README, to
[`skills/cli-rust-best-practices/SKILL.md`](skills/cli-rust-best-practices/SKILL.md)
and to [`lints/engine.py`](lints/engine.py), pinned at revision `3f276f5b`. Two roles are
adapted for a skills pack with no runtime: there is no auth server and no transactional
outbox here, so **auth** is the credential and trust boundary the pack teaches and
**outbox** is the atomic temp+rename commit of state files plus the in-process event
stream; both adaptations are stated in each diagram's legend.

## License

MIT — see [LICENSE](LICENSE).
