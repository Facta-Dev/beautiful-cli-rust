---
id: CLI_RUST
version: 1.2.0
status: active
last_reviewed: 2026-12-05
review_cadence_days: 60
owner: client-platform
depends_on: [URLS, SECURITY]
---

# PLAYBOOK_CLI_RUST.md — Cross-platform enterprise terminal CLI/TUI playbook in Rust (Linux · macOS · Windows)

## Parts

This playbook is split so each file stays navigable. Sections keep
their original numbers; a reference to a section not in this file lives in a
sibling part.

| Part | File | Covers |
|---|---|---|
| 1 | [`PLAYBOOK_CLI_RUST.md`](PLAYBOOK_CLI_RUST.md) | 1. Decisions up front (record each as an ADR) … 6. Platform specifics (Linux · macOS · Windows) |
| 2 | [`PLAYBOOK_CLI_RUST_PART2.md`](PLAYBOOK_CLI_RUST_PART2.md) | 7. Backend integration, SDK, realtime & caching … Appendix C — Stream-JSON event envelope (v1) |
| 3 | [`PLAYBOOK_CLI_RUST_PART3.md`](PLAYBOOK_CLI_RUST_PART3.md) | Appendix D — Terminal output sanitizer … Appendix J — Default keybindings & enterprise overrides |


This document defines the complete engineering, security, testing, and
deployment contract for building, shipping, and operating an **enterprise-grade
command-line product in Rust in the style of Claude Code**: an interactive
terminal UI (`ratatui` + `crossterm`) with streaming output, slash commands,
autocomplete, and permission dialogs, **together with** a deterministic headless
mode (`print`/`json`/`stream-json`), resource subcommands generated/aligned with
API contracts, RPC server mode (`serve`), optional MCP integration, workspace
trust, managed enterprise policy, and signed cross-platform distribution across
**Linux, macOS, and Windows**.

It follows the same broader product architecture: **hexagonal architecture +
vertical slices**, a typed **SDK** mirroring backend routes and schemas,
Elm-inspired presentation (`Model` → `Msg` → `update` → `view`) mapped from
MVVM concepts, server-side authorization, and spec/test-driven delivery. It
extends and must stay consistent with `PLAYBOOK_URLS.md` (routes, permissions),
`PLAYBOOK_BACKEND.md` (slices, realtime, idempotency), `PLAYBOOK_FRONTEND.md`
(ViewModels/state contracts, error taxonomy), `PLAYBOOK_SECURITY.md`,
`PLAYBOOK_TESTS.md`, `PLAYBOOK_AUDIT.md`, `PLAYBOOK_CLAUDE_CODE.md`
(instructions, skills, hooks, multi-session patterns), `PLAYBOOK_DESKTOP_QT.md`
(realtime state machine, policy, updater), and the mobile playbooks.

### Core Invariants (Non-Negotiable)

1. **One headless core, many frontends.** Use cases, port traits, permission
   rules, and the event bus live independently of terminal rendering. The TUI,
   print mode, resource subcommands, RPC server, and IDE integrations consume
   the same core.
2. **Everything is scriptable.** Every operation works without a TTY. `stdout`
   carries structured/primary output; `stderr` carries diagnostics, warnings, and
   interactive chrome; exit codes and output schemas are versioned contracts.
3. **Be TTY-aware.** Enable interactive controls only when `stdin` and `stdout`
   are terminals; honor `NO_COLOR`, `FORCE_COLOR`, `CI`, and `TERM=dumb`;
   degrade gracefully without panicking.
4. **Terminal state is sacred.** Raw mode, alternate screen, cursor visibility,
   mouse capture, bracketed paste, enhanced key protocols, and synchronized
   output are always restored on normal exit, error, panic, or OS signal.
5. **Untrusted text never reaches the terminal raw.** LLM tokens, server
   payloads, file contents, repository names, and filenames are sanitized for
   control sequences and ANSI/OSC/CSI escapes prior to rendering.
6. **Safe by default.** Workspace trust gates, explicit permission prompts,
   redacted logs, no secrets in config or CLI arguments, signed artifacts, and
   verified updates.
7. **Cross-platform by construction.** OS-specific mechanics live strictly inside
   `platform/` adapters; three-OS CI is mandatory; paths, shells, signals,
   permissions, and encodings are tested explicitly.
8. **Startup time is a feature.** Fast path for `--version` and `--help`, lean
   crate feature selection, disciplined initialization, single native binary,
   and latency/memory budgets enforced in CI.
