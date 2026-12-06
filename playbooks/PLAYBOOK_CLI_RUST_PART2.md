---
id: CLI_RUST_PART2
version: 1.0.0
status: active
last_reviewed: 2026-12-05
review_cadence_days: 60
owner: client-platform
depends_on: [CLI_RUST]
---

# PLAYBOOK_CLI_RUST_PART2.md — PLAYBOOK_CLI_RUST.md — Cross-platform enterprise terminal CLI/TUI playbook in Rust (Linux · macOS · Windows) (part 2)

> Part 2 of 3. Main entry: [`PLAYBOOK_CLI_RUST.md`](PLAYBOOK_CLI_RUST.md). Covers: 7. Backend integration, SDK, realtime & caching … Appendix C — Stream-JSON event envelope (v1).

## 7. Backend integration, SDK, realtime & caching

### 7.1 Generated SDK & transport middleware

The generated Rust SDK mirrors backend endpoints, DTOs, and error codes, wrapped with middleware for:

* **Auth & tenant headers**: single-flight token refresh (`Authorization: Bearer …`) and validated `X-Tenant-Id`.
* **Observability & idempotency**: `X-Correlation-Id` per operation/turn, `X-Client: cli/<version> (<os>; <arch>; rust)`, and `Idempotency-Key` on mutations.
* **Retries, timeouts & cancellation**: exponential backoff with jitter on transient network faults, `429` (honoring `Retry-After`), and `5xx` for idempotent requests; explicit request timeouts; `CancellationToken` cancellation on `Ctrl+C`; proxy and custom CA bundle support with TLS verification enabled.
* **Error taxonomy → exit codes**: map typed API/transport errors (`Unauthenticated` → `3`, `Forbidden` → `4`, `NotFound` → `5`, `Conflict` → `6`, `Validation` → `7`, `RateLimited` → `8`, `Network` → `9`, `Server` → `10`, `UpgradeRequired` → `11`) consistently across subcommands, print mode, and TUI.
* **Streaming & async jobs**: stream paginated `--all` responses with bounded memory and hard caps; handle `io::ErrorKind::BrokenPipe` cleanly when piped to `head`; support `--wait` polling/realtime watching on `202 Accepted` operations with `--timeout` and `--cancel-on-interrupt`.

### 7.2 Auth flows, realtime & caching

* **Device Authorization Grant (RFC 8628)** for SSH, containers, and browserless environments; **Authorization Code + PKCE with `127.0.0.1` loopback (RFC 8252)** for interactive local login; scoped API tokens (`MYAPP_TOKEN` / `--token-file`) or CI OIDC for automation; enterprise SSO issuer/client settings from managed policy.
* Store tokens in the **OS keystore** (`SecretStorePort`); require explicit opt-in for an encrypted fallback file with `0600`/restricted ACLs when no keystore exists, and warn in `myapp doctor`.
* Reuse the shared realtime state machine (`PLAYBOOK_DESKTOP_QT_PART2.md` §8) for `events tail`, `runs watch`, and live `--wait` (SSE, WebSocket, polling fallback, snapshot + stream, deduplication, `Last-Event-ID` resume, jittered backoff, bounded buffers, auth header rather than URL query params).
* Offer an optional TTL read cache (`--no-cache`, `myapp cache clear`) that never caches secrets, while keeping mutations explicit rather than queued in a default offline outbox.

---

## 8. Configuration, state & enterprise policy

### 8.1 Precedence & workspace trust

```text
managed policy (OS-level; locks keys)  >  CLI flags  >  environment  >  project local (.myapp/settings.local.json)
   >  project (.myapp/settings.json)  >  user (config dir)  >  defaults

```

* Validate configuration against a versioned schema (`serde` + `schemars` / custom checks) with migrations, and expose `myapp config list|get|set|unset|path|edit` showing which layer supplied each value and whether it is locked.
* **Never store secrets in config files**; keep credentials in the OS keystore or environment variables.
* **Project settings are untrusted until trusted**: hooks, plugins, MCP servers, custom slash commands, and project shell settings require explicit **workspace trust** (keyed by canonical path/hash). In `-p` / headless mode, do not silently trust arbitrary repositories without `--trust-workspace` or an approved policy.
* Scoped assistant instructions (`MYAPP.md`, `.myapp/rules/*.md`) follow `PLAYBOOK_CLAUDE_CODE.md`: concise, versioned, and scoped to relevant directories/tasks.

