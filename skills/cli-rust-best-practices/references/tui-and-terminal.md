# The TUI and the terminal

Digest of `PLAYBOOK_CLI_RUST.md` §5.1–§5.2, §4.5 and Appendix J. The TUI is
one frontend of the headless core; the terminal it borrows must be handed
back exactly as it was found.

## Layout (§5.1)

```text
┌ transcript (streaming blocks, tool calls, diffs, tables, markdown) ────────┐
│ user / assistant / tool blocks, diffs, tables, markdown (incremental)     │
├ permission / modal dialog region (keyboard-first, audit-logged) ───────────┤
├ composer (multiline, history Ctrl+R, @ file search, / slash palette) ─────┤
└ status line (profile · tenant · mode · tokens/cost · conn · version) ──────┘
```

- **Scrollback-friendly by default.** Design around normal terminal flow so
  native scrollback, text selection and copy/paste work. Use alternate-screen
  fullscreen only for dashboards and watch views, never as a trap.
- **Long sessions survive.** Virtualize or window the visible transcript
  entries, cap the in-memory history, persist the full history to JSONL.
- **Resize is handled.** `Event::Resize(cols, rows)` reflows cleanly and never
  panics in a narrow or short terminal.

## Flicker-free rendering (§5.1)

- ratatui's incremental buffer diffing is the default; never full-redraw the
  whole screen on every event.
- **Synchronized output** (DEC mode 2026) when the terminal negotiated it;
  without negotiation the frame is still diffed, just not atomically.
- Frame throttling at ≤ 30–60 fps; streaming delta coalescing so a burst of
  tokens is one redraw, not one per token.
- Streaming markdown and diffs parse incrementally; syntax highlighting is
  loaded lazily, never on the fast path.
- Idle CPU ≈ 0%: no busy loops, no unthrottled timers.

## Capability negotiation (§5.2)

**Detect with short timeouts (≈ 100–200 ms) → enable what is supported →
fall back cleanly.** Never send a terminal query when stdout is not a TTY.

Capabilities to detect and cache:

| Capability | Query / source | Fallback |
| --- | --- | --- |
| TTY and size | `IsTerminal`, `terminal::size` | Plain text |
| Color depth | `COLORTERM`, `TERM` | 16-color, then no color |
| Unicode width | `unicode-width` | ASCII box characters |
| Synchronized output | DEC 2026 | Diffed frames |
| Kitty keyboard (`CSI ? u`) | Kitty protocol query | Legacy key events |
| `modifyOtherKeys`, `win32-input-mode` | Terminal query | Legacy key events |
| OSC 8 hyperlinks | Terminal query | Plain text |
| OSC 11 background theme | OSC 11 query with a short timeout | Light/dark default |
| OSC 52 clipboard | Write-only, size-capped | No clipboard write |
| Mouse capture | Terminal query | Keyboard only |
| Multiplexer / SSH | `TMUX`, `STY`, `ZELLIJ`, `SSH_TTY` | Assume a plain terminal |

- Cache the answers; do not re-query per frame.
- `MYAPP_TERMINAL_CAPS` overrides the detection for a specific terminal.
- `myapp doctor` reports every detected capability and the override in force.

## The TerminalGuard (§5.2)

A `TerminalGuard` owns every terminal state change the app makes, so no
early return, panic or signal can skip the restore.

It must restore, on every exit path:

- raw mode (enable → disable)
- the alternate screen (leave)
- cursor visibility
- mouse capture
- bracketed paste
- the enhanced keyboard flags (kitty `CSI ? u`, `modifyOtherKeys`,
  `win32-input-mode`)
- synchronized output (the mode it turned on)
- the window title it changed

Exit paths that must restore:

| Path | Mechanism |
| --- | --- |
| Normal return | `Drop` on the guard |
| `?` early return | `Drop` on the guard |
| Panic | Panic hook that restores, then re-panics |
| `SIGINT` / `SIGTERM` / `SIGHUP` | Signal handler that restores, then exits with 130 / 143 |
| Windows Ctrl+C / Ctrl+Break / console close | Console control handler |

Rules:

- Register the cleanup **before** enabling raw mode; a panic between the two
  leaves a broken terminal.
- Never call `std::process::exit()` from inside the renderer. Unwind, let the
  guard restore, then exit with the mapped code.
- In a non-TTY the guard is a no-op and emits no escape sequences.
- A crash handler prints a one-line error to stderr and restores the
  terminal; the stack trace is opt-in (`--debug`).

Rust shape:

```rust
pub struct TerminalGuard {
    restore: Vec<Box<dyn FnOnce() + Send>>,
}

impl Drop for TerminalGuard {
    fn drop(&mut self) {
        for restore in self.restore.drain(..).rev() {
            restore();
        }
    }
}
```

## Default keybindings (Appendix J)

| Key | Action |
| --- | --- |
| `Ctrl+C` | Cancel the current turn; a second `Ctrl+C` (or `Ctrl+D` on empty input) exits |
| `Esc` | Cancel the active operation / close the current layer |
| `Enter` | Submit |
| `Shift+Enter`, `Alt+Enter`, `Ctrl+Space` | Insert a newline (terminal-dependent) |
| `Ctrl+R` | Search the input history |
| `@` | Fuzzy file lookup (respects ignore files) |
| `/` | Slash-command palette |
| `?` | Help overlay |
| `PageUp` / `PageDown` | Scroll the transcript |

- Keybindings are **data**, in `keybindings.json`, with per-terminal
  overrides. The table above is the default, not a hard-coded match.
- **Enterprise overrides** (§8.3, Appendix J) sit above the user's file: the
  managed policy layer always overrides the lower layers on the keys it
  governs, so an admin can pin the bindings the fleet uses. A governed
  binding is shown as governed, not silently ignored.
- `Ctrl+C` always exits; `Esc` always closes the current layer.
- A permission dialog shows the action, the target, a diff or preview, the
  scope options (`allow once`, `allow always for project`, `deny`, `deny with
  reason`), the keyboard shortcuts, and writes an audit log entry.

## Accessibility

- A linear, non-animated mode (`--accessible`): no spinners, no motion, no
  color-only meaning.
- Descriptive labels instead of ambiguous glyphs.
- ASCII fallbacks when the locale has no Unicode width support.
- The transcript remains readable and copyable; the renderer never traps the
  user in an alternate screen for a read-only view.