9. **Authorization is on the server.** The CLI never grants permissions on its
   own; `{userType}` or command namespaces (`app`, `admin`, `partner`) shape
   UX/routing, while the backend enforces authentication, tenant context, RBAC,
   and ownership.
10. **Admins can govern it.** Managed policies, update channels, pinned
    versions, mirrors, kill switches, diagnostics, and audit trails are
    supported out of the box.
11. **Releases are signed, reproducible, and reversible.**

> Verification note: ecosystem status as of December 2026. Reference tools in
> this space include **Codex CLI** (rewritten in Rust with `ratatui`), **Claude
> Code** (TypeScript/React with Ink + native per-platform binaries), **Gemini
> CLI** (TypeScript/React 19 + Ink), and **Crush** (Go, Bubble Tea v2). Entries
> marked **(verify)** depend on crate versions, terminal emulator behavior, or
> OS updates and should be validated against your pinned toolchain and test
> matrix. Budgets are starting baselines to calibrate on target hardware.

---

## 1. Decisions up front (record each as an ADR)

Every foundational choice below should be recorded in `docs/adr/` with context,
trade-offs, and rollback criteria.

| # | Decision | Enterprise Recommendation | Rationale & Alternatives |
|---|---|---|---|
| D1 | Language & async runtime | **Rust** (latest stable edition, e.g., Rust 2024) + **`tokio`** | Produces a single native binary per target with low idle RSS, deterministic cleanup (`Drop`), and strong compile-time guarantees. TS/Bun/Node + Ink or Go + Bubble Tea v2 remain viable when sharing TS ViewModels or prioritizing rapid UI iteration |
| D2 | TUI framework & backend | **`ratatui`** + **`crossterm`** with a thin `ui_kit` layer; incremental state diffs + DEC synchronized output (mode 2026) where supported | Native cell-level rendering, high throughput, clean `TestBackend` support; degrades to plain text/line mode when not a TTY |
| D3 | Packaging & distribution | Native release binaries per OS/arch/libc (`gnu` and `musl` on Linux, `x86_64` and `aarch64` across Linux/macOS/Windows) via CI/`cargo-dist`, **plus** an optional `npm` wrapper using optional platform dependencies | Eliminates runtime installation friction for end users while supporting `npm`, Homebrew, WinGet, Scoop, Chocolatey, `apt`/`dnf`, MSI/`.pkg`, and Docker |
| D4 | CLI argument parser | **`clap`** (`derive` + dynamic/registry registration) + **`clap_complete`** + **`clap_mangen`** | Generates `--help`, shell completions, and man pages/reference docs directly from command definitions; pairs cleanly with route-table/OpenAPI command generation |
| D5 | SDK & HTTP stack | Generated **Rust SDK** over **`reqwest`** (`rustls` or native TLS) + **`tower`** middleware (`trace`, `timeout`, `retry`, auth/tenant/correlation injectors) | Mirrors backend routes, DTOs, idempotency, and error taxonomy consistently across slices |
| D6 | Output contracts | `text` (human), `json` (versioned single envelope), `stream-json` (versioned NDJSON events); schemas in `contracts/` (`serde` + `schemars`) | Makes CLI and agent/print mode deterministic for CI, scripts, and IDE bridges |
| D7 | Authentication | **OAuth 2.0 Device Authorization Grant (RFC 8628)** for headless/SSH/containers + **Authorization Code + PKCE with loopback (RFC 8252)** for interactive local sessions; tokens in OS keystore; API token/OIDC for CI | `PLAYBOOK_SECURITY.md` §4; avoids embedded browsers and plaintext token files |
| D8 | Local persistence & locking | OS-standard paths (`directories` crate), JSON/JSONL (`serde_json`), atomic writes (`tempfile` + rename), file locks (`fs4` / `fd-lock`) for multi-process safety; `rusqlite` only if relational indexing is needed | Human-inspectable state, safe concurrent CLI invocations, crash-resistant writes |
| D9 | Realtime transport | SSE streaming (`reqwest` byte stream parser) and WebSocket (`tokio-tungstenite`) optional, sharing the state machine from `PLAYBOOK_DESKTOP_QT_PART2.md` §8; polling fallback | Consistent reconnect, deduplication, and `Last-Event-ID` resume semantics |
| D10 | Extensibility | Markdown slash commands, skills (`SKILL.md`), lifecycle hooks, versioned plugins, and MCP client (`stdio`/HTTP/SSE), all gated by workspace trust and managed policy | `PLAYBOOK_CLAUDE_CODE.md` patterns adapted to Rust with strict containment |
| D11 | Telemetry & logging | **Opt-in**, redacted telemetry via `tracing` + `tracing-opentelemetry`; local rotating debug logs (`tracing-appender`) always available with redaction | Balances enterprise privacy requirements with actionable field diagnostics |
| D12 | Auto-updater & signing | Signed manifest (Ed25519 via `ed25519-dalek`), channels (`stable`/`latest`/`canary`), staged cohort rollout, atomic swap, `myapp update --rollback`; admin policy controls | Protects against supply-chain tampering, downgrades, and bad releases |
| D13 | Supported platform matrix | Derive from Rust tier targets and enterprise fleet (e.g., macOS 13+, Windows 10 1809+, Ubuntu 20.04+, Debian 10+, Alpine 3.19+ **(verify)**); `x86_64` and `aarch64` on Linux, macOS, and Windows | Explicit `gnu` vs `musl` support avoids glibc mismatch surprises on Linux/Alpine |
| D14 | Shell execution | Per-OS shell adapters (`sh`/`bash`/`zsh`, PowerShell `pwsh`/`powershell.exe`, `cmd.exe`); Git Bash/WSL optional, never a hard requirement on native Windows | Respects native OS tooling and quoting rules |
| D15 | Binary & crate naming | Unique, collision-free binary name (e.g., `myapp`) verified against crates.io, package managers, and common `PATH` tools | Prevents shadow collisions and install failures |