### 8.2 State lifecycle & multi-instance safety

| Artifact | Location | Retention & Safety |
| --- | --- | --- |
| Session transcripts (JSONL, append-only) | state dir | Configurable retention (default ~30 days); `--no-session-persistence`; document plaintext-at-rest behavior unless encryption is enabled |
| Diagnostic logs | state/log dir | Size-rotated (`tracing-appender`), bounded disk usage, secret-redacted |
| Read cache | cache dir | TTL + LRU eviction; safe to delete (`myapp cache clear`) |
| Update staging | data dir | Cleaned after apply or rollback retention window |
| Lock & PID files | runtime dir | Exclusive/shared locks (`fs4` / `fd-lock`) + stale-process cleanup for safe concurrent CLI runs |

Provide `myapp purge` and `myapp project purge` to clean local data safely.

### 8.3 Managed enterprise settings

Support enterprise policy keys (`apiBaseUrl` allowlists, `idp` `issuer`/`clientId`, `updates` `disabled`/`channel`/`pinnedVersion`/`mirrorUrl`/`window`, `telemetry` `off|errors|full`, `allowedPlugins`, `allowedMcpServers`/`deniedMcpServers`, immutable `permissions.deny` rules, `disableBypassPermissionsMode`, `allowManagedHooksOnly`, `proxy`, `caBundle`, `killSwitch`, `featureFlags`, `retentionDays`, `supportContact`) delivered via OS policy files (`/etc`, `/Library/Application Support`, `%PROGRAMDATA%`), Windows Registry, or macOS configuration profiles, and surfaced in `myapp status` and `myapp doctor`. Managed policy always overrides lower layers on governed keys.

---

## 9. Extensibility and agentic capabilities (optional slice)

When building an interactive/headless assistant or agent workflow in the `session` slice using the same hexagonal ports:

| Component | Engineering Design |
| --- | --- |
| **Model port** | `ModelPort` streaming text deltas, tool call requests, and usage metrics behind provider adapters; supports `CancellationToken`, retries, and `--max-turns` / `--max-budget` caps |
| **Tool registry** | Typed tools (`serde` + JSON Schema) classified as read-only or mutating, declaring required permissions, path/command validators, and output size limits; treat all tool outputs as **untrusted data** |
| **Permission engine** | Modes (`default`, `accept_edits`, `plan`, `bypass` gated by policy) and pattern rules (`Shell(git status *)`, `Read(./.env)`); explicit `deny` wins; managed policy rules are immutable; log every decision |
| **OS sandbox (optional)** | OS containment adapters (macOS Seatbelt, Linux `bubblewrap`/`seccomp`/`Landlock`, Windows Job Objects/AppContainer or WSL) **(verify per OS)** restricting filesystem/network access for shell tools; pair policy rules with OS containment |
| **Sessions & context** | Append-only JSONL event log, `--continue`, `--resume <id|name>`, session naming/forking, token accounting, `/compact` compaction, on-demand scoped instruction files, `@` file mentions, ignore rules |
| **Skills & hooks** | `SKILL.md` skill bundles and lifecycle hooks (`SessionStart`, `PreToolUse`, `PostToolUse`, `Stop`, `SessionEnd`) with JSON stdin/stdout contracts, exit-code semantics, optional fail-closed policy hooks, and workspace trust |
| **Plugins & MCP client** | Versioned plugin packages from trusted/allowlisted sources + `stdio`/HTTP/SSE MCP servers with per-server keystore credentials, server-prefixed tool names, timeouts, output caps, and managed allow/deny lists |
| **Background tasks & RPC** | Track long-running commands/agents in `/tasks` with log viewing and cancellation; stream identical engine events over `stream-json` and `serve` |

Guard against prompt injection embedded in files, repositories, tool responses, or MCP outputs: untrusted content must never escalate permissions, alter workspace trust, or modify security configuration.

---

