---
name: cli-rust-review
description: >-
  Review a command-line tool or terminal UI written in Rust — a command, a
  clap parser, the print/JSON modes, exit codes, the ratatui TUI, terminal
  handling, config, updates, or a diff — and produce a prioritized report
  where every finding cites the file and line, the rule it breaks, and the
  smallest fix. Use this skill whenever the user asks to review, audit,
  critique, or "find problems in" a Rust CLI, a TUI, a shell script, a
  command parser, or a terminal output path. Trigger on review, audit, code
  review, PR review, "what is wrong with this CLI", "check these exit
  codes", "review this TUI", or a pasted command file. Architecture and
  stream/exit contracts always rank first.
---

# Rust CLI review

> Playbook set: start with [`PLAYBOOK_MASTER.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_MASTER.md) —
> the catalog, precedence and cross-playbook invariants — then
> [`PLAYBOOK_CLI_RUST.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_CLI_RUST.md). This skill is the runnable companion of that
> contract.

A review is a prioritized list of findings, not a rewrite. Read the whole
change first. Every finding has four parts: **location** (file and line),
**severity**, **the rule it breaks** (named or quoted), and **the smallest
fix**. If you cannot cite a rule or a user-visible consequence, it is not a
finding; it is a preference for the Notes section, if anywhere.

## Deterministic pre-pass (Open Code Review)

Before walking the checklist, let `ocr` decide *what* to review and seed the
rule set:

1. `ocr delegate preview --format json` lists the reviewable files, the
   excluded files and the reason; review every reviewable file.
2. `ocr delegate rule --format json <path...>` returns the base rule group per
   language; treat it as the minimum bar under this skill's categories.
3. For a deeper pass, `ocr review --audience agent --format json --model <tier>`
   runs OCR's native pipeline over the same diff; fold its critical/high
   findings into the verdict.

Delegation is LLM-free. Native review reuses the Claude Code endpoint when
`ANTHROPIC_BASE_URL` and `ANTHROPIC_AUTH_TOKEN` are set, and takes the model
from `--model`. If `ocr` is not on `PATH`, note it and continue with the
checklist. A critical/high finding from either mode is a BLOCK.

## 1. Report shape

```text
## Verdict
<one paragraph: what this change does, whether it is safe to ship, and the
single most important thing to fix>

## Must fix
1. <file>:<line> — <finding>. Rule: <rule or contract>. Fix: <smallest fix>.

## Should fix
...

## Notes
...

## Waived gates
...
```

- **Must fix** blocks merge or release: a broken layer, a corrupted pipe, a
  wrong exit code, a terminal left in raw mode, a token in a log, a remote
  code path.
- **Should fix** is worth doing in this change or the next: a slow startup,
  a missing completion, a config precedence bug that is not yet user-visible.
- **Notes** is optional. Do not pad the report to look thorough.

## 2. Categories, in ranking order

### Architecture contracts (always Must fix, ranked first)

A broken architecture contract is a Must fix even when the command works.
Check:

- `domain` or `application` importing `ratatui`, `crossterm`, `tokio`,
  `reqwest`, `std::fs`, `std::env` or `std::process` (CLI_RUST §3.1).
- A `clap` handler importing the TUI, calling the SDK directly, or
  containing business logic instead of delegating to a use case.
- The TUI importing core internals or calling `std::process::exit`.
- `#[cfg(target_os = ...)]` or `std::os::windows` outside `platform/`
  (§6.1, rule `os-boundary`).
- A second command parser, help text or completion table that drifts from
  the route table.
- Authorization decided in the client.

Name the violated rule and quote it; the fix is to move the logic to the
layer that owns it.

### Streams and exit codes

- A progress bar, spinner, color code, prompt or debug line on stdout
  (§4.1, rule `stdout-data-only`).
- A prompt in a non-TTY (`CI`, piped stdout, `--no-input` missing) (§4.1,
  rule `tty-gated-input`).
- The wrong exit code: 0 on failure, 1 for usage, a changed code, a missing
  code path, a `std::process::exit(literal)` in the middle of a function
  (§4.3, rule `exit-code-contract`).
- `--json` not an envelope, a schema drifted without a version bump, or
  non-JSON text mixed into `stream-json`.
- Color and progress not gated by `NO_COLOR`, `CI`, `TERM=dumb` or
  `is_terminal`.
- `EPIPE` not handled when piped into `head`.

### Terminal lifecycle and TUI

- Raw mode, alternate screen, cursor, mouse, bracketed paste or the
  enhanced key flags not restored on exit, `SIGINT`, `SIGTERM` or a panic
  (§5.2).
- `std::process::exit()` inside the renderer; a cleanup path that never runs.
- A TUI session started when stdin or stdout is not a terminal (§2.1, §4.1,
  rule `tui-requires-tty`).
