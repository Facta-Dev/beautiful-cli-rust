---
id: CLI_RUST_PART3
version: 1.0.0
status: active
last_reviewed: 2026-12-05
review_cadence_days: 60
owner: client-platform
depends_on: [CLI_RUST]
---

# PLAYBOOK_CLI_RUST_PART3.md — PLAYBOOK_CLI_RUST.md — Cross-platform enterprise terminal CLI/TUI playbook in Rust (Linux · macOS · Windows) (part 3)

> Part 3 of 3. Main entry: [`PLAYBOOK_CLI_RUST.md`](PLAYBOOK_CLI_RUST.md). Covers: Appendix D — Terminal output sanitizer … Appendix J — Default keybindings & enterprise overrides.

## Appendix D — Terminal output sanitizer

```rust
pub fn sanitize_terminal_text(input: &str) -> String {
    let mut out = String::with_capacity(input.len());
    let mut chars = input.chars().peekable();

    while let Some(c) = chars.next() {
        if c == '\x1b' {
            match chars.peek().copied() {
                Some('[') => {
                    chars.next();
                    for ch in chars.by_ref() {
                        if ('@'..='~').contains(&ch) {
                            break;
                        }
                    }
                }
                Some(']') => {
                    chars.next();
                    while let Some(ch) = chars.next() {
                        if ch == '\x07' {
                            break;
                        }
                        if ch == '\x1b' && chars.peek().copied() == Some('\\') {
                            chars.next();
                            break;
                        }
                    }
                }
                Some('P' | 'X' | '^' | '_') => {
                    chars.next();
                    while let Some(ch) = chars.next() {
                        if ch == '\x1b' && chars.peek().copied() == Some('\\') {
                            chars.next();
                            break;
                        }
                    }
                }
                Some(_) => {
                    chars.next();
                }
                None => {}
            }
            continue;
        }

        if c == '\n' || c == '\t' {
            out.push(c);
        } else if (c as u32) < 0x20 || (0x7f..=0x9f).contains(&(c as u32)) {
            continue;
        } else {
            out.push(c);
        }
    }

    out
}

```

## Appendix E — OAuth 2.0 device authorization flow (RFC 8628)

```rust
use async_trait::async_trait;
use std::time::Duration;

#[derive(Debug, Clone)]
pub struct DeviceChallenge {
    pub verification_uri: String,
    pub user_code: String,
    pub device_code: String,
    pub interval_secs: u64,
    pub expires_in_secs: u64,
}

#[derive(Debug, Clone)]
pub enum DeviceTokenPoll<T> {
    Authorized(T),
    Pending,
    SlowDown,
    Denied(String),
}

#[async_trait]
pub trait OAuthDevicePort: Send + Sync {
    async fn request_device_code(&self, scope: &str) -> Result<DeviceChallenge, String>;
    async fn poll_device_token(&self, device_code: &str) -> Result<DeviceTokenPoll<String>, String>;
}

pub trait PromptUiPort: Send + Sync {
    fn show_instructions(&self, verification_uri: &str, user_code: &str);
}

pub trait MonotonicClockPort: Send + Sync {
    fn now_millis(&self) -> u64;
}

pub async fn run_device_login<A, U, C>(
    auth: &A,
    ui: &U,
    clock: &C,
) -> Result<String, String>
where
    A: OAuthDevicePort + ?Sized,
    U: PromptUiPort + ?Sized,
    C: MonotonicClockPort + ?Sized,
{
    let challenge = auth.request_device_code("openid offline_access api.read api.write").await?;
    ui.show_instructions(&challenge.verification_uri, &challenge.user_code);

    let mut poll_secs = challenge.interval_secs.max(1);
    let expires_at = clock.now_millis() + challenge.expires_in_secs.saturating_mul(1000);

    while clock.now_millis() < expires_at {
        tokio::time::sleep(Duration::from_secs(poll_secs)).await;
        match auth.poll_device_token(&challenge.device_code).await? {
            DeviceTokenPoll::Authorized(token) => return Ok(token),
            DeviceTokenPoll::Pending => {}
            DeviceTokenPoll::SlowDown => poll_secs = poll_secs.saturating_add(5),
            DeviceTokenPoll::Denied(err) => return Err(err),
        }
    }

    Err("device_code_expired".to_string())
}

```

## Appendix F — Layered configuration & managed lock resolver

```rust
use serde_json::{Map, Value};
use std::collections::BTreeMap;

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum LayerSource {
    Default,
    User,
    Project,
    ProjectLocal,
    Env,
    CliFlag,
    ManagedPolicy,
}

#[derive(Debug, Clone)]
pub struct EffectiveSetting {
    pub value: Value,
    pub source: LayerSource,
    pub locked_by_policy: bool,
}

pub fn resolve_settings(
    ordered_layers: &[(LayerSource, Map<String, Value>)],
    managed_policy: &Map<String, Value>,
) -> BTreeMap<String, EffectiveSetting> {
    let mut resolved = BTreeMap::new();

    for (source, entries) in ordered_layers {
        for (key, value) in entries {
            resolved.insert(
                key.clone(),
                EffectiveSetting {
                    value: value.clone(),
                    source: *source,
                    locked_by_policy: false,
                },
            );
        }
    }

    for (key, value) in managed_policy {
        resolved.insert(
            key.clone(),
            EffectiveSetting {
                value: value.clone(),
                source: LayerSource::ManagedPolicy,
                locked_by_policy: true,
            },
        );
    }

    resolved
}

```

