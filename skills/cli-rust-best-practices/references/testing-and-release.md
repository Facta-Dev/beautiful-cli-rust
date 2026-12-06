# Testing and release

Digest of `PLAYBOOK_CLI_RUST.md` §13, §14, §15.1 and Appendix I. The test
pyramid is where the contract is proven; the checklists are what a command
and a release must satisfy before they ship.

## The test pyramid (§13.2)

| Layer | Tooling | What it proves |
| --- | --- | --- |
| **Unit & TUI state** | `cargo test`, `ratatui::backend::TestBackend` | Domain rules, use cases, permission decisions, config precedence, `Model`/`update` transitions |
| **Integration & SDK** | `wiremock`, OS runners | SDK headers, retries, error mapping, SSE/WS reconnect and deduplication, keystore / file-lock / shell adapters, managed policy resolution |
| **Contract & golden** | `insta`, schema assertions | Subcommands match backend routes and permissions, exit-code mappings, `json` and `stream-json` schemas, snapshots of `--help`, tables, JSON and `--accessible` output |
| **PTY e2e & terminal matrix** | `portable-pty`, ConPTY | The compiled binary in a real pseudo-terminal: interrupts, resize, paste, keybindings, and the terminal restored afterwards |
| **Security, fuzz & performance** | `proptest`, `cargo-fuzz`, benches | Escape injection, path traversal, command injection, secrets in logs, update tamper and downgrade, workspace trust; startup, frame and RSS budgets |

Rules that make the pyramid real:

- **No arbitrary sleeps.** A PTY test waits on a screen condition, never on
  a timer.
- **The terminal is restored** after `SIGINT` and after a crash; both are
  asserted.
- **The built artifact is tested**, not only the source: the release binary,
  stripped, is what the smoke test runs.
- **No production data.** `wiremock` serves fixtures; the e2e suite talks to a
  mock server.
- **Deterministic time and randomness.** `ClockPort` and the random seed are
  injected, so a test never flakes on the clock.
- **Golden files are regenerated deliberately.** A diff in a golden file is a
  contract change until proven otherwise.
- **Cross-platform adapters are tested on every OS** in the matrix, not
  emulated on one.

## The review checklist (§14)

### Patterns to adopt

- **Headless core + thin adapters.** Use cases and event emission live in
  `application`, so the TUI, `-p`, the subcommands and `serve` share
  identical behavior.
- **Command generation from contracts.** Resource subcommands and schemas
  come from the route table / OpenAPI / JSON Schema, not from hand-written
  divergent definitions.
- **Sanitize-then-render.** Strip untrusted control and escape sequences
  before formatting, then apply trusted styles, links and display widths
  (`unicode-width`) deliberately.
- **Atomic state and safe concurrency.** Temp file + rename for config and
  session files; file locks with stale-lock recovery.
- **Explicit trust and fail-closed policy.** Workspace trust before
  repo-defined hooks, plugins, MCP servers or commands; a managed `deny`
  overrides a permissive local setting.
- **Clean-machine release verification.** Signed, notarized artifacts are
  tested on clean VMs and containers across every target OS, architecture and
  shell before rollout.

### Anti-patterns to reject

- Business logic, API calls or permission checks inside a ratatui view or a
  `clap` argument handler.
- Spinners, ANSI escapes or status chrome on `stdout` when piped or in
  `json`/`stream-json` mode.
- An interactive prompt when `stdin`/`stdout` is not a TTY or `--no-input` is
  set.
- Raw untrusted strings passed to the terminal, or untrusted values
  interpolated into a shell string (or `.cmd`/`.bat` quoting ignored on
  Windows).
- Terminal raw mode, alternate screen, mouse capture, bracketed paste or
  kitty keys left active after an error, panic or signal.
- `#[cfg(target_os = ...)]` or OS API calls scattered across `domain` and
  `application`; Git Bash/WSL assumed on native Windows.
- Hard-coded terminal features with no capability negotiation; full
  unthrottled redraws on every token; alternate-screen views that trap the
  user with no scrollback.
