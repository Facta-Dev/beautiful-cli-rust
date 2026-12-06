# The Rust CLI architecture

Digest of `PLAYBOOK_CLI_RUST.md` §1 (D1–D15), §2.1–§2.3, §3.1–§3.4, §7,
§8, §11 and Appendices A–B, F–G. This is the structural half of the
contract: where a change belongs and what the crate graph looks like.

## Decisions up front (§1)

Record each as an ADR in `docs/adr/` with context, trade-offs and rollback
criteria.

| # | Decision | Enterprise recommendation |
| --- | --- | --- |
| D1 | Language & async runtime | Rust (edition 2024) + `tokio` |
| D2 | TUI framework & backend | `ratatui` + `crossterm` behind a thin `ui_kit` layer; incremental diffs + DEC synchronized output |
| D3 | Packaging & distribution | Native binaries per OS/arch/libc via `cargo-dist`; optional npm wrapper |
| D4 | CLI argument parser | `clap` (derive) + `clap_complete` + `clap_mangen` |
| D5 | SDK & HTTP stack | Generated Rust SDK over `reqwest` (rustls) + `tower` middleware |
| D6 | Output contracts | `text`, `json` (versioned envelope), `stream-json` (NDJSON); schemas in `contracts/` |
| D7 | Authentication | OAuth 2.0 device flow (RFC 8628) headless; Authorization Code + PKCE loopback (RFC 8252) interactive; tokens in the OS keystore |
| D8 | Local persistence & locking | `directories` for OS paths, `serde_json` for state, atomic writes (tempfile + rename), `fs4` for locks; `rusqlite` only when queries need it |
| D9 | Realtime transport | SSE via `reqwest`; WebSocket via `tokio-tungstenite`; polling fallback |
| D10 | Extensibility | Slash commands, skills, hooks, versioned plugins, MCP client — all gated by workspace trust and managed policy |
| D11 | Telemetry & logging | Opt-in, redacted `tracing`; local rotating debug logs always available, redacted |
| D12 | Auto-updater & signing | Ed25519-signed manifest, channels (`stable`/`latest`/`canary`), atomic swap, `myapp update --rollback` |
| D13 | Platform matrix | macOS 13+, Windows 10 1809+, Ubuntu 20.04+, Debian 10+, Alpine 3.19+; x86_64 and aarch64 |
| D14 | Shell execution | Per-OS shell adapters; Git Bash/WSL optional, never required on native Windows |
| D15 | Binary & crate naming | A unique, collision-free binary name verified against crates.io, package managers and `PATH` tools |

### Recommended crate ecosystem

| Concern | Crates |
| --- | --- |
| CLI & completions | `clap`, `clap_complete`, `clap_mangen` |
| Async & concurrency | `tokio`, `tokio-util`, `async-trait`, `futures` |
| TUI & terminal I/O | `ratatui`, `crossterm` |
| Text, width & input | `unicode-width`, `unicode-segmentation`, `ignore` |
| Serialization & schemas | `serde`, `serde_json`, `toml`, `schemars`, `jsonschema` |
| HTTP, TLS & realtime | `reqwest`, `tower`, `tokio-tungstenite`, `bytes` |
| Auth, crypto & keystore | `keyring`, `ed25519-dalek`, `sha2`, `rand`, `url` |
| Paths, FS & locking | `directories`, `tempfile`, `fs4`, `walkdir` |
| Observability & errors | `tracing`, `tracing-subscriber`, `tracing-appender`, `thiserror`, `anyhow` |
| Testing & fuzzing | `wiremock`, `insta`, `portable-pty`, `proptest`, `cargo-fuzz` |

Never roll custom crypto. Keep the update-signing key and the code-signing
key separate.

## Execution modes (§2.1)

