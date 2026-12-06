---
name: cli-rust-best-practices
description: >-
  Write idiomatic, scriptable, cross-platform command-line tools and terminal
  UIs on Rust. Use this skill whenever you write, review, refactor, debug, or
  explain a Rust CLI: argument parsing with clap, subcommands, print/JSON/
  stream-json modes, exit codes, stdout/stderr, TTY detection with
  IsTerminal, ratatui/crossterm TUI, raw mode, keybindings, shell completions,
  config and managed policy, cargo-dist signing and updates, or
  Linux/macOS/Windows behavior. Trigger on any mention of Rust CLI, cargo,
  clap, ratatui, crossterm, exit code, stdout, stderr, is_terminal, raw mode,
  TUI, or "fix this command" even when the user never says "best practices".
  Synthesized from the facta Rust CLI handbook (PLAYBOOK_CLI_RUST.md) and the
  POSIX/Unix CLI conventions.
---

# Rust CLI best practices

> Playbook set: start with [`PLAYBOOK_MASTER.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_MASTER.md) —
> the catalog, precedence and cross-playbook invariants — then
> [`PLAYBOOK_CLI_RUST.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_CLI_RUST.md). This skill is the runnable companion of that
> contract.

Distilled from the facta Rust CLI handbook (`PLAYBOOK_CLI_RUST.md`) and the
conventions every well-behaved Unix tool follows. The digests live in
`references/`; where they disagree, this file says which to follow and why.

Every machine-checkable claim below names the playbook section it comes from.
The `lints/` pack in this repository is the enforcement half; when this file
and the lints disagree, the lints win and this file is the bug.

## 1. Mindset

- **One headless core, many frontends.** Use cases, port traits and the event
  stream know nothing about terminals. The TUI, print mode, resource
  subcommands and the RPC server are clients of the same core
  (CLI_RUST Invariant 1).
- **Everything is scriptable.** Every operation works without a TTY. `stdout`
  carries data, `stderr` carries diagnostics; exit codes and output schemas
  are versioned contracts (Invariant 2).
- **Be TTY-aware.** Interactive controls only when `stdin` and `stdout` are
  terminals (`IsTerminal`); honor `NO_COLOR`, `FORCE_COLOR`, `CI` and
  `TERM=dumb`; degrade, never panic (Invariant 3).
- **Terminal state is sacred.** Raw mode, alternate screen, cursor, mouse,
  bracketed paste and enhanced key protocols are restored on exit, error,
  panic or signal (Invariant 4).
- **Untrusted text never reaches the terminal raw.** Server payloads, file
  contents, repository names and filenames are sanitized before rendering
  (Invariant 5, §10.1, Appendix D).
- **Safe by default.** Workspace trust, explicit permissions, no secrets in
  logs or argv, signed artifacts, verified updates (Invariant 6).
- **Cross-platform by construction.** OS mechanics live strictly inside
  `platform/` adapters; three-OS CI is mandatory (§6.1, Invariant 7).
- **Startup time is a feature.** A fast path for `--version`/`--help`, lean
  feature selection, a single native binary, budgets in CI (Invariant 8).
- **Authorization is on the server.** The CLI never grants permissions on its
  own (Invariant 9).
- **Admins can govern it.** Managed policies, update channels, pinned
  versions, kill switches and audit trails (Invariant 10).
- **Releases are signed, reproducible and reversible** (Invariant 11).

## 2. Before you hand back code

Run these and fix everything they report:

```bash
cargo fmt --all -- --check
cargo clippy --workspace --all-targets --all-features -- -D warnings
cargo test --workspace
```

- Fix a lint rather than silencing it. `#[allow(...)]` needs a reason on the
  narrowest line; a blanket `#[allow(clippy::all)]` is a finding.
- Idioms are `beautiful-rust`'s job: that pack owns `clippy.toml` and the
  idiomatic-Rust rule set. This skill covers only the CLI rules clippy
  cannot see — streams, TTY, exit codes, terminal state, sanitizing.
- Test the *built* artifact, not only the source: a binary that works under
  `cargo run` can fail as a stripped release binary.

## 3. Streams and exit codes (§4.1, §4.3)