### Recommended Enterprise Crate Ecosystem

| Concern | Recommended Crates | Notes / Selection Criteria |
|---|---|---|
| CLI & completions | `clap`, `clap_complete`, `clap_mangen` | Enable only needed features; keep `--version` and `--help` fast |
| Async & concurrency | `tokio`, `tokio-util`, `async-trait`, `futures` | Use `CancellationToken` for clean cancellation of network/tool tasks |
| TUI & terminal I/O | `ratatui`, `crossterm` | Pair with `ratatui::backend::TestBackend` for deterministic UI tests |
| Text, width & input | `unicode-width`, `unicode-segmentation`, `tui-textarea` (or custom buffer), `ignore` | Essential for CJK/emoji widths, grapheme cursors, and `.gitignore`-aware `@` search |
| Serialization & schemas | `serde`, `serde_json`, `toml`, `schemars`, `jsonschema` | Version wire envelopes (`v: 1`) and validate config/plugin/MCP payloads |
| HTTP, TLS & realtime | `reqwest` (with `rustls-tls` or `native-tls`), `tower`, `tokio-tungstenite`, `bytes` | Enforce TLS verification, timeouts, proxy support, and bounded buffers |
| Auth, crypto & keystore | `keyring` + OS-specific adapters (`security-framework` / `windows-sys` / D-Bus), `ed25519-dalek`, `sha2`, `rand`, `url` | Never roll custom crypto; separate update-signing and code-signing keys |
| Paths, FS & locking | `directories`, `tempfile`, `fs4` (or `fd-lock`), `walkdir` | Atomic writes via temp-file-in-target-dir + rename; canonicalize + containment checks |
| Observability & errors | `tracing`, `tracing-subscriber`, `tracing-appender`, `thiserror`, `anyhow` | `thiserror` for typed domain/app/contract errors; `anyhow` at top-level boundaries |
| Testing & fuzzing | `wiremock`, `insta`, `portable-pty`, `proptest`, `cargo-fuzz` | Deterministic PTY + `TestBackend` snapshots + property/fuzz tests |

---

## 2. Product surface

### 2.1 Execution modes

| Mode | Trigger | Behavior |
|---|---|---|
| **Interactive (TUI/REPL)** | `stdin` and `stdout` are TTYs and no print/subcommand/RPC mode is selected | Interactive session, streaming transcript, slash commands, autocomplete, permission dialogs, status bar |
| **Print / headless** | `-p` / `--print` (with prompt argument or piped `stdin`) | Executes once and exits; supports `--output-format text\|json\|stream-json`, `--input-format text\|stream-json`, `--max-turns`, `--max-budget`, `--json-schema`, `--no-session-persistence` |
| **Resource subcommands** | `myapp <module> <resource> <verb> [args] [flags]` | Deterministic CRUD and domain actions against backend APIs; formatted table/text or JSON output; no TUI |
| **Serve (RPC)** | `myapp serve [--stdio \| --socket <path>]` | Exposes headless core over NDJSON/JSON-RPC on stdio or a permission-restricted local Unix socket / Windows named pipe |
| **MCP server (optional)** | `myapp mcp serve` | Exposes selected CLI capabilities as Model Context Protocol tools **(verify scope/need)** |
| **Maintenance & auth** | `doctor`, `update`, `install <channel\|version>`, `config`, `completion`, `version`, `auth login\|logout\|status`, `cache`, `purge` | Diagnostics, self-update, config inspection/editing, shell completions, auth lifecycle, housekeeping |