| Mode | Trigger | Behavior |
| --- | --- | --- |
| Interactive TUI | Default on a TTY | ratatui session, full keyboard and mouse |
| Print | `-p` / `--print` | One headless run, final text or JSON, no TUI |
| Subcommand | `myapp <resource> <action>` | One operation, human or `--json` output |
| Serve | `myapp serve` | stdio/socket RPC for IDE and agent bridges |

Every mode is a frontend over the same core; no mode has its own logic.

## Command taxonomy (§2.2)

Commands align with backend routes and permissions: `auth`, `config`,
`projects`, `tenants` (`admin`), `usage`, `billing`, `session`, `extensions`
and `update`. Names, verbs and permission namespaces are part of the public
contract.

## Slash commands (§2.3)

Markdown slash commands inside the TUI, registered from one table, each with
a permission gate and an audit-log entry.

## Layers and dependency flow (§3.1)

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

| Layer | Owns | Must not import |
| --- | --- | --- |
| **domain** | Entities, value objects, rules, domain events | `ratatui`, `crossterm`, `tokio`, `reqwest`, `std::fs`, `std::env`, `std::process` |
| **application** | Use cases, port traits, permission evaluator, config resolver, session orchestration, event bus | concrete adapters, rendering, raw OS/HTTP clients |
| **adapters/in** | `clap` handlers, slash handlers, TUI `Model`/`update`/`view`, RPC server, signal listeners | other slices' internals, direct SDK clients |
| **adapters/out** | SDK client, transports, storage, keystore, shell runner, updater, MCP, plugins | UI widgets |
| **platform** | OS-specific implementations behind traits: `paths`, `signals`, `shell`, `process_tree`, `keystore`, `clipboard`, `opener`, `terminal_modes`, `fs_lock`, `console_encoding` | `domain`, `application`, UI views |
| **contracts** | DTOs, error codes, exit codes, `json`/`stream-json` schemas, policy schema, route metadata | adapters, runtime/UI crates |

Enforcement:

- `#[cfg(target_os = ...)]` and OS syscalls live only in `platform/**` (rule
  `os-boundary`).
- `application` depends only on abstractions (port traits), never on
  concrete infrastructure crates.
- A typed event bus publishes engine events (`SessionStarted`,
  `MessageDelta`, `ToolRequested`, `PermissionRequested`, `ToolResult`,
  `Progress`, `Result`, `Error`).
- Layer boundaries are enforced in CI by crate boundaries, `clippy` lints and
  an architecture test suite that checks the dependency graph.

## Ports (§3.2)

The application layer declares the traits; the adapters implement them.

| Port | Responsibility |
| --- | --- |
| `SessionStorePort` | Append, list and purge session events |
| `SecretStorePort` | Get, set and remove secrets (the keystore) |
| `ConfigPort` | Resolve the effective configuration; set a scoped value |
| `ShellPort` | Run a shell command under the platform's rules |
| `TerminalPort` | Capabilities, raw mode, restore, raw writes |
| `OpenerPort` | Open a URL or a path with the OS opener |
| `ClipboardPort` | Write text to the clipboard |
| `PermissionPort` | Decide a tool request against the policy |
| `UpdaterPort` | Check, apply and roll back an update |
| `TelemetryPort` | Emit a redacted event |
| `ClockPort` | The current time, injectable for tests |
| `RealtimePort` | Subscribe to topics |

`ClockPort` and the fake ports exist so the domain and the application are
deterministic under `cargo test`.

## Presentation in the TUI (§3.3)

- **Model** holds screen state, status (`Loading | Ready | Empty | Forbidden
  | NotFound | Offline | Error | PolicyBlocked`), the input buffer,
  autocomplete candidates, modal dialogs, scroll offsets and theme tokens.
  No I/O, no permission side effects.
- **Update** processes `Msg`s (engine events, key/mouse/paste/resize,
  background timers, user actions) and returns state mutations plus explicit
  `Cmd` effects.
- **View** renders the `Model` onto `ratatui::Frame` with `ui_kit` widgets,
  without mutating domain state or embedding authorization logic.