- Tokens in config files, CLI arguments or unredacted logs; unsigned or
  downgrade-permitted updates; overwriting a running Windows `.exe` in place.
- Heavy startup initialization before `--version`/`--help`; unredacted
  telemetry enabled by default.

### The rules behind the checklist

Every checklist item maps to a lint rule or a playbook section, so the review
cites a rule rather than an opinion.

| Checklist item | Rule | Section |
| --- | --- | --- |
| Errors map to a documented code | `exit-code-contract` | §4.3 |
| No chrome on stdout | `stdout-data-only` | §4.1 |
| A piped run never prompts | `tty-gated-input` | §4.1 |
| The TUI needs a terminal | `tui-requires-tty` | §2.1, §4.1 |
| Untrusted text is sanitized | `escape-sanitizer` | §10.1, Appendix D |
| No panicking production path | `no-panic-production` | §10.2, §14 |
| `unsafe` only in `platform/` | `unsafe-isolated` | §10.2 |
| OS mechanics in `platform/` | `os-boundary` | §6.1 |
| No secret on argv or in a stream | `secrets-redacted` | §10.1, §4.2 |
| No shell string | `command-args-only` | §10.1 |
| Path containment | `path-containment` | §6.2 |

## The command DoD (§15.1)

A command is done when all of these hold:

- [ ] The spec covers flags, args, schemas, exit codes, route and
      permission, TTY versus pipe, OS notes and test levels.
- [ ] The logic lives in use cases, not in the argument handler.
- [ ] `--json` and `stream-json` work and their golden tests pass.
- [ ] Errors map to the exit codes `0`–`143`, with `requiredPermission` and
      `correlationId` in the error payload.
- [ ] A non-TTY never prompts.
- [ ] `--yes` and `--dry-run` are guarded.
- [ ] The output is sanitized and width-checked.
- [ ] `NO_COLOR` and `--accessible` are verified.
- [ ] Three-OS CI passes.
- [ ] `--help`, the completions and the reference docs are updated.
- [ ] The startup and memory budgets are met.

## The release DoD (§15.1)

A release is ready when all of these hold:

- [ ] `--locked` builds pass for every target.
- [ ] Checksums, an SBOM and provenance are generated.
- [ ] The unit, `TestBackend`, SDK integration, contract, golden, PTY e2e,
      security and perf suites are green.
- [ ] Authenticode / Developer ID and notarization / GPG signing are
      verified on clean machines.
- [ ] The signed update manifest and the rollback path are tested.
- [ ] The staged rollout (`canary` → `latest` → `stable`) and the kill
      switch are ready.
- [ ] `CODEOWNERS`, the ADRs, `docs/support-matrix.md`, the runbooks and the
      release KPIs are in place: crash-free sessions, startup p50/p95, update
      success rate, exit-code error rates.

## The three-OS CI matrix (Appendix I)

```yaml
strategy:
  fail-fast: false
  matrix:
    include:
      - { os: ubuntu-latest,     target: x86_64-unknown-linux-gnu }
      - { os: ubuntu-latest,     target: x86_64-unknown-linux-musl, container: alpine:3.20 }
      - { os: ubuntu-24.04-arm,  target: aarch64-unknown-linux-gnu }
      - { os: macos-13,          target: x86_64-apple-darwin }
      - { os: macos-latest,      target: aarch64-apple-darwin }
      - { os: windows-latest,    target: x86_64-pc-windows-msvc }
      - { os: windows-11-arm,    target: aarch64-pc-windows-msvc }
```

Every row runs:

1. `cargo fmt --check` and `cargo clippy --all-targets -- -D warnings`.
2. `cargo test --locked --all-targets`.
3. `cargo build --locked --release --target <target>`.
4. The target smoke script: `--version`, `--help`, one headless command, one
   piped run, and a non-TTY assertion that nothing prompts.

The musl row runs in an Alpine container so the glibc assumption cannot
creep in. The Windows row asserts that a piped run stays parseable.