`myapp auth status` exits `0` when authenticated with a valid/refreshable session and non-zero when unauthenticated or expired, making it reliable in shell scripts and CI pipelines.

### 2.2 Command taxonomy (aligned with `PLAYBOOK_URLS.md`)

```text
myapp [global flags] <module> <resource> <verb> [args]              # app experience (default userType)
myapp admin <module> <resource> <verb> --tenant <id> [args]         # admin experience (authorized server-side)
myapp partner <module> …                                            # partner experience

myapp funnels leads get <leadId>                                    ↔ GET  /api/v1/app/funnels/leads/{leadId}
myapp funnels leads list --stage won --limit 50                     ↔ GET  /api/v1/app/funnels/leads?stage=won&limit=50
myapp projects launch <projectId>                                   ↔ POST /api/v1/app/projects/{projectId}/launch (202 → --wait)
myapp admin tenants users suspend <tenantId> <userId>               ↔ POST /api/v1/admin/tenants/{tenantId}/users/{userId}/suspend

```

Rules:

* Commands are **generated/registered from the backend route table and OpenAPI spec**, then augmented with CLI-specific UX flags (output shaping, pagination, `--wait`, `--dry-run`).
* Passing `admin` or `--tenant <id>` only selects the target route/header; **authorization is always enforced on the server** via token claims, tenant membership, RBAC, and resource ownership.
* Standard verbs are `list|get|create|update|delete` plus explicit domain action verbs (`launch`, `suspend`, `resume`, `export`, etc.).

### 2.3 Slash commands (inside the TUI)

Built-in commands include `/help`, `/status`, `/config`, `/doctor`, `/login`, `/logout`, `/clear`, `/compact` (when agentic mode is active), `/resume`, `/model`, `/permissions`, `/hooks`, `/skills`, `/plugins`, `/mcp`, `/tasks`, and `/exit`.
User-defined and project-defined slash commands are Markdown files with frontmatter discovered from configured directories, surfaced in `/` autocomplete, and executed through the same application use cases as subcommands or TUI state actions.

---

## 3. Architecture: hexagonal + vertical slices + Elm/MVVM

### 3.1 Layers & dependency flow

```text
┌──────────────────────────────────────── CLI process ─────────────────────────────────────────┐
│ INBOUND ADAPTERS                                      OUTBOUND ADAPTERS                       │
│ clap parser · slash commands · TUI Model+View         SDK/HTTP · Realtime (SSE/WS/poll)       │
│ stdio/socket RPC server · signal handlers · timers    Filesystem · OS keystore · Shell/process │
│                                                        Browser opener · Clipboard · Terminal   │
│            │                                           Telemetry · Updater · MCP · Plugins     │
│            ▼                                                   ▲                               │
│     APPLICATION (use cases, ports, policy, permission engine, session/context, event bus) ─────┘ │
│            ▼                                                                                   │
│     DOMAIN (entities, value objects, rules, domain events)                                     │
└────────────────────────────────────────────────────────────────────────────────────────────────┘

```

| Layer | Responsibility | Allowed Dependencies | Forbidden Dependencies |
| --- | --- | --- | --- |
| **domain** | Entities, value objects/newtypes, domain rules, domain events | `shared_kernel`, `std`/`core`, `serde` (if needed for domain events) | `ratatui`, `crossterm`, `tokio`, `reqwest`, `std::fs`, `std::env`, `std::process` |
| **application** | Use cases, **port traits**, permission evaluator, config resolver, session/context orchestrator, event bus | `domain`, `contracts`, `shared_kernel`, async/channel primitives | Concrete adapters, `crossterm`/`ratatui` rendering, raw OS/HTTP clients |
| **adapters/in** | `clap` command handlers, slash handlers, TUI `Model`/`update`/`view`, RPC server, signal listeners | `application`, `contracts`, `domain`, `ui_kit` | Other slices' internal modules, direct SDK/HTTP clients |
| **adapters/out** | Generated SDK client, SSE/WS/polling transports, session/cache storage, OS keystore, shell runner, updater, MCP, plugins | Application port traits, `platform`, `contracts`, SDK | UI widgets/views |
| **platform** | OS-specific implementations behind traits (`paths`, `signals`, `shell`, `process_tree`, `keystore`, `clipboard`, `opener`, `terminal_modes`, `fs_lock`, `console_encoding`) | OS APIs, `#[cfg(target_os = ...)]`, `shared_kernel` | `domain`, `application`, UI views |
| **contracts** | DTOs, error codes, exit codes, `json`/`stream-json` schemas, policy schema, route table metadata | `shared_kernel`, `serde`, `schemars` | Inbound/outbound adapters, runtime/UI crates |

