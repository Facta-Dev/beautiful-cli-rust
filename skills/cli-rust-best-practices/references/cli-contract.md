# The CLI contract (Rust)

Digest of `PLAYBOOK_CLI_RUST.md` §4.1–§4.5, §13.2 and Appendix C. This is
the machine-readable surface: streams, exit codes and output envelopes. A
change to any of it is a version bump, not an edit.

## Streams and TTY behavior (§4.1)

| Context | stdout | stderr | Interactivity |
| --- | --- | --- | --- |
| Subcommand with TTY | Human-readable table/text result | Warnings, progress updates | Prompts allowed (`--yes` / `--no-input` skips) |
| Subcommand piped (`!stdout.is_terminal()`) | Clean result only (JSON if `--json`) | Warnings and errors | **No prompts**; fail with a clear error and an exit code |
| `-p` / `--print` mode | Final response or `json` / `stream-json` | Diagnostics and progress | Non-interactive |
| Interactive TUI | ratatui-rendered UI | Debug logs to a log file | Full keyboard/mouse |
| `CI=true` or `TERM=dumb` | Plain text / structured output | Plain text diagnostics | Non-interactive; no spinners |

- **Never** write a spinner, progress bar or ANSI escape to `stdout` when
  `!stdout.is_terminal()`. Progress goes to `stderr` only when
  `stderr.is_terminal()`; otherwise emit concise periodic lines or stay
  silent.
- Honor `NO_COLOR`, `FORCE_COLOR`, `--no-color`, `--color=auto|always|never`.
- When reading piped `stdin`, enforce byte caps and stream incrementally
  rather than buffering unbounded input.

Rust form of the TTY gate:

```rust
use std::io::IsTerminal;

let interactive = std::io::stdout().is_terminal() && std::io::stdin().is_terminal();
```

## Exit codes (§4.3)

| Exit code | Meaning |
| --- | --- |
| `0` | Success |
| `1` | General / unexpected error |
| `2` | Invalid CLI usage, arguments or flags |
| `3` | Authentication missing, invalid or expired |
| `4` | Authorization / permission denied (`forbidden`; includes `requiredPermission` when available) |
| `5` | Resource not found |
| `6` | Conflict (version mismatch, duplicate/idempotency conflict) |
| `7` | Input or schema validation error |
| `8` | Rate limited (`429`; honor `Retry-After`) |
| `9` | Network failure, DNS/TLS error, timeout or offline state |
| `10` | Server error (`5xx`) |
| `11` | Client upgrade required (`minVersion` / `upgrade-required`) |
| `130` | Interrupted by `SIGINT` / Ctrl+C |
| `143` | Terminated by `SIGTERM` |

- The table is versioned. A new code is a minor version; a changed meaning
  is a major version.
- Every code has a test. The mapping lives in one place, not at each call
  site.
- Errors travel as typed values; `std::process::exit(literal)` in the middle
  of a function is a finding (rule `exit-code-contract`).

## Flags and environment variables (§4.2)

| Flag / env var | Purpose |
| --- | --- |
| `-h/--help`, `-v/--version` | Generated help (with examples and exit codes) and version output |
| `-p/--print` | Headless single-run / automation mode |
| `--output-format text\|json\|stream-json`, `--output <file>` | Output format and optional file destination |
| `--json`, `--query <expr>`, `--fields a,b` | Machine-readable shaping and field projection |
| `--profile <name>`, `--tenant <id>` | Auth/config profile and target tenant (validated server-side) |
| `--yes/-y`, `--dry-run`, `--no-input` | Non-interactive execution; destructive actions need `--yes` or an explicit confirmation |
| `--limit`, `--cursor`, `--all` | Cursor pagination (`--all` streams with bounded memory and a hard safety ceiling) |
| `--wait`, `--timeout`, `--no-wait` | Async operations (`202 Accepted` → poll or watch until terminal state) |
| `--idempotency-key <k>` | Explicit idempotency key for mutating requests |
| `--debug [categories]`, `--verbose`, `--quiet` | Diagnostic verbosity and category filters |
| `--config <path>`, `--settings <file>` | Explicit configuration file overrides |
| `--permission-mode`, `--allowed-tools`, `--disallowed-tools` | Permission policy controls for agentic execution |
| `MYAPP_TOKEN`, `MYAPP_API_URL`, `MYAPP_PROFILE` | Environment overrides (tokens are never echoed or logged) |
| `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`, `SSL_CERT_FILE` | Proxy and custom CA trust configuration |

A secret is never a flag. `MYAPP_TOKEN` is the CI path; the OS keystore
(`keyring`) is the default (rule `secrets-redacted`).

## Output formats and schemas (§4.4)

Human text is the default: aligned, width-aware (`unicode-width`), clean
truncation with an ellipsis, never dependent on color alone.

`--json` emits a single envelope:

```json
{ "v": 1, "ok": true, "data": {}, "meta": { "correlationId": "", "requestId": "", "pagination": {} } }
```

```json
{ "v": 1, "ok": false, "error": { "code": "", "message": "", "requiredPermission": "", "correlationId": "" } }
```

`stream-json` is NDJSON on stdout: one versioned event per line, flushed
after each line, zero non-JSON chatter on stdout.

`--json-schema` (print mode) validates the structured final output against a
user-supplied JSON Schema and exits non-zero on validation failure.

Output schemas live in `contracts/` (`serde` + `schemars`), are validated by
contract tests, and follow semantic versioning.

## Help, completions, accessibility (§4.5)

- Generated `--help`, `myapp completion <bash|zsh|fish|powershell|elvish>`,
  generated man pages and Markdown reference docs.
- `clap` typo suggestions; concise error messages with the next step and a
  documentation URL.
- `--accessible` / `MYAPP_ACCESSIBLE=1` disables spinners and animations,
  keeps the output linear and screen-reader friendly, uses descriptive labels
  instead of ambiguous glyphs, falls back to ASCII box characters when the
  locale lacks Unicode width support, and respects `LANG`/`LC_*` and UTF-8
  handling on Windows.

## Stream-JSON event envelope (v1, Appendix C)

One envelope, one version field, additive-only changes within a version.

| Field | Type | Meaning |
| --- | --- | --- |
| `v` | integer | Envelope version (currently `1`) |
| `type` | string | Event type; unknown types are ignored by consumers |
| `ts` | string | RFC 3339 timestamp |
| `sessionId` | string | Session the event belongs to |
| `correlationId` | string | Request correlation id; present on the events that carry one |
| `payload` | object | Event payload |

Event types: `session.started`, `message.delta`, `tool.requested`,
`permission.requested`, `tool.result`, `progress`, `result`, `error`.

Rules:

- Consumers must ignore unknown `type` values and unknown fields.
- A new field is additive and stays within `v`.
- A removed field, a renamed field or a changed type bumps `v`.
- The stream ends with a terminal event; an interrupted stream is
  distinguishable from a complete one.

## Golden-test expectations (§13.2)

- One golden file per output mode: `--help`, the human table, the `--json`
  envelope, a `stream-json` sequence and the `--accessible` rendering.
- One test per exit code, asserting the code and the error payload.
- One schema assertion per envelope version.
- The goldens are regenerated deliberately: a diff in a golden file is a
  contract change until proven otherwise.
