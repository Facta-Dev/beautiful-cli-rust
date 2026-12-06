# Platform and security

Digest of `PLAYBOOK_CLI_RUST.md` §6.1–§6.2, §10.1–§10.2, §12.2 and
Appendices D, E, H. This is the half of the contract where a mistake is a
breach, not a bug.

## The three-OS matrix (§6.1)

| Area | Linux | macOS | Windows |
| --- | --- | --- | --- |
| Config / data / cache / state dirs | XDG (`$XDG_CONFIG_HOME`, `$XDG_DATA_HOME`, `$XDG_CACHE_HOME`, `$XDG_STATE_HOME`, `$XDG_RUNTIME_DIR`) | `~/Library/Application Support`, `~/Library/Caches`, `~/Library/Logs` | `%APPDATA%`, `%LOCALAPPDATA%`, `%PROGRAMDATA%` |
| Managed policy | `/etc/<tool>/managed-settings.json` | `/Library/Application Support/<Tool>/managed-settings.json` or an MDM profile | `%PROGRAMDATA%\<Tool>\managed-settings.json` or the Windows registry |
| Keystore | Secret Service / `libsecret` / KWallet; headless fallback is an encrypted file (`0600`) | Keychain | Credential Manager (DPAPI) |
| Shell execution | `$SHELL` / `bash` / `zsh` / `sh` | `zsh` / `bash` | PowerShell (`pwsh` / `powershell.exe`), `cmd.exe`; Git Bash/WSL optional |
| Command & arg safety | POSIX exec / argument arrays | POSIX exec / argument arrays | `Command::args(...)`; never interpolate untrusted strings into a shell string; honor `.cmd`/`.bat` quoting |
| Process-tree termination | Process group (`setpgid`) + `SIGTERM` → `SIGKILL` | Process group + `SIGTERM` → `SIGKILL` | Job Objects / `taskkill /F /T` |
| Signals & console events | `SIGINT`, `SIGTERM`, `SIGHUP`, `SIGWINCH` | same | `Ctrl+C`, `Ctrl+Break`, console close; no `SIGWINCH` |
| Paths & FS | `/`, case-sensitive | `/`, usually case-insensitive APFS | `\`, drive letters, UNC (`\\server\share`), case-insensitive, long paths (`\\?\`), reserved names (`CON`, `NUL`, `PRN`, `COM1`–`COM9`, `LPT1`–`LPT9`) |
| Symlinks & executables | Standard symlinks, `0755` | Symlinks, `0755`, quarantine xattr | Symlink privileges / Developer Mode, junctions / reparse points, `PATHEXT` |
| Clipboard & opener | `wl-copy` / `xclip` / `xsel`, OSC 52; `xdg-open` | `pbcopy`, OSC 52; `open` | `clip.exe` / PowerShell, OSC 52; the safe opener API |
| File locking | `flock` / `fcntl` | `flock` / `fcntl` | `LockFileEx` / exclusive open rules |
| Updating a running binary | Unlink/rename in place | Unlink/rename in place | **A running `.exe` cannot be overwritten**: stage and swap via a next-launch helper |
| Terminal hosts | GNOME Terminal, Konsole, xterm, Kitty, WezTerm, Alacritty, Ghostty, `tmux`, `screen`, `zellij`, SSH | Terminal.app, iTerm2, Ghostty, WezTerm, `tmux`, SSH | Windows Terminal / ConPTY, legacy `conhost.exe`, VS Code terminal, PowerShell 5.1/7, `cmd.exe`, Git Bash, WSL |

## The platform boundary (§6.1)

- `#[cfg(target_os = ...)]`, `std::os::windows`, `std::os::unix` and every OS
  syscall live **only** in `platform/**` (rule `os-boundary`).
- The `platform` module exposes traits: `paths`, `signals`, `shell`,
  `process_tree`, `keystore`, `clipboard`, `opener`, `terminal_modes`,
  `fs_lock`, `console_encoding`.
- `domain` and `application` stay cross-platform and deterministic under
  `cargo test`.
- Git Bash and WSL are never assumed on native Windows.

## Path containment (§6.2)

Every user-supplied path goes through `PathPort` / `platform/paths`:

1. **Canonicalize** the path (`std::fs::canonicalize`) so symlinks and
   reparse points are resolved.
2. **Contain** it: the canonical path must `starts_with` a permitted root.
   Reject escapes, including `..` traversal, symlink escapes and Windows
   junction escapes.
3. **Write atomically**: create the temp file in the destination directory,
   then `rename` over the target. Never write directly to the target path.
4. **Restrict permissions**: `0600` for files, `0700` for directories, on
   Unix.
5. **Lock** the state file (`fs4`) so two instances do not corrupt it.

The order matters: canonicalize **before** the containment check, never
after, or a symlink defeats the check (rule `path-containment`).