Architectural enforcement rules:

* **`#[cfg(target_os = ...)]` and OS-specific syscalls/APIs belong in `platform/**` (and build/packaging scripts). Keep `domain` and `application` cross-platform and deterministic under `cargo test`.
* `application` depends only on abstractions (port traits), never on concrete infrastructure crates.
* A **typed event bus** publishes engine events (`SessionStarted`, `MessageDelta`, `ToolRequested`, `PermissionRequested`, `ToolResult`, `Progress`, `Result`, `Error`). The TUI turns them into `Msg`s; print mode serializes NDJSON; RPC forwards them.
* Enforce layer boundaries in CI via workspace crate boundaries, `clippy` lints, and an architecture test suite (`tests/_platform/architecture/`) that checks module/crate dependency graphs.

### 3.2 Ports (examples in Rust)

```rust
use async_trait::async_trait;
use std::collections::HashSet;
use std::path::Path;

pub type AppResult<T> = Result<T, AppError>;

#[async_trait]
pub trait SessionStorePort: Send + Sync {
    async fn append(&self, session_id: &str, event: SessionEvent) -> AppResult<()>;
    async fn list(&self) -> AppResult<Vec<SessionInfo>>;
    async fn purge(&self, opts: PurgeOpts) -> AppResult<()>;
}

#[async_trait]
pub trait SecretStorePort: Send + Sync {
    async fn get(&self, key: &str) -> AppResult<Option<String>>;
    async fn set(&self, key: &str, value: &str) -> AppResult<()>;
    async fn remove(&self, key: &str) -> AppResult<()>;
}

#[async_trait]
pub trait ConfigPort: Send + Sync {
    async fn resolve(&self) -> AppResult<EffectiveConfig>;
    async fn set(&self, scope: ConfigScope, key: &str, value: serde_json::Value) -> AppResult<()>;
}

#[async_trait]
pub trait ShellPort: Send + Sync {
    async fn run(&self, cmd: ShellCommand, opts: RunOpts) -> AppResult<ShellResult>;
}

pub trait TerminalPort: Send + Sync {
    fn caps(&self) -> TerminalCaps;
    fn enter_raw(&self) -> AppResult<()>;
    fn restore(&self);
    fn write_raw(&self, text: &str) -> AppResult<()>;
}

#[async_trait]
pub trait OpenerPort: Send + Sync {
    async fn open_url(&self, url: &str) -> AppResult<bool>;
    async fn open_path(&self, path: &Path) -> AppResult<bool>;
}

#[async_trait]
pub trait ClipboardPort: Send + Sync {
    async fn write_text(&self, text: &str) -> AppResult<bool>;
}

#[async_trait]
pub trait PermissionPort: Send + Sync {
    async fn decide(&self, req: ToolRequest, ctx: PermCtx) -> AppResult<PermissionDecision>;
}

#[async_trait]
pub trait UpdaterPort: Send + Sync {
    async fn check(&self, channel: Channel) -> AppResult<Option<UpdateInfo>>;
    async fn apply(&self, info: &UpdateInfo) -> AppResult<ApplyResult>;
    async fn rollback(&self) -> AppResult<()>;
}

pub trait TelemetryPort: Send + Sync {
    fn event(&self, name: &str, props: serde_json::Value);
}

pub trait ClockPort: Send + Sync {
    fn now_millis(&self) -> u64;
}

pub trait RealtimePort: Send + Sync {
    fn set_topics(&self, topics: HashSet<String>);
}

```

### 3.3 Presentation in the TUI (Elm / MVVM mapping)

* **Model (ViewModel state)** stores screen state, status (`Loading | Ready | Empty | Forbidden | NotFound | Offline | Error | PolicyBlocked`), input buffer state, autocomplete candidates, modal dialogs, scroll offsets, and theme tokens—free of I/O or permission side effects.
* **Update** processes `Msg`s (engine events, terminal key/mouse/paste/resize events, background timers, user actions) and returns state mutations plus explicit `Cmd` effects (async tasks/use-case calls).
* **View** renders `Model` onto `ratatui::Frame` using `ui_kit` widgets and theme styles without mutating domain state or embedding authorization logic.
* **Single source of truth**: `Model` owns presentation state; transcript entries are derived from structured session events with bounded windowing so long sessions stay responsive.