## 10. Security

### 10.1 CLI threat model & controls

| Threat Vector | Concrete Controls |
| --- | --- |
| **Untrusted repository execution** | Workspace trust prompt before running repo hooks, plugins, MCP servers, custom commands, or shell settings; managed allowlists |
| **Terminal escape injection** | Sanitize all untrusted strings (LLM output, server text, filenames, file contents, git output) before rendering: strip C0/C1 control characters and ESC-prefixed sequences (`CSI`, `OSC`, `DCS`, `APC`, `PM`, `SOS`); re-emit styling/links only via trusted renderer helpers; keep OSC 52 write-only and size-capped; validate OSC 8 URLs |
| **Command injection** | Pass argument arrays (`Command::args(...)`) rather than interpolating untrusted strings into shell commands; use per-shell quoting adapters; handle `.cmd`/`.bat` argument rules on Windows |
| **Path traversal & symlink escape** | Canonicalize paths and enforce root containment checks before file reads/writes; handle Windows junctions, drive letters, and UNC paths safely |
| **Credential & secret leakage** | Redaction filters on logs, crash reports, and telemetry; never pass secrets on CLI flags/argv; pass scrubbed environment allowlists to child processes; store tokens in OS keystore |
| **Supply-chain compromise** | Committed `Cargo.lock` + `--locked` builds, `cargo-deny` / advisory auditing, SBOM + provenance attestations, hermetic CI pipelines, minimal crate dependencies |
| **Update & installer tampering** | Ed25519-signed update manifests + signed release artifacts + SHA-256 verification + monotonic version enforcement + separate signing keys + HTTPS/checksum-verified installers |
| **Local IPC & network abuse** | Restrict local RPC sockets/pipes to the current user with authenticated/validated frames; enforce TLS certificate verification, proxy/CA support, and no insecure-by-default flags |

### 10.2 Rust memory safety, privacy & compliance

* Enforce `#![forbid(unsafe_code)]` across `domain`, `application`, and `contracts`; isolate any required `unsafe` in `platform/` or low-level FFI modules with documented `// SAFETY:` invariants and targeted review.
* Enforce strict input size bounds and schema validation on API payloads, SSE/NDJSON streams, config files, plugin manifests, and MCP frames to prevent DoS or malformed-input panics.
* Keep telemetry opt-in, strip raw prompts/file contents/sensitive paths by default, document plaintext-at-rest session/log storage unless encryption is enabled, support `purge` workflows, and map controls to `PLAYBOOK_SECURITY.md` and `PLAYBOOK_AUDIT.md` (including EU CRA disclosure/SBOM/support-lifecycle obligations where applicable **(verify with counsel)**).

---

## 11. Performance and resource budgets

| Metric | Target Budget (calibrate on target hardware) |
| --- | --- |
| `--version` / `--help` | ≤ 20–50 ms on compiled binary |
| Cold start to first interactive `ratatui` frame | ≤ 100–150 ms |
| Client overhead to first streamed token/line | ≤ 10–20 ms (excluding network/model RTT) |
| Keypress to rendered echo | ≤ 10–16 ms |
| Streaming redraw cadence | Bounded at ≤ 30–60 fps using `ratatui` diff rendering + delta coalescing |
| Idle CPU | ≈ 0% (no busy loops or unthrottled timers when idle) |
| Idle & sustained RSS memory | Low idle footprint (e.g., ~20–40 MB baseline depending on enabled features); no unbounded growth across multi-hour sessions via transcript windowing |
| Large streams / piped input | Stream with backpressure; handle large piped inputs without buffering unbounded data in memory |
| Binary size | Track per release (`strip`, LTO/codegen settings, feature pruning); fail CI on regressions past budget |

---

## 12. Enterprise deployment: Linux, macOS & Windows

### 12.1 Distribution channels & artifacts

Ship per-target release artifacts across:

* **Linux**: `x86_64-unknown-linux-gnu`, `x86_64-unknown-linux-musl`, `aarch64-unknown-linux-gnu`, `aarch64-unknown-linux-musl` via `apt` / `dnf` repositories (`.deb` / `.rpm`), tarballs, Alpine/container images, and package managers.
* **macOS**: `x86_64-apple-darwin` and `aarch64-apple-darwin` (or universal binary) via Homebrew formula/cask, `.pkg` / `.dmg` installers, and archives.
* **Windows**: `x86_64-pc-windows-msvc` and `aarch64-pc-windows-msvc` via WinGet, Scoop, Chocolatey, signed `.msi` installers, and `.zip` archives.
* **Cross-channel helpers**: HTTPS install scripts (`curl -fsSL … | sh`, PowerShell `irm … | iex`) with published checksums/signatures, non-root user install paths, no silent shell profile edits, and an optional `npm` wrapper using `optionalDependencies` per OS/arch/libc.

### 12.2 OS signing, notarization & self-update lifecycle

* **Windows**: sign binaries and `.msi` installers with **Authenticode** (HSM/cloud KMS key + RFC 3161 timestamping); plan SmartScreen reputation/enterprise cert rollout; because Windows locks running `.exe` files, stage new binaries in a staging directory and swap on next launch or via an out-of-process updater helper.
* **macOS**: sign with **Apple Developer ID**, enable hardened runtime, notarize with Apple, and use `.pkg`/`.dmg` when stapled notarization tickets are required (**verify current Apple notarization/stapling behavior**); verify both `aarch64` and `x86_64` binaries on clean macOS runners.
* **Linux**: sign `apt`/`dnf` repository metadata with GPG and sign release archives + `SHA256SUMS` with `cosign` or `minisign`; generate CycloneDX/SPDX SBOMs and SLSA provenance in a dedicated, isolated CI release job.
* **Self-update (`myapp update`)**: fetch an Ed25519-signed manifest (`stable`, `latest`, `canary`), verify signature, SHA-256 hash, target OS/arch/libc, minimum supported version, and monotonic version (rejecting downgrades), apply atomically with rollback support (`myapp update --rollback`), and honor enterprise `updates.disabled`, `pinnedVersion`, `mirrorUrl`, and rollout windows.

---

## 13. Observability, diagnostics & testing strategy

### 13.1 Diagnostics & telemetry (`doctor`, `bug-report`, `tracing`)

* `myapp doctor` (supporting `--json` and non-zero exit on failures) checks binary version/channel, install path and `PATH` shadowing, authentication state, API reachability (proxy/TLS/CA), config layer precedence/validity, terminal capabilities, detected shell, filesystem permissions, disk space, update status, and plugin/MCP health.
* `--debug [categories]` (`api`, `mcp`, `render`, `permissions`, `updater`) writes secret-redacted structured logs via `tracing` + `tracing-appender` to a rotating log file without polluting `stdout`.
* `myapp bug-report` packages a user-approved diagnostics bundle (version, OS, terminal caps, redacted effective config, recent logs, correlation IDs) without leaking secrets.

### 13.2 Multi-layer test pyramid (`unit`, `integration`, `contract`, `e2e`, `perf`, `security`)

Follow `PLAYBOOK_TESTS.md` across every slice and platform test suite:

* **Unit & TUI state tests (`cargo test`)**: test domain rules, use cases, permission decisions, config precedence, and `Model`/`update` transitions against fake ports and `ratatui::backend::TestBackend`.
* **Integration & SDK tests (`wiremock` + OS runners)**: test generated SDK client headers/retries/error mapping, SSE/WebSocket reconnect & deduplication, OS keystore/file-lock/shell adapters, and managed policy resolution.
* **Contract & golden tests (`insta` / schema assertions)**: verify CLI subcommands match backend routes and permissions, verify exit code mappings, validate `json` and `stream-json` schemas, and snapshot `--help`, tables, JSON, and `--accessible` outputs.
* **PTY E2E & cross-OS/terminal matrix**: drive compiled binaries in real pseudo-terminals (`portable-pty` / ConPTY) across Linux (`gnu` + `musl`/Alpine), macOS (`x86_64` + `aarch64`), and Windows (`x86_64` + `aarch64`) across Windows Terminal, `conhost.exe`, PowerShell, `cmd.exe`, Terminal.app, iTerm2, Kitty/WezTerm/Alacritty, `tmux`/`zellij`, SSH, and non-TTY CI.
* **Security, fuzzing & performance**: run escape-injection, path-traversal, command-injection, secrets-in-logs, update-tamper/downgrade, and workspace-trust tests alongside `proptest` / `cargo-fuzz` and startup/frame/RSS/pipe benchmarks.