## The CLI threat model (§10.1)

| Threat | Controls |
| --- | --- |
| Untrusted repository execution | Workspace trust prompt before repo hooks, plugins, MCP servers, custom commands or shell settings; managed allowlists |
| Terminal escape injection | Sanitize every untrusted string (model output, server text, filenames, file contents, git output): strip C0/C1 control characters and ESC-prefixed `CSI`, `OSC`, `DCS`, `APC`, `PM`, `SOS`; re-emit styling and links only through trusted renderer helpers; keep OSC 52 write-only and size-capped; validate OSC 8 URLs |
| Command injection | Pass argument arrays (`Command::args(...)`), never interpolate untrusted strings into a shell command; per-shell quoting adapters; honor `.cmd`/`.bat` argument rules on Windows |
| Path traversal & symlink escape | Canonicalize and enforce root containment before reads and writes; handle junctions, drive letters and UNC paths |
| Credential & secret leakage | Redaction filters on logs, crash reports and telemetry; never pass a secret on the command line; scrubbed environment allowlists for child processes; tokens in the OS keystore |
| Supply-chain compromise | Committed `Cargo.lock` + `--locked` builds, `cargo-deny` advisory auditing, SBOM and provenance attestations, hermetic CI, minimal dependencies |
| Update & installer tampering | Ed25519-signed update manifests, signed release artifacts, SHA-256 verification, monotonic version enforcement, separate signing keys, HTTPS/checksum-verified installers |
| Local IPC & network abuse | Restrict local RPC sockets and pipes to the current user with authenticated, validated frames; enforce TLS verification, proxy/CA support, no insecure-by-default flags |

## Rust memory safety, privacy and compliance (§10.2)

- `#![forbid(unsafe_code)]` across `domain`, `application` and `contracts`.
- Any required `unsafe` is isolated in `platform/` or a low-level FFI module,
  documented with a `// SAFETY:` invariant, and reviewed on its own (rule
  `unsafe-isolated`).
- Strict input size bounds and schema validation on API payloads, SSE/NDJSON
  streams, config files, plugin manifests and MCP frames — a malformed input
  must not become a panic.
- Telemetry is opt-in; raw prompts, file contents and sensitive paths are
  stripped by default.
- Plaintext-at-rest session and log storage is documented unless encryption
  is enabled; a `purge` workflow exists.
- Controls map to `PLAYBOOK_SECURITY.md` and `PLAYBOOK_AUDIT.md`, including
  the EU CRA disclosure, SBOM and support-lifecycle obligations.

## The terminal output sanitizer (Appendix D)

The sanitizer is a reviewed control, not an inline filter. It strips the
escape introducer and everything the sequence would have done:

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

What it handles:

| Sequence | Introducer | Terminated by |
| --- | --- | --- |
| CSI | `ESC [` | a byte in `@`–`~` |
| OSC | `ESC ]` | `BEL` (`0x07`) or `ESC \` (ST) |
| DCS / SOS / PM / APC | `ESC P`, `ESC X`, `ESC ^`, `ESC _` | `ESC \` (ST) |
| A bare escape | `ESC` | the next character |

Rules that use it:

- The model output, the server payload, a filename and a file's contents all
  pass through it before rendering (rule `escape-sanitizer`).
- Only the renderer emits styling, so a sanitized string can never carry a
  color, a hyperlink or a clipboard write.
- OSC 52 is write-only and size-capped even for trusted content.

## OAuth 2.0 device authorization flow (Appendix E)

The headless path (SSH, a container, a CI runner):

1. `POST` the device authorization request to the token endpoint.
2. Show the `user_code` and the `verification_uri` on **stderr** (stdout
   stays data), and poll the token endpoint.
3. Poll with exponential backoff, honoring `interval` and `slow_down`.
4. `authorization_pending` keeps waiting; `slow_down` increases the
   interval; `expired_token` and `access_denied` end the flow with a mapped
   exit code.
5. The tokens go to the OS keystore, never to a file and never to argv.

Interactive local sessions use Authorization Code + PKCE with a loopback
redirect (RFC 8252) instead.

## Signing, notarization and self-update (§12.2, Appendix H)

- Release binaries are signed: Authenticode and Developer ID on Windows,
  notarization on macOS, GPG on Linux.
- The update manifest is versioned (`v`), carries the channel, the minimum
  supported version, a rollout cohort, and per-artifact `url`, `sha256` and
  `size`.
- The manifest itself is signed with Ed25519; the update-signing key is
  separate from the code-signing key.
- The updater refuses a downgrade, verifies the SHA-256, applies the update
  atomically, and can roll back (`myapp update --rollback`).
- On Windows a running `.exe` is never overwritten in place: the new binary
  is staged and swapped on the next launch.
- Channels (`stable`, `latest`, `canary`) and the rollout percentage are
  admin-controlled; a kill switch is available.