### 3.4 Vertical slices

Slices align with backend domain modules and URL paths: `auth`, `config`, `projects`, `funnels`, `campaigns`, `tenants` (`admin`), `usage`, `billing`, `session` (agent/conversation loop), `extensions` (skills, hooks, plugins, MCP), and `update`. Each slice contains `domain`, `application`, `adapters` (`in`, `out`), `contracts`, `model`, and `view`, communicating across slices only via `contracts` and `shared_kernel`.

---

## 4. CLI UX contract (scriptable by design)

### 4.1 Streams and TTY behavior

| Context | `stdout` | `stderr` | Interactivity |
| --- | --- | --- | --- |
| Subcommand with TTY | Human-readable table/text result | Warnings, progress updates | Prompts allowed (`--yes` / `--no-input` skips) |
| Subcommand piped (`!stdout.is_terminal()`) | Clean result only (JSON if `--json`) | Warnings and errors | **No prompts**; fail with clear error & exit code |
| `-p` / `--print` mode | Final response or `json` / `stream-json` | Diagnostics and progress | Non-interactive |
| Interactive TUI | `ratatui` rendered UI | Debug logs written to log file, never cluttering UI | Full keyboard/mouse (where supported) |
| `CI=true` or `TERM=dumb` | Plain text / structured output | Plain text diagnostics | Non-interactive; no spinners/animations |

* **Never** emit spinners, progress bars, or ANSI escape codes to `stdout` when `!stdout.is_terminal()`. Place progress indicators on `stderr` only when `stderr.is_terminal()`; otherwise emit concise periodic lines or stay silent.
* Honor `NO_COLOR`, `FORCE_COLOR`, `--no-color`, and `--color=auto|always|never`.
* When reading piped `stdin`, enforce configurable byte caps and stream incrementally rather than buffering unbounded input in memory.

### 4.2 Flags and environment variables

| Flag / Env Var | Purpose |
| --- | --- |
| `-h/--help`, `-v/--version` | Generated help (with examples and exit codes) and version output |
| `-p/--print` | Headless single-run / automation mode |
| `--output-format text|json|stream-json`, `--output <file>` | Output format and optional file destination |
| `--json`, `--query <expr>`, `--fields a,b` | Machine-readable shaping and field projection for resource subcommands |
| `--profile <name>`, `--tenant <id>` | Selects auth/config profile and target tenant (`X-Tenant-Id`, validated server-side) |
| `--yes/-y`, `--dry-run`, `--no-input` | Non-interactive execution; destructive actions require `--yes` or explicit confirmation |
| `--limit`, `--cursor`, `--all` | Cursor pagination (`--all` streams pages with bounded memory and a hard safety ceiling) |
| `--wait`, `--timeout`, `--no-wait` | Asynchronous operations (`202 Accepted` → poll or realtime watch until terminal state) |
| `--idempotency-key <k>` | Explicit idempotency key for mutating requests |
| `--debug [categories]`, `--verbose`, `--quiet` | Diagnostic verbosity and category filters |
| `--config <path>`, `--settings <file>` | Explicit configuration file overrides |
| `--permission-mode`, `--allowed-tools`, `--disallowed-tools` | Permission policy controls for agentic execution |
| `MYAPP_TOKEN`, `MYAPP_API_URL`, `MYAPP_PROFILE` | Environment overrides (tokens are never echoed or logged) |
| `HTTP_PROXY`, `HTTPS_PROXY`, `NO_PROXY`, `SSL_CERT_FILE` | Proxy and custom CA trust configuration |

### 4.3 Exit codes (versioned contract; documented in `--help`)

| Exit Code | Meaning |
| --- | --- |
| `0` | Success |
| `1` | General / unexpected error |
| `2` | Invalid CLI usage, arguments, or flags |
| `3` | Authentication missing, invalid, or expired |
| `4` | Authorization / permission denied (`forbidden`; includes `requiredPermission` when available) |
| `5` | Resource not found |
| `6` | Conflict (version mismatch, duplicate/idempotency conflict) |
| `7` | Input or schema validation error |
| `8` | Rate limited (`429`; honor `Retry-After`) |
| `9` | Network failure, DNS/TLS error, timeout, or offline state |
| `10` | Server error (`5xx`) |
| `11` | Client upgrade required (`minVersion` / `upgrade-required`) |
| `130` | Interrupted by `SIGINT` / Ctrl+C |
| `143` | Terminated by `SIGTERM` |