- The `Model` is the single source of truth; transcript entries are derived
  from structured session events with bounded windowing.

## Vertical slices (§3.4)

Slices align with backend domain modules and URL paths: `auth`, `config`,
`projects`, `funnels`, `campaigns`, `tenants` (`admin`), `usage`, `billing`,
`session`, `extensions`, `update`. Each slice holds `domain`, `application`,
`adapters` (`in`, `out`), `contracts`, `model` and `view`. Slices communicate
only through `contracts` and the `shared_kernel` — never sideways.

## Backend integration, SDK, realtime and caching (§7)

- The generated SDK mirrors the backend routes, DTOs, idempotency and the
  error taxonomy, so a slice never hand-rolls a request.
- `tower` middleware carries trace, timeout, retry and the
  auth/tenant/correlation injectors.
- SSE and WebSocket share one state machine: reconnect, deduplicate, and
  resume with `Last-Event-ID`.
- Caching is explicit and bounded; a cache entry has a TTL and an
  invalidation story.

## Configuration, state and enterprise policy (§8, Appendices F–G)

### Precedence (§8.1)

Highest wins:

```text
managed enterprise policy
  > CLI flags
    > environment variables
      > project config
        > user config
          > defaults
```

- Each layer is schema-validated and versioned; a migration is pure and a
  fixture of the previous version exists.
- The resolver reports the **source** of every effective value.
- Managed policy (MDM/GPO, `/etc/<tool>/managed-settings.json`,
  `/Library/Application Support/<Tool>/managed-settings.json`,
  `%PROGRAMDATA%\<Tool>\managed-settings.json` or the Windows registry)
  wins over everything the user controls.
- A managed `deny` rule overrides a permissive local setting.
- Workspace trust gates whether repo-provided config, hooks or plugins are
  honored at all.

The managed lock resolver (Appendix F) makes that precedence explicit: every
effective setting carries its value, its `LayerSource` and a
`locked_by_policy` flag, so the UI can show "managed by your organization"
and refuse the local override instead of silently losing it.

```rust
pub enum LayerSource {
    Default, User, Project, ProjectLocal, Env, CliFlag, ManagedPolicy,
}

pub struct EffectiveSetting {
    pub value: Value,
    pub source: LayerSource,
    pub locked_by_policy: bool,
}
```

The layers are applied in ascending order and the managed policy is applied
last, overwriting the user-controlled entries.

### State lifecycle (§8.2)

- State lives under the OS state directory (`directories`), not in the
  project directory.
- Writes are atomic: temp file in the destination directory, then rename.
- Concurrent invocations are safe: `fs4` file locks, with stale-lock
  recovery.
- `purge` removes local state for a project; the retention window is
  documented.

## Performance and resource budgets (§11)

| Metric | Budget (calibrate on target hardware) |
| --- | --- |
| `--version` / `--help` | ≤ 20–50 ms on the compiled binary |
| Cold start to the first ratatui frame | ≤ 100–150 ms |
| Overhead to the first streamed token/line | ≤ 10–20 ms (excluding network RTT) |
| Keypress to rendered echo | ≤ 10–16 ms |
| Streaming redraw cadence | ≤ 30–60 fps |
| Idle CPU | ≈ 0% |
| Idle RSS | ~20–40 MB baseline; no unbounded growth over a long session |
| Large streams | Streamed with backpressure; no unbounded buffering |
| Binary size | Tracked per release (`strip`, LTO, feature pruning); CI fails on regression |

## The fast path and the mode router (Appendix B)

```text
main()
 ├─ --version / --help          → print and exit, before any heavy init
 └─ parse (clap)
      ├─ -p / --print            → print mode
      ├─ serve                   → RPC server
      ├─ <subcommand>            → subcommand mode
      └─ default on a TTY        → interactive TUI
```

- The fast path must not construct the SDK, the keystore or the TUI.
- The mode router decides before any adapter is built.
- Lazy-load the heavy commands; the TUI and the SDK are not on the fast path.