---

## 14. Patterns & anti-patterns (review checklist)

### Enterprise Patterns to Adopt

* **Headless core + thin adapters**: keep use cases and event emission in `application` so TUI, `-p`, subcommands, and `serve` share identical behavior.
* **Command generation from contracts**: derive resource subcommands and schemas from route tables/OpenAPI/JSON Schema rather than hand-coding divergent definitions.
* **Sanitize-then-render**: strip untrusted control/escape sequences before text formatting, then apply trusted styles/links and display widths (`unicode-width`) deliberately.
* **Atomic state & safe concurrency**: write config/session files via temp file + rename and guard concurrent CLI runs with file locks and stale-lock recovery.
* **Explicit trust & fail-closed policy**: require workspace trust before running repo-defined hooks/plugins/MCP/commands, and let managed `deny` rules override permissive settings.
* **Clean-machine release verification**: test signed/notarized artifacts on clean VMs/containers across all target OSes, architectures, and shells before full rollout.

### Anti-Patterns to Reject in Code Review

* Placing business logic, API calls, or permission checks inside `ratatui` views or `clap` argument handlers.
* Writing spinners, ANSI escapes, or status chrome to `stdout` when piped or in `json`/`stream-json` mode.
* Prompting interactively when `stdin`/`stdout` is not a TTY or `--no-input` is set.
* Passing raw untrusted strings to the terminal or interpolating untrusted values into shell strings (or ignoring `.cmd`/`.bat` quoting on Windows).
* Leaving terminal raw mode, alternate screen, mouse capture, bracketed paste, or kitty keys active after an error, panic, or signal.
* Scattering `#[cfg(target_os = ...)]` or OS API calls across `domain` and `application`, or assuming Git Bash/WSL exists on native Windows.
* Hard-coding terminal features without capability negotiation, triggering full unthrottled redraws on every token, or trapping users in alternate-screen views without scrollback support.
* Storing tokens/secrets in config files, CLI arguments, or unredacted logs; accepting unsigned or downgrade updates; or overwriting a running Windows `.exe` in place.
* Running heavy startup initialization before `--version`/`--help` or enabling unredacted telemetry by default.

---

## 15. Operational checklists & governance

### 15.1 Command & release checklists

* **Command DoD**: spec covers flags/args/schemas/exit codes/route+permission/TTY vs pipe/OS notes/test levels; logic lives in use cases; `--json`/`stream-json` and golden tests pass; errors map to exit codes `0–143` with `requiredPermission` and `correlationId`; non-TTY never prompts; `--yes`/`--dry-run` guarded; output sanitized and width-checked; `NO_COLOR` and `--accessible` verified; three-OS CI passes; `--help`/completions/docs updated; startup and memory budgets met.
* **Release & architecture readiness**: `--locked` builds pass for every target; checksums, SBOM, and provenance generated; unit, `TestBackend`, SDK integration, contract, golden, PTY E2E, security, and perf suites green; Authenticode/Developer ID + notarization/GPG signing verified on clean machines; signed update manifest + rollback tested; staged rollout (`canary` → `latest` → `stable`) and kill switch ready; `CODEOWNERS`, ADRs, `docs/support-matrix.md`, runbooks, and release KPIs (`crash-free sessions`, startup p50/p95, update success rate, exit-code error rates) active.

---

## Appendix A — Complete workspace directory structure