### 4.4 Output formats and schemas

* **Human text**: aligned, width-aware tables (`unicode-width`), clean truncation with ellipsis, never dependent on color alone.
* **`--json` / `--output-format json**`: single envelope `{ "v": 1, "ok": true, "data": …, "meta": { "correlationId", "requestId", "pagination" } }` or `{ "v": 1, "ok": false, "error": { "code", "message", "requiredPermission?", "correlationId" } }`.
* **`stream-json`**: NDJSON (one JSON object per line on `stdout`), versioned (`v`), ordered, flushed after each line, zero non-JSON chatter on `stdout`; partial deltas and hook events opt-in.
* **`--json-schema`** (print mode): validates structured final output against a user-supplied JSON Schema and exits non-zero on validation failure.
* Output schemas reside in `contracts/`, are validated by contract tests, and follow semantic versioning.

### 4.5 Help, completions, accessibility & localization

* Generated `--help`, `myapp completion <bash|zsh|fish|powershell|elvish>`, generated manpages/Markdown reference docs, `clap` typo suggestions, concise error messages with next steps and documentation URLs.
* `--accessible` / `MYAPP_ACCESSIBLE=1`: disables spinners/animations, keeps output linear and screen-reader friendly, uses descriptive labels instead of ambiguous glyphs, falls back to ASCII box/status characters when locale/terminal lacks Unicode width support, respects `LANG`/`LC_*` and UTF-8 handling on Windows.

---

## 5. Interactive TUI design

### 5.1 Layout and interactive workflows

```text
┌ transcript (streaming blocks, tool calls, diffs, tables, markdown) ────────┐
│ user / assistant / tool blocks, diffs, tables, markdown (incremental render) │
├ permission / modal dialog region (keyboard-first, audit-logged) ─────────────┤
├ composer (multiline, history Ctrl+R, @ file search, / slash palette, paste) ─┤
└ status line (profile · tenant · mode · tokens/cost · conn · version) ────────┘

```

* **Scrollback-friendly default**: design rendering around normal terminal flow/viewport behavior so native terminal scrollback, text selection, and copy/paste work naturally; support alternate-screen fullscreen mode for dashboards/watch views without trapping the user.
* **Flicker-free rendering**: `ratatui` incremental buffer diffing, optional **synchronized output** (DEC mode 2026) when negotiated, frame throttling (≤ 30–60 fps), and streaming delta coalescing.
* **Streaming markdown & diffs**: incremental/append-only parsing rather than re-parsing huge histories on every token; syntax highlighting (`syntect` or lightweight highlighter loaded lazily), bounded diff views, OSC 8 links where supported.
* **Long-session resilience**: virtualize/window visible transcript entries, cap in-memory history, persist full session history to JSONL on disk.
* **Terminal resize**: handle `crossterm::event::Event::Resize(cols, rows)` and `SIGWINCH`; reflow cleanly and never panic in narrow/short terminals.
* **Input & keybindings**: multiline editing, bracketed paste (`Event::Paste` — summarize large pastes safely instead of flooding or executing), history search (`Ctrl+R`), `@` fuzzy file lookup (respecting ignore files via `ignore`), `/` command palette, configurable `keybindings.json` with per-terminal overrides (`Shift+Enter`, `Alt+Enter`, `Ctrl+Space` across ConPTY, iTerm2, kitty, WezTerm, `tmux`).
* **Interrupts & permissions**: `Esc` cancels active operation; first `Ctrl+C` cancels current turn/request, second (or `Ctrl+D` on empty input) exits; preserve draft input; background tasks tracked under `/tasks`. Permission dialogs show action, target, diff/preview, scope options (`allow once`, `allow always for project`, `deny`, `deny with reason`), keyboard shortcuts, and audit logging.
* **Themes & notifications**: auto-detect light/dark (OSC 11 with short timeout or `COLORFGBG`), high-contrast and colorblind-safe palettes, 16-color fallback, semantic theme tokens; optional OSC 9/bell notifications (sound off by default); restore terminal title on exit.

### 5.2 Terminal capability negotiation & lifecycle guard

Always **detect with short timeouts (≈ 100–200 ms) → enable supported features → fall back cleanly**, never sending terminal queries when not a TTY, caching results, supporting `MYAPP_TERMINAL_CAPS` overrides and `myapp doctor` inspection across TTY/size, color depth, `unicode-width`, DEC 2026 sync output, kitty keyboard protocol (`CSI ? u`), `modifyOtherKeys`/`win32-input-mode`, OSC 8 hyperlinks, write-only size-capped OSC 52 clipboard, OSC 11 background theme, optional mouse capture, and multiplexer/SSH awareness (`TMUX`, `STY`, `ZELLIJ`, `SSH_TTY`).