## Appendix G — Managed enterprise policy example

```json
{
  "apiBaseUrl": "[https://api.enterprise.example.com](https://api.enterprise.example.com)",
  "idp": {
    "issuer": "[https://auth.enterprise.example.com/](https://auth.enterprise.example.com/)",
    "clientId": "myapp-enterprise-cli"
  },
  "updates": {
    "channel": "stable",
    "disabled": false,
    "pinnedVersion": null,
    "mirrorUrl": "[https://artifacts.enterprise.example.com/myapp](https://artifacts.enterprise.example.com/myapp)"
  },
  "telemetry": "errors",
  "permissions": {
    "deny": ["Shell(curl * | sh*)", "Shell(rm -rf /)", "Read(./.env)"]
  },
  "disableBypassPermissionsMode": true,
  "allowManagedHooksOnly": true,
  "allowedMcpServers": ["enterprise-docs", "enterprise-ci"],
  "proxy": { "mode": "system" },
  "killSwitch": false
}

```

## Appendix H — Signed update manifest example

```json
{
  "v": 1,
  "channel": "stable",
  "version": "1.2.0",
  "minSupportedVersion": "1.0.0",
  "rollout": { "cohort": "general", "percent": 100 },
  "artifacts": [
    {
      "os": "linux",
      "arch": "x86_64",
      "libc": "gnu",
      "url": "[https://releases.enterprise.example.com/myapp/v1.2.0/myapp-x86_64-unknown-linux-gnu.tar.gz](https://releases.enterprise.example.com/myapp/v1.2.0/myapp-x86_64-unknown-linux-gnu.tar.gz)",
      "sha256": "<hex-sha256>",
      "size": 24117248
    },
    {
      "os": "linux",
      "arch": "x86_64",
      "libc": "musl",
      "url": "[https://releases.enterprise.example.com/myapp/v1.2.0/myapp-x86_64-unknown-linux-musl.tar.gz](https://releases.enterprise.example.com/myapp/v1.2.0/myapp-x86_64-unknown-linux-musl.tar.gz)",
      "sha256": "<hex-sha256>",
      "size": 22806528
    },
    {
      "os": "macos",
      "arch": "aarch64",
      "url": "[https://releases.enterprise.example.com/myapp/v1.2.0/myapp-aarch64-apple-darwin.tar.gz](https://releases.enterprise.example.com/myapp/v1.2.0/myapp-aarch64-apple-darwin.tar.gz)",
      "sha256": "<hex-sha256>",
      "size": 22020096
    },
    {
      "os": "windows",
      "arch": "x86_64",
      "url": "[https://releases.enterprise.example.com/myapp/v1.2.0/myapp-x86_64-pc-windows-msvc.zip](https://releases.enterprise.example.com/myapp/v1.2.0/myapp-x86_64-pc-windows-msvc.zip)",
      "sha256": "<hex-sha256>",
      "size": 25165824
    }
  ],
  "notes": "[https://releases.enterprise.example.com/myapp/v1.2.0/CHANGELOG.md](https://releases.enterprise.example.com/myapp/v1.2.0/CHANGELOG.md)",
  "signature": "<ed25519-signature-over-canonical-manifest>"
}

```

## Appendix I — Three-OS CI build & smoke matrix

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

steps:
  - uses: actions/checkout@v4
  - name: Check formatting and lints
    run: |
      cargo fmt --check
      cargo clippy --all-targets -- -D warnings
  - name: Run unit, contract, and snapshot tests
    run: cargo test --locked --all-targets
  - name: Build release binary
    run: cargo build --locked --release --target ${{ matrix.target }}
  - name: Run target smoke checks
    run: ./scripts/smoke-target.sh ${{ matrix.target }}

```

## Appendix J — Default keybindings & enterprise overrides

| Action | Default Binding | Notes & Terminal Overrides |
| --- | --- | --- |
| Submit prompt / command | `Enter` |  |
| Insert newline | `Shift+Enter` / `Alt+Enter` / `\` + `Enter` | `Shift+Enter` requires enhanced key protocols in supported terminals/ConPTY |
| Cancel running operation | `Esc` / first `Ctrl+C` | Cancels active turn/request without losing draft input |
| Exit TUI | second `Ctrl+C` / `Ctrl+D` (on empty input) | Restores terminal state cleanly |
| Search input history | `Ctrl+R` | Incremental history search |
| Open slash command palette | `/` at start of input | Filters built-in and custom slash commands |
| File reference autocomplete | `@` | Respects ignore rules; avoids heavy directories |
| Clear screen | `Ctrl+L` | Triggers clean redraw |
| Toggle detail/tool expansion | `Ctrl+O` | Expands or collapses tool/diff details |
| Scroll view | `PageUp` / `PageDown` / mouse wheel (opt-in) | Respects scrollback and non-intrusive mode |