```text
.
├── Cargo.toml                                # Cargo workspace root
├── Cargo.lock                                # Locked dependency graph (committed)
├── rust-toolchain.toml                       # Pinned Rust channel, components & targets
├── clippy.toml                               # Workspace Clippy configuration
├── deny.toml                                 # cargo-deny config (advisories, licenses, bans, sources)
├── docs/
│   ├── adr/                                  # Architecture Decision Records (ADR-0001..ADR-0015+)
│   ├── support-matrix.md                     # Supported OSes, arches, libc, shells, terminals
│   ├── admin-guide.md                        # Managed policy, MDM/Registry, mirrors, air-gapped setup
│   ├── permissions-register.md               # Command-to-route & permission mapping register
│   └── runbooks/                             # Rollback, key rotation, outage, terminal recovery, AV/notarization
├── contracts/
│   ├── v1/
│   │   ├── stream-json.schema.json           # Versioned NDJSON event contract
│   │   ├── json-envelope.schema.json         # Standard --json / output-format json envelope
│   │   ├── policy.schema.json                # Managed & layered settings schema
│   │   ├── route-table.json                  # Backend route & permission metadata used for CLI generation
│   │   └── error-codes.json                  # Error taxonomy & exit code mapping contract
│   └── golden/                               # Shared contract & golden test fixtures
├── crates/
│   ├── cli/                                  # Main CLI binary crate (`myapp`)
│   │   ├── Cargo.toml
│   │   ├── build.rs                          # Build-time metadata / optional generated manifests
│   │   └── src/
│   │       ├── main.rs                       # Fast path (--version/--help) + top-level error/exit mapping
│   │       ├── app/
│   │       │   ├── mod.rs                    # Mode router (interactive | print | subcommand | serve | mcp)
│   │       │   ├── container.rs              # Dependency injection / port wiring per mode & OS
│   │       │   └── lifecycle.rs              # Signals, CancellationToken, TerminalGuard, panic hook
│   │       ├── shared_kernel/                # Result/error types, IDs, clock helpers, common newtypes
│   │       ├── contracts/                    # Rust types & schema validators mirroring /contracts
│   │       ├── platform/
│   │       │   ├── mod.rs                    # Platform traits + cfg dispatch
│   │       │   ├── linux/                    # XDG, /etc policy, Secret Service/keychain fallback, process groups, signals
│   │       │   ├── macos/                    # Library dirs, MDM/policy, Keychain, process groups, signals, quarantine/open
│   │       │   └── windows/                  # Known folders, Registry/ProgramData policy, DPAPI, Job Objects, ConPTY/console
│   │       ├── infrastructure/
│   │       │   ├── sdk/                      # Generated SDK adapter + tower middleware (auth, tenant, retry, idempotency)
│   │       │   ├── realtime/                 # SSE parser, WebSocket client, polling fallback, reconnect state machine
│   │       │   ├── storage/                  # JSONL session store, TTL cache, atomic FS writer, file lock manager
│   │       │   ├── config/                   # Layered config loader, schema migration, workspace trust store, policy reader
│   │       │   ├── auth/                     # OAuth 2.0 device code (RFC 8628), PKCE loopback (RFC 8252), token refresh
│   │       │   ├── telemetry/                # tracing setup, secret redactor, rotating log file, opt-in OTLP exporter
│   │       │   ├── updater/                  # Ed25519 manifest verifier, SHA-256 checker, staged downloader, swap/rollback
│   │       │   ├── mcp/                      # MCP client (stdio/HTTP/SSE) + optional MCP server adapter
│   │       │   ├── plugins/                  # Skill loader, hook runner, plugin verifier & lifecycle manager
│   │       │   ├── sandbox/                  # Optional OS sandbox adapters (Seatbelt / bwrap / Job Objects)
│   │       │   └── terminal/                 # Capability probe, DEC 2026 / kitty / OSC helpers, output sanitizer
│   │       ├── features/
│   │       │   ├── auth/                     # domain/ application/ adapters/{in,out}/ contracts/ model/ view/
│   │       │   ├── config/
│   │       │   ├── projects/
│   │       │   ├── funnels/
│   │       │   ├── campaigns/
│   │       │   ├── tenants/
│   │       │   ├── usage/
│   │       │   ├── billing/
│   │       │   ├── session/                  # Agent/conversation loop, tool registry, permission engine, context/compaction
│   │       │   ├── extensions/               # Slash commands, skills, hooks, plugins, MCP management
│   │       │   └── update/                   # Self-update, channel pinning, doctor & bug-report workflows
│   │       └── ui_kit/                       # ratatui widgets, theme tokens, incremental markdown, diffs, tables, modals
│   ├── sdk/                                  # Generated client crate mirroring backend API & OpenAPI routes
│   ├── core/                                 # Shared cross-client domain/application types where applicable
│   └── contracts_gen/                        # Codegen/validation helper for route-table & JSON Schema parity
├── packaging/
│   ├── installer/                            # install.sh & install.ps1 scripts + checksum verification docs
│   ├── npm/                                  # Optional npm wrapper + per-platform optional packages
│   ├── homebrew/                             # Formula / cask templates & generator scripts
│   ├── winget/                               # WinGet manifests
│   ├── scoop/                                # Scoop bucket manifests
│   ├── chocolatey/                           # Chocolatey packaging files
│   ├── deb/                                  # Debian package metadata & apt repo scripts
│   ├── rpm/                                  # RPM spec & dnf repo scripts
│   ├── msi/                                  # WiX / MSI installer definitions
│   ├── pkg/                                  # macOS component/product pkg & notarization scripts
│   └── docker/                               # Minimal runtime & CI containerfiles (glibc, musl/Alpine, non-root)
├── scripts/
│   ├── smoke-target.sh                       # Post-build smoke checks per target triple
│   ├── check-architecture.sh                 # Enforces layer & platform isolation rules
│   └── sign-and-notarize.sh                  # Isolated release signing & notarization helper
├── .github/
│   └── workflows/
│       ├── ci.yml                            # Pre-commit/PR/main three-OS build, lint, unit, contract, PTY smoke
│       ├── nightly.yml                       # Full terminal matrix, perf benchmarks, memory soak, fuzzing, installers
│       └── release.yml                       # Multi-target release, signing, notarization, SBOM, staged rollout
└── tests/
    ├── _platform/
    │   ├── architecture/                     # Layer dependency & no-OS-leakage tests
    │   ├── terminal-matrix/                  # Capability & rendering tests across terminal modes/emulators
    │   ├── installer/                        # Clean-machine install, upgrade, rollback & uninstall tests
    │   ├── updater/                          # Manifest signature, hash, downgrade & staged swap tests
    │   ├── policy/                           # Managed policy precedence, locked keys & kill-switch tests
    │   ├── realtime/                         # SSE/WS reconnect, resume, dedup & backpressure tests
    │   └── security/                         # Escape injection, path traversal, shell quoting, redaction & fuzz targets
    └── <slice>/
        └── cli/
            ├── unit/                         # Domain, use case, permission engine & config resolver tests
            ├── integration/                  # SDK + wiremock, storage/locking, keystore & shell adapter tests
            ├── contract/                     # Route-table parity, exit codes, json & stream-json schema tests
            ├── e2e/                          # PTY session tests (portable-pty / ConPTY) for TUI & headless flows
            ├── perf/                         # Startup, first-frame, render throughput & memory soak benchmarks
            └── security/                     # Slice-specific authz, workspace-trust & input-validation tests

```