Use a `TerminalGuard` (`Drop` + explicit restore + `SIGINT`/`SIGTERM`/`SIGHUP`/Windows Ctrl handlers + panic hook) so raw mode, alternate screen, cursor visibility, mouse capture, bracketed paste, enhanced key flags, and synchronized output are always reset before exit.

---

## 6. Platform specifics (Linux · macOS · Windows)

### 6.1 OS matrix & `platform/` boundaries

| Area | Linux | macOS | Windows |
| --- | --- | --- | --- |
| Config / data / cache / state / runtime dirs | XDG (`$XDG_CONFIG_HOME`, `$XDG_DATA_HOME`, `$XDG_CACHE_HOME`, `$XDG_STATE_HOME`, `$XDG_RUNTIME_DIR`) | `~/Library/Application Support`, `~/Library/Caches`, `~/Library/Logs` | `%APPDATA%`, `%LOCALAPPDATA%`, `%PROGRAMDATA%` |
| Managed policy | `/etc/<tool>/managed-settings.json` | `/Library/Application Support/<Tool>/managed-settings.json` or MDM profile | `%PROGRAMDATA%\<Tool>\managed-settings.json` or Windows Registry |
| Keystore | Secret Service / `libsecret` / KWallet; headless fallback = encrypted file (`0600`) | Keychain | Credential Manager (DPAPI) |
| Shell execution | `$SHELL` / `bash` / `zsh` / `sh` | `zsh` / `bash` | PowerShell (`pwsh` / `powershell.exe`), `cmd.exe`; Git Bash/WSL optional |
| Command & arg safety | POSIX exec / argument arrays | POSIX exec / argument arrays | Pass `Command::args(...)`; never interpolate untrusted strings into shell strings; handle `.cmd`/`.bat` quoting/injection rules |
| Process tree termination | Process group (`setpgid`) + `SIGTERM` → `SIGKILL` | Process group + `SIGTERM` → `SIGKILL` | Job Objects / `taskkill /F /T` |
| Signals & console events | `SIGINT`, `SIGTERM`, `SIGHUP`, `SIGWINCH` | `SIGINT`, `SIGTERM`, `SIGHUP`, `SIGWINCH` | `Ctrl+C`, `Ctrl+Break`, console close; no `SIGWINCH` |
| Paths & FS | `/`, case-sensitive | `/`, usually case-insensitive APFS | `\`, drive letters, UNC (`\\server\share`), case-insensitive, long paths (`\\?\`), reserved names (`CON`, `NUL`, `PRN`, `COM1`–`COM9`, `LPT1`–`LPT9`) |
| Symlinks & executables | Standard symlinks + `0755` mode bits | Standard symlinks + `0755` + quarantine xattr | Symlink privileges/Developer Mode, junctions/reparse points, `PATHEXT` |
| Clipboard & opener | `wl-copy` / `xclip` / `xsel`, OSC 52; `xdg-open` | `pbcopy`, OSC 52; `open` | `clip.exe` / PowerShell, OSC 52; safe opener API |
| File locking | `flock` / `fcntl` | `flock` / `fcntl` | `LockFileEx` / exclusive open rules |
| Updating running binary | Unlink/rename in place allowed | Unlink/rename in place allowed | **Cannot overwrite running `.exe**`: stage and swap via next-launch helper |
| Terminal hosts | GNOME Terminal, Konsole, xterm, Kitty, WezTerm, Alacritty, Ghostty, `tmux`, `screen`, `zellij`, SSH | Terminal.app, iTerm2, Ghostty, WezTerm, `tmux`, SSH | Windows Terminal / ConPTY, legacy `conhost.exe`, VS Code terminal, PowerShell 5.1/7, `cmd.exe`, Git Bash, WSL |

### 6.2 Filesystem & path containment rules

All path normalization, symlink resolution (`std::fs::canonicalize`), and boundary checks go through `PathPort` / `platform/paths`. Before reading or writing user-supplied paths, verify containment inside permitted roots after resolving symlinks/reparse points, reject escapes, perform atomic writes (write temp file in destination directory + `persist`/`rename`), enforce `0600`/`0700` permissions on Unix state/config files, and coordinate concurrent processes via file locks.

---

---

> Continues in [`PLAYBOOK_CLI_RUST_PART2.md`](PLAYBOOK_CLI_RUST_PART2.md).
