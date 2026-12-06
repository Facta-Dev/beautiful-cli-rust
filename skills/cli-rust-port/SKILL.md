---
name: cli-rust-port
description: >-
  Port an existing command-line tool or terminal UI to a structured,
  scriptable Rust CLI with the same behavior: a POSIX shell script, a legacy
  Python or Node script, a Click/Typer, cobra, commander or clap CLI, or a
  web flow that needs a terminal entry point. Use this skill whenever the
  user asks to migrate, convert, rewrite, or port a script or CLI to Rust, or
  to modernize a TUI with ratatui. Trigger on port, migrate, convert, rewrite
  as a Rust CLI, "turn this bash script into a command", "move this to
  ratatui", or a pasted script. Port the tests first, keep behavior
  identical, and write a PORTING.md.
---

# Rust CLI port

> Playbook set: start with [`PLAYBOOK_MASTER.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_MASTER.md) —
> the catalog, precedence and cross-playbook invariants — then
> [`PLAYBOOK_CLI_RUST.md`](https://github.com/Facta-Dev/ai-coding-playbook/blob/main/PLAYBOOK_CLI_RUST.md). This skill is the runnable companion of that
> contract.

A port preserves behavior while changing the implementation. The output is not
a shell script wrapped in Rust; it is a command a Unix user would have
written, with the same observable behavior and tests proving it.

## 1. The order of work

1. **Read the source and its tests.** The tests are the specification. If
   there are none, write characterization tests against the current behavior
   first: stdout, stderr, exit codes, files written, signals handled.
2. **Port the tests first.** Same cases, same assertions, in Rust. A port
   without a failing test is a rewrite with hope.
3. **Map every input and output.** Arguments, flags, env vars, stdin, files,
   stdout, stderr, exit codes, signals, side effects.
4. **Define the core.** Move the logic out of `main` into use cases behind
   port traits; the command becomes parse → call → map output and exit code
   (§3.1).
5. **Port the behavior.** One command at a time; keep the old script runnable
   during the transition if the project needs a cutover.
6. **Run the gates.** `cargo fmt --all -- --check`,
   `cargo clippy --workspace --all-targets --all-features -- -D warnings`,
   `cargo test --workspace`, the release binary, a pipe and a PTY smoke test.
7. **Write `PORTING.md`.** Every deliberate difference, every shell trick not
   reproduced, every flag and env change, and why.

## 2. Shell script → Rust

| Shell | Rust CLI |
|---|---|
| `$1`, `$2` | A typed positional argument in `clap`; validate and name it |
| `getopts` / a `while` on `$1` | `clap` with `derive`, generating help and completions |
| `set -euo pipefail` | Explicit `Result` handling; `?` and a typed error enum |
| `echo` | The output port (stdout carries data); diagnostics to stderr |
| `>&2` | `stderr` through the diagnostics port |
| `exit 1` | The documented exit-code table (usage 2, forbidden 4, not found 5) (§4.3, rule `exit-code-contract`) |
| `read -p` | A prompt only when `stdin.is_terminal()`; `--yes` / `--no-input` paths (CLI_RUST §4.1, rule `tty-gated-input`) |
| `$HOME/.config` | The OS config dir (`directories`) |
| `curl` | The generated SDK with auth, retry and the error envelope |
| `jq` in a pipeline | `--json` / `--stream-json` output modes with a versioned schema |
| `trap ... EXIT` | The `TerminalGuard` + cleanup on every exit path (§5.2) |
| `eval` / string `sh -c` | No `eval`; argument arrays and a reviewed adapter (§10.1, rule `command-args-only`) |
| `$(...)` parsing text | Structured values from the SDK or a typed parser |
| `mktemp` + `mv` | `tempfile` in the destination directory + atomic rename (§6.2, rule `path-containment`) |
| `flock` | `fs4` file locks, with stale-lock recovery |

## 3. Another CLI framework → Rust

- **Click/Typer (Python), cobra (Go), clap (Rust):** keep the command tree,
  the flags, the defaults, the env fallbacks and the exit codes. Map every
  command to a route-table entry; generate the help and the completions from
  it.
- **Commander/yargs (Node):** keep the names, but move the handler body into
  a use case; the parser is an adapter, not the application.
- **A TUI in another framework (Ink, blessed, textual, bubbletea):** map the
  state and the events to a ratatui `Model`/`update`/`view`; port the
  terminal guard first, because that is the part hardest to notice is
  missing.

## 4. Web flow → CLI

- **Same SDK, different frontend.** The CLI is another client of the same
  API; do not duplicate the request logic.
- **Same states.** Loading, empty, error, forbidden, ready — rendered as
  text or JSON, not as a web screen.
- **Auth:** the OAuth device flow (RFC 8628) headless, loopback + PKCE when
  a browser is available; tokens in the OS keystore.
- **Long operations:** `202` + `--wait` with progress on stderr; `Ctrl+C`
  stops the wait, not the server job, unless `--cancel-on-interrupt`.
- **Destructive actions** require `--yes` or an explicit confirmation; a
  non-TTY never prompts.

## 5. Behavior parity checklist

- [ ] Every command, flag, positional, env var and config key exists with
      the same default and precedence.
- [ ] stdout carries only the result; stderr carries diagnostics (rule
      `stdout-data-only`, §4.1).
- [ ] Every exit code is documented and tested (rule `exit-code-contract`,
      §4.3).
- [ ] `--json` / `--stream-json` outputs match a versioned schema.
- [ ] `--help`, `--version` and the completions are generated and correct.
- [ ] Non-TTY: no prompts, no spinners, no color; a pipe works (`EPIPE`)
      (rules `tty-gated-input`, `tui-requires-tty`; §2.1, §4.1).
- [ ] Terminal state is restored on success, error, `SIGINT`, `SIGTERM` and
      a panic.
- [ ] Config and state live in the OS dirs, written atomically and locked
      (rule `path-containment`, §6.2).
- [ ] Signals map to the documented exit codes.
- [ ] Untrusted text is sanitized before it reaches the terminal (rule
      `escape-sanitizer`, §10.1, Appendix D); no secret is on argv or in a
      stream (rule `secrets-redacted`, §10.1, §4.2).
- [ ] OS branching lives in `platform/` (rule `os-boundary`, §6.1);
      `unsafe` only there, with a `// SAFETY:` invariant (rule
      `unsafe-isolated`, §10.2); no panicking call in a production path
      (rule `no-panic-production`, §10.2, §14).
- [ ] The original tests pass, ported; new tests cover the CLI-only paths.
- [ ] `PORTING.md` lists every deliberate difference.

## 6. What not to do

- **Do not keep `main` as the application.** A 900-line `main` with 40 flags
  is the script you meant to replace; move the logic into use cases.
- **Do not shell out for what the SDK can do.** `curl` and `jq` in the happy
  path lose the error envelope, the retries and the auth.
- **Do not print progress to stdout** because the old script did; that is
  the bug a pipe exposes.
- **Do not skip the PTY tests.** A TUI that looks right once and leaves the
  terminal broken on `Ctrl+C` is not ported.
- **Do not silently change behavior.** Reproduce the old quirk, pin it with
  a test, and list the fix as a follow-up — or fix it deliberately and say
  so.

## 7. Cross-skill contract

- `cli-rust-best-practices` is the target style; every ported command follows
  it.
- `cli-rust-review` reviews the port before release and ranks a broken
  architecture contract above every other finding.
- The `lints/` pack is the machine-checkable half; a port that needs a lint
  exception is a port that has not finished.