## Appendix B — Fast-path entrypoint & mode router (`main.rs` + `app/mod.rs`)

```rust
// crates/cli/src/main.rs
use std::process::ExitCode;

const VERSION: &str = env!("CARGO_PKG_VERSION");

fn main() -> ExitCode {
    let args: Vec<String> = std::env::args().skip(1).collect();

    if matches!(args.first().map(String::as_str), Some("--version") | Some("-V")) {
        println!("{VERSION}");
        return ExitCode::SUCCESS;
    }

    match crate::app::dispatch(args) {
        Ok(code) => ExitCode::from(code),
        Err(err) => {
            eprintln!("error: {err}");
            ExitCode::from(1)
        }
    }
}

```

```rust
// crates/cli/src/app/mod.rs
use clap::{Parser, Subcommand};
use std::io::IsTerminal;

#[derive(Debug, Parser)]
#[command(name = "myapp", version, about = "Enterprise CLI & TUI", disable_version_flag = true)]
pub struct CliArgs {
    #[arg(short = 'p', long = "print")]
    pub print: bool,

    #[arg(long = "output-format", default_value = "text")]
    pub output_format: String,

    #[arg(long = "profile")]
    pub profile: Option<String>,

    #[arg(long = "tenant")]
    pub tenant: Option<String>,

    #[arg(long = "yes", short = 'y')]
    pub yes: bool,

    #[arg(long = "no-input")]
    pub no_input: bool,

    #[command(subcommand)]
    pub command: Option<Command>,
}

#[derive(Debug, Subcommand)]
pub enum Command {
    Serve,
    Doctor,
    Funnels {
        #[command(subcommand)]
        action: ResourceAction,
    },
}

#[derive(Debug, Subcommand)]
pub enum ResourceAction {
    List,
    Get { id: String },
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum ExecutionMode {
    InteractiveTui,
    PrintHeadless,
    Subcommand,
    ServeRpc,
}

pub fn select_mode(args: &CliArgs, stdin_is_tty: bool, stdout_is_tty: bool) -> ExecutionMode {
    match args.command {
        Some(Command::Serve) => ExecutionMode::ServeRpc,
        Some(_) => ExecutionMode::Subcommand,
        None if args.print || !stdin_is_tty || !stdout_is_tty => ExecutionMode::PrintHeadless,
        None => ExecutionMode::InteractiveTui,
    }
}

pub fn dispatch(raw_args: Vec<String>) -> Result<u8, Box<dyn std::error::Error>> {
    let mut argv = Vec::with_capacity(raw_args.len() + 1);
    argv.push("myapp".to_string());
    argv.extend(raw_args);

    let parsed = match CliArgs::try_parse_from(argv) {
        Ok(cli) => cli,
        Err(err) => {
            let is_help_or_version = matches!(
                err.kind(),
                clap::error::ErrorKind::DisplayHelp | clap::error::ErrorKind::DisplayVersion
            );
            let _ = err.print();
            return Ok(if is_help_or_version { 0 } else { 2 });
        }
    };

    let mode = select_mode(
        &parsed,
        std::io::stdin().is_terminal(),
        std::io::stdout().is_terminal(),
    );

    match mode {
        ExecutionMode::InteractiveTui => run_with_tokio(async { Ok(0) }),
        ExecutionMode::PrintHeadless => run_with_tokio(async { Ok(0) }),
        ExecutionMode::Subcommand => run_with_tokio(async { Ok(0) }),
        ExecutionMode::ServeRpc => run_with_tokio(async { Ok(0) }),
    }
}

fn run_with_tokio<F>(fut: F) -> Result<u8, Box<dyn std::error::Error>>
where
    F: std::future::Future<Output = Result<u8, Box<dyn std::error::Error>>>,
{
    let rt = tokio::runtime::Builder::new_multi_thread()
        .enable_all()
        .build()?;
    rt.block_on(fut)
}

```

