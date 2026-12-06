# Beautiful CLI Rust lints

The lint pack turns the `cli-rust-best-practices` skill into red-on-save
output. It is a stdlib-only Python scanner over Rust sources, so it runs
anywhere Python 3.9+ runs — no cargo, no clippy, no network.

- `engine.py` — the scanner. `python3 lints/engine.py --selftest` runs the
  fixture matrix; `python3 lints/engine.py crates/` scans a tree and exits 1
  on findings.
- `fixtures/<rule>/failing` — one deliberate violation per rule. The rule
  must fire here.
- `fixtures/<rule>/passing` — the clean control. The rule must stay silent
  here.

## The rules

| Rule | Playbook section | What it catches |
|---|---|---|
| `exit-code-contract` | CLI_RUST §4.3 | `std::process::exit(42)` or `ExitCode::from(99)` — a literal outside the documented table (`0`–`11`, `130`, `143`) |
| `stdout-data-only` | CLI_RUST §4.1 | A diagnostic or a raw ANSI escape written to stdout |
| `tty-gated-input` | CLI_RUST §4.1 | `read_line` / `read_to_string` on stdin with no `is_terminal()` guard |
| `tui-requires-tty` | CLI_RUST §2.1, §4.1 | `enable_raw_mode`, `ratatui::init` or `Terminal::new` with no TTY check |
| `escape-sanitizer` | CLI_RUST §10.1, Appendix D | An embedded ANSI escape sequence in a string that is rendered without `sanitize_terminal_text` |
| `no-panic-production` | CLI_RUST §10.2, §14 | `unwrap()`, `expect()`, `panic!`, `unreachable!` or `todo!` outside test code |
| `unsafe-isolated` | CLI_RUST §10.2 | An `unsafe` block outside `platform/` with no `// SAFETY:` invariant, or an `unsafe fn` with no `# Safety` doc comment |
| `os-boundary` | CLI_RUST §6.1 | `cfg(target_os)` or `std::os::*` in a module that is not a platform adapter |
| `secrets-redacted` | CLI_RUST §10.1, §4.2 | A secret accepted as a `--token`-style flag, or printed to a stream |
| `command-args-only` | CLI_RUST §10.1 | `.arg(format!(...))` or `Command::new("sh").arg("-c")` — a shell string |
| `path-containment` | CLI_RUST §6.2 | `fs::write` / `fs::read` on a path with no `canonicalize()` and `starts_with()` check |

## What it deliberately does not duplicate

Idiomatic Rust is **`beautiful-rust`'s** job. That pack owns `clippy.toml`
and the idiomatic-Rust rule set: naming, `Result` ergonomics, iterator
choices, lifetime elision, module layout. This pack covers only what clippy
cannot see:

| Concern | Owner |
|---|---|
| Naming, idioms, iterator and `Result` style | `beautiful-rust` (`clippy.toml`) |
| Exit-code literals, the stdout/stderr split, TTY gating | this pack |
| Terminal lifecycle, escape sanitizing, keybindings | this pack (and the skills) |
| The `platform/` boundary, `unsafe` confinement | this pack |
| Secrets, shell invocation, path containment | this pack |

Duplicating clippy here would make the two packs drift and give users two
gates for the same rule.

## The limits of the heuristics

The engine is a text scanner, not a type checker. It fires on the pattern
the playbook forbids and stays quiet on the pattern it prescribes. It does
**not** prove that:

- a sanitizer is complete — a sanitizer that misses one sequence passes;
- the TTY check guards the right branch — an `is_terminal()` anywhere in the
  file satisfies the rule;
- an `unsafe` block is sound — the presence of a `// SAFETY:` comment is
  checked, not the invariant it states;
- an `unsafe fn` is safe to call — the presence of a `# Safety` doc section
  is checked, not the contract it states;
- a path is inside the permitted root — the presence of `canonicalize()` and
  `starts_with()` is checked, not the root itself;
- a `println!` is a diagnostic — the rule fires on diagnostic keywords in the
  format string, so a result that happens to contain the word "error" is a
  false positive.

Comments are stripped before a rule reads the source, so prose that quotes
a forbidden pattern (`//! use std::process::exit(42)`) is not a finding.
String and character literals are left in place, because a rule may look
for the pattern inside one.

A fixture that satisfies the text pattern but breaks the intent passes the
gate. Keep the rules narrow, and add a rule only with a fixture pair.

## Wiring it in CI

```bash
python3 lints/engine.py crates/     # fails with exit 1 on findings
bash scripts/check-lints.sh          # the fixture matrix
```

The matrix is the gate that proves the rules still fire; the scan is the
gate that applies them to a project.