| Situation | stdout | stderr | Interactivity |
|---|---|---|---|
| Resource subcommand, TTY | Result (table/text) | Warnings, progress | Prompts allowed (`--yes` skips) |
| Resource subcommand, piped | Result only (JSON if `--json`) | Warnings/errors | **No prompts** |
| `-p` / `--print` mode | Final text / JSON / NDJSON | Diagnostics | None |
| Interactive TUI | UI (inline or fullscreen) | Debug logs to a log file | Full |
| `CI=true` or `TERM=dumb` | Plain text | Plain text | None; no spinners |

**stdout is data; stderr is diagnostics.** A progress bar, spinner, color code
or prompt on stdout corrupts a pipe. When `!stdout.is_terminal()`, emit the
result only; when `!stderr.is_terminal()`, emit plain periodic lines or
nothing (§4.1, rule `stdout-data-only`). A prompt reads stdin only when
`stdin.is_terminal()`; a piped run never blocks on input (§4.1, rule
`tty-gated-input`).

Exit codes are a stable, versioned contract, documented in `--help`:

| Code | Meaning |
|---|---|
| 0 | Success |
| 1 | General / unexpected error |
| 2 | Invalid CLI usage, arguments or flags |
| 3 | Authentication missing, invalid or expired |
| 4 | Authorization / permission denied |
| 5 | Resource not found |
| 6 | Conflict (version mismatch, duplicate/idempotency conflict) |
| 7 | Input or schema validation error |
| 8 | Rate limited (honor `Retry-After`) |
| 9 | Network failure, DNS/TLS error, timeout, offline |
| 10 | Server error (`5xx`) |
| 11 | Client upgrade required (`minVersion`) |
| 130 | Interrupted by SIGINT / Ctrl+C |
| 143 | Terminated by SIGTERM |

Changing an exit code is a breaking change. Errors travel as typed values
(`thiserror` enums) and are mapped to a code in one place — never as a
`std::process::exit(literal)` in the middle of a function.

## 4. Modes and output contracts (§4.4)

- **Human text** is the default: aligned, width-aware (`unicode-width`),
  clean truncation, never color-only.
- **`--json`** emits one envelope:
  `{ "v": 1, "ok": true, "data": …, "meta": { "correlationId", "requestId", "pagination" } }`
  or `{ "v": 1, "ok": false, "error": { "code", "message", "requiredPermission?", "correlationId" } }`.
- **`stream-json`** is newline-delimited JSON, one versioned event per line,
  flushed per event; no other text on stdout. Unknown event types are ignored
  by consumers; additive changes stay within `v`; a breaking change bumps it
  (Appendix C).
- **Print mode (`-p`)** runs once without a TUI; it is the agent/CI path.
- **The TUI starts only on a terminal.** When stdin or stdout is not a
  terminal, fall back to plain text instead of opening a ratatui session
  (§2.1, §4.1, rule `tui-requires-tty`).
- Every output schema lives in `contracts/` (`serde` + `schemars`), has
  golden tests and follows semver.

## 5. Arguments, help and completions (§4.2, §4.5)

- **`clap` with `derive`** generates `--help`, shell completions
  (`clap_complete`) and man pages (`clap_mangen`) directly from the command
  definitions.
- **Commands are registered from one route table**, the single source of truth
  for the parser, help and completions. No hand-written usage text that
  drifts.
- **Flags are a public API.** Names, defaults and env fallbacks are
  documented; `--dry-run`, `--yes`, `--no-input`, `--json` behave
  consistently across commands.
- **Precedence:** managed policy > CLI flags > environment > project config >
  user config > defaults (§8.1, Appendix F). `config list/get` shows the
  source of each value.
- **Errors are actionable:** what failed, why, the next step, and a docs URL.
- **Accessibility:** `--accessible` / `MYAPP_ACCESSIBLE=1` disables spinners,
  keeps output linear and screen-reader friendly, and falls back to ASCII box
  characters when the locale lacks Unicode width support.

## 6. Architecture: headless core + frontends (§3)