## Appendix C — Stream-JSON event envelope (v1)

```json
{"v":1,"type":"session.started","ts":"2026-12-05T13:00:00Z","sessionId":"s_01","correlationId":"c_01","payload":{"cwd":"/work/app","version":"1.2.0","mode":"print"}}
{"v":1,"type":"message.delta","sessionId":"s_01","payload":{"role":"assistant","text":"Checking configuration…"}}
{"v":1,"type":"tool.requested","sessionId":"s_01","payload":{"id":"t_1","tool":"Read","input":{"path":"Cargo.toml"}}}
{"v":1,"type":"permission.requested","sessionId":"s_01","payload":{"id":"p_1","tool":"Shell","summary":"git status","options":["allow_once","allow_always","deny"]}}
{"v":1,"type":"tool.result","sessionId":"s_01","payload":{"id":"t_1","ok":true,"truncated":false}}
{"v":1,"type":"progress","sessionId":"s_01","payload":{"phase":"running","percent":50}}
{"v":1,"type":"result","sessionId":"s_01","payload":{"ok":true,"exitCode":0,"usage":{"turns":1}}}
{"v":1,"type":"error","sessionId":"s_01","payload":{"code":"FORBIDDEN","message":"Insufficient permission","requiredPermission":"funnels.leads.read","correlationId":"c_01"}}

```


---

> Continues in [`PLAYBOOK_CLI_RUST_PART3.md`](PLAYBOOK_CLI_RUST_PART3.md).