- Escape sequences emitted when stdout is not a TTY.
- Untrusted text rendered raw: CSI/OSC/DCS, CR line overwrite, OSC 52,
  OSC 8 links, control characters (§10.1, Appendix D, rule
  `escape-sanitizer`).
- A capability assumed instead of detected; no fallback for `TERM=dumb`,
  `CI` or a narrow terminal.
- A stray `println!` inside a component; state mutated outside the render
  loop.
- Keybindings hard-coded instead of data; `Ctrl+C` not exiting.

### Security

- A secret in a log, a config file, a crash report, a telemetry event, a URL
  or an argv flag (§10.1, §4.2, rule `secrets-redacted`).
- A repository's hooks, plugins or MCP servers executed before an explicit
  workspace-trust confirmation.
- `unsafe` outside `platform/`, or an `unsafe` block without a `// SAFETY:`
  invariant (§10.2, rule `unsafe-isolated`).
- A `panic!`, `unwrap()` or `expect()` in a production path (§10.2, §14,
  rule `no-panic-production`).
- A user-supplied path used without `canonicalize()` and a `starts_with()`
  containment check (§6.2, rule `path-containment`).
- A subprocess spawned with a shell string instead of an argument array
  (§10.1, rule `command-args-only`).
- A client-side permission check presented as access control.
- An unsigned or downgrade-permitted update; an in-place overwrite of a
  running Windows `.exe`.

### Cross-platform

- A hard-coded `/` path, `~/.config`, a POSIX-only signal, a POSIX shell
  interpolation, or a Windows code-page assumption.
- `Command::new("sh").arg("-c")` instead of an argument array; no
  `.cmd`/`.bat` handling.
- `#[cfg(target_os = ...)]` or an OS API outside `platform/` (§6.1, rule
  `os-boundary`).
- A CI matrix without Windows or arm64; a path/shell/signal adapter untested
  on one OS.
- Git Bash or WSL assumed on native Windows.

### Config and state

- A precedence layer missing or duplicated; managed policy losing to user
  config.
- A non-atomic write, no lock for multiple instances, a state file in the
  project directory that should be in the OS state dir.
- A migration that loses data, or a schema change without one.
- `purge` that leaves secrets or state behind.

### Tests

- No exit-code test; no golden output test; no PTY test for the TUI; a PTY
  test with `sleep` instead of a screen condition.
- No cross-platform test for the path/shell/signal adapters.
- No test that the terminal is restored after `SIGINT` or a crash.
- A test that asserts implementation instead of behavior.

## 3. Waived gates

If the diff deletes or weakens a lint, a test, a type, an exit code or a
terminal-safety check, flag the deletion itself, loudly — even when the new
code looks fine. Look for:

- A removed `#[allow(...)]` **or a new one without a description**; a
  `clippy.toml` entry turned off; a `forbid(unsafe_code)` relaxed.
- A lint rule disabled in the workspace configuration, a layer wall removed,
  or an exception for one crate.
- A skipped PTY test; a golden file regenerated without reading the diff; an
  exit code changed without a version bump.
- A `clippy` strictness flag turned off; a `panic = "abort"` or a feature
  flag introduced to dodge a warning.

State the deletion, the reason it claims, and what it would take to keep the
gate. "Temporarily" is not a reason; an expiring waiver with an owner is.

## 4. How to review

1. **Read the change twice.** First for intent, then for the diff.
2. **Run the gates if you can:** `cargo fmt --all -- --check`,
   `cargo clippy --workspace --all-targets --all-features -- -D warnings`,
   `cargo test --workspace`, the release build, a pipe and a PTY smoke test.
3. **Check the architecture and the stream contract first.** They are the
   expensive findings; style is cheap.
4. **Cite evidence.** File and line for every Must fix; a rule name or a
   quoted contract for every finding.
5. **Propose the smallest fix.** "Rewrite the command" is not a fix; "route
   the output through the output port and map `forbidden` to exit 4" is.
6. **Stop when the change is safe.** An empty Should-fix section is a valid
   review.

## 5. Worked example

`examples/review-cli-rust.md` is a full review of a small Rust `deploy`
command: the buggy command and renderer, the findings in ranking order, and
the fixed headless module. It shows the layer violation first, then the
stdout corruption, then the exit-code bug, then the terminal-restore gap.

## 6. Cross-skill contract

- `cli-rust-best-practices` defines the rules this review cites. When a
  finding and the skill disagree, the skill is the source.
- `cli-rust-port` produces the change; this review checks it before release.
- The `lints/` pack is the machine-checkable subset. A finding the config
  can catch should become a rule, not a repeated comment.