| Layer | Responsibility | May import | Must not import |
|---|---|---|---|
| **domain / core** | Use cases, ports, event stream, domain rules | pure types, ports | `ratatui`, `crossterm`, `std::process`, `std::fs`, `tokio` I/O |
| **contracts** | Exit codes, error taxonomy, output envelopes | `serde`, `schemars` | anything from the core |
| **cli (bin)** | Parse, validate, call the core, map result to output and exit code | core, output port, config port | the TUI module |
| **tui** | ratatui rendering, keybindings, terminal lifecycle | the core's public API, terminal port | core internals, `std::process::exit` |
| **adapters** | Terminal, shell, filesystem, keystore, config, updater | core, platform APIs | UI components |
| **platform** | The only place allowed to branch on the OS | `std::os`, `windows-sys` | business rules |

The contracts below are **unbreakable and non-waivable**: they are the reason
a CLI can be scripted, piped and trusted. Projects can restyle anything;
developers cannot opt out, and neither can you.

1. **stdout is data; stderr is diagnostics.** Nothing else writes to stdout
   except the output port (§4.1, rule `stdout-data-only`).
2. **The core never touches a terminal.** No `ratatui`, no `crossterm`, no
   `std::process`, no `std::fs`: the engine is a library (§3.1).
3. **Commands never import the TUI.** A command runs headless; the TUI is a
   separate frontend (§3.1).
4. **Exit codes and output schemas are contracts.** A change is a version
   bump, not an edit (§4.3, §4.4, rule `exit-code-contract`).
5. **Terminal state is restored on every exit path**, including a panic and a
   signal (§5.2).

When a change would cross a layer, **re-cut the layout**: move the logic to
the layer that owns it. The rule is never to weaken or delete the lints to
make a change pass; a config exception is a contract change. Review treats a
broken contract as an automatic Must fix; `cli-rust-review` ranks it above
every other finding.

## 7. Terminal lifecycle guard (§5.2)

- Enter raw mode or the alternate screen only after you have registered the
  cleanup; restore on `normal`, on `SIGINT`/`SIGTERM`/`SIGHUP`, on a panic
  hook, and on `Drop`.
- Restore cursor, mouse tracking, bracketed paste, the kitty keyboard flags,
  synchronized output and the window title you changed.
- Use a `TerminalGuard` that owns the restore, so an early return cannot
  skip it. Never call `std::process::exit()` from inside the renderer.
- A crash handler prints a one-line error to stderr and restores the
  terminal; a stack trace is opt-in (`--debug`).
- In a non-TTY the guard is a no-op: never emit escape sequences.

## 8. TUI design (§5.1)

- **Capability negotiation, not assumptions.** Detect TTY/size, color depth,
  Unicode width, synchronized output (DEC 2026), kitty keyboard (`CSI ? u`),
  OSC 8/11/52, mouse and multiplexers with **short timeouts (≈ 100–200 ms)**,
  cache the answers, expose them through `doctor`.
- **Progressive enhancement.** Every capability has a fallback; `TERM=dumb` or
  `CI` runs plain text.
- **One render loop.** State down, events up, effects out; no stray `println!`
  in a component.
- **Flicker-free rendering.** ratatui's incremental buffer diffing,
  synchronized output when negotiated, frame throttling (≤ 30–60 fps).
- **Keybindings are data**, documented and remappable; `Ctrl+C` always exits;
  `Esc` cancels the current operation.
- **Accessibility:** a linear, non-animated mode; no color-only meaning.
- **Sanitize before render.** Untrusted text is stripped of CSI/OSC/DCS and
  control characters; only the renderer emits styling (Appendix D).

## 9. Cross-platform (§6.1, §6.2)

- **Paths:** OS-standard config/data/cache/state dirs (`directories`); never
  hard-code `~/.config`; use `Path`/`PathBuf`, not string concatenation.
- **Shells:** argument arrays, no shell interpolation
  (`Command::new(prog).args([...])`); per-shell quoting adapters; PowerShell
  completion; `.cmd`/`.bat` handling on Windows (§10.1, rule
  `command-args-only`).
- **Signals:** SIGINT/SIGTERM on Unix; `Ctrl+C`/`Ctrl+Break` on Windows.
- **Encodings:** UTF-8 in and out; handle the Windows code page for legacy
  consoles; wide-character and emoji width.
- **Containment:** every user-supplied path is `canonicalize()`d and checked
  with `starts_with()` against the permitted root before it is read or
  written; writes are atomic (temp file in the destination directory +
  rename) (§6.2, rule `path-containment`).
- **OS branching:** `#[cfg(target_os = ...)]` and OS APIs live only in
  `platform/**` (§6.1, rule `os-boundary`).
- **CI:** Linux, macOS and Windows, x64 and arm64; a smoke test of the built
  artifact on each (Appendix I).

## 10. Security (§10.1, §10.2)

- **Sanitize all untrusted text** before it reaches the terminal (ANSI/OSC/
  CSI, CR line overwrite, OSC 52 clipboard, OSC 8 links). The sanitizer is a
  reviewed control, not an inline filter (§10.1, Appendix D, rule
  `escape-sanitizer`).
- **No secrets in logs, config, crash reports, telemetry or argv.** Tokens
  live in the OS keystore (`keyring`); an env var is a CI path, not the
  default (§10.1, §4.2, rule `secrets-redacted`).
- **No `unsafe` outside `platform/`.** `unsafe_code = "forbid"` in the
  workspace; `platform/` is the single escape hatch, and every `unsafe` block
  carries a `// SAFETY:` invariant comment (§10.2, rule `unsafe-isolated`).
- **No panicking calls in production paths.** `unwrap()`, `expect()`,
  `panic!` and `unreachable!` are findings outside test code; propagate with
  `?` and map to an exit code (§10.2, §14, rule `no-panic-production`).
- **Workspace trust.** Hooks, plugins, MCP servers and shell-executing
  settings from a repository require an explicit trust confirmation.
- **Authorization is server-side.** The CLI may hide an action; the API
  rejects the request.
- **Dangerous flags** (`--dangerously-*`) are loud, policy-gated and refused
  in an untrusted workspace.

## 11. Config, state and managed policy (§8, Appendices F, G)

- **Layered precedence** (see §5), schema-validated and versioned with
  migrations.
- **State is files under OS dirs** (`directories`), written atomically and
  locked (`fs4`) so multiple instances are safe; `rusqlite` only if queries
  are needed.
- **Managed policy** (MDM/GPO) wins over user and project settings; the CLI
  shows the active source and a "managed by your organization" notice.
- **`purge`** removes local state for a project; retention is documented.

## 12. Performance and startup (§11)

- **Fast path** for `--version`/`--help` before the engine is loaded
  (Appendix B).
- **Lazy-load** heavy commands; the TUI and the SDK are not on the fast path.
- **Budgets in CI:** cold start, `--help`, a small command; a regression is a
  failed build.
- **Bounded memory:** stream pages to stdout; handle `EPIPE` when piped into
  `head`.

## 13. Testing (§13.2)

- **Unit:** argument parsing, output mapping, exit-code mapping, config
  precedence, sanitizer, terminal guard.
- **Integration:** `wiremock` against a mock server; no production data.
- **Contract:** every output mode has a golden file (`insta`); every exit
  code has a test; every JSON schema is versioned.
- **PTY e2e:** drive the real TUI in a pseudo-terminal (`portable-pty`), wait
  on screen conditions, never arbitrary sleeps; assert the terminal is
  restored after SIGINT and after a crash.
- **Fuzz:** the sanitizer and the parsers (`cargo-fuzz`).
- **Cross-platform:** the same suite on Linux, macOS and Windows for the
  path/shell/signal adapters (Appendix I).

## 14. Cross-skill contract

- `cli-rust-review` reviews a change and ranks a broken architecture contract
  above every other finding.
- `cli-rust-port` ports shell scripts and other CLIs to a structured Rust
  CLI with the same behavior and tests first.
- The `lints/` pack is the machine-checkable half. When this skill and the
  lints disagree, the lints win and this file is fixed.

## Sources

- `references/cli-contract.md` — streams, modes, exit codes, output
  envelopes, flags, help and completions.
- `references/tui-and-terminal.md` — ratatui/crossterm layout, flicker-free
  rendering, capability negotiation, TerminalGuard, keybindings.
- `references/rust-cli-architecture.md` — the ADRs, the crate ecosystem, the
  hexagonal layers and ports, the fast path, config precedence, budgets.
- `references/platform-and-security.md` — the three-OS matrix, path
  containment, the threat model, the sanitizer, the device flow, signing.
- `references/testing-and-release.md` — the test pyramid, the review
  checklist, the command and release DoD, the three-OS CI matrix.
