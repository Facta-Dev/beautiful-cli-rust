#!/usr/bin/env python3
"""The beautiful-cli-rust policy engine: a stdlib-only scanner over Rust
sources that enforces the CLI rules clippy cannot see
(PLAYBOOK_CLI_RUST.md).

Each rule restates one playbook requirement, carries the section it comes
from, and is exercised by fixtures under lints/fixtures/<rule>/:

    lints/fixtures/<rule>/failing   must fire the rule (a finding with its id)
    lints/fixtures/<rule>/passing   must be silent for the rule

`python3 lints/engine.py --selftest` runs the matrix and prints the
rule-by-rule table; it exits non-zero when an expected rule does not fire.
The same scanner backs scripts/check-examples.py, which validates the Rust
example blocks in the docs. Every rule maps 1:1 to a PLAYBOOK_CLI_RUST.md
section.

The rules are text heuristics over Rust source, not a type checker. They
fire on the pattern the playbook forbids and stay quiet on the pattern it
prescribes; they do not prove the surrounding code is correct. The limits
are documented in lints/README.md.

Stdlib only, Python 3.9+.
"""

from __future__ import annotations

import argparse
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

ENGINE_DIR = Path(__file__).resolve().parent
REPO_ROOT = ENGINE_DIR.parent


@dataclass(frozen=True)
class Finding:
    rule: str          # the rule id this finding belongs to
    message: str       # what failed
    path: str          # the file the finding came from
    line: int          # 1-based line, 1 when not tied to a line


@dataclass
class Rule:
    """One playbook requirement the engine enforces."""

    id: str                      # stable rule id, e.g. "exit-code-contract"
    section: str                 # the playbook section it restates
    summary: str                 # one line for the rule table


RULES = [
    Rule(
        id="exit-code-contract",
        section="CLI_RUST §4.3",
        summary="process exits use a documented exit code; errors travel as typed values",
    ),
    Rule(
        id="stdout-data-only",
        section="CLI_RUST §4.1",
        summary="stdout carries data only; diagnostics go to stderr",
    ),
    Rule(
        id="tty-gated-input",
        section="CLI_RUST §4.1",
        summary="reading stdin is gated on is_terminal()",
    ),
    Rule(
        id="tui-requires-tty",
        section="CLI_RUST §2.1, §4.1",
        summary="a TUI session is only started when stdin and stdout are terminals",
    ),
    Rule(
        id="escape-sanitizer",
        section="CLI_RUST §10.1, Appendix D",
        summary="untrusted text passes through the terminal sanitizer before it is rendered",
    ),
    Rule(
        id="no-panic-production",
        section="CLI_RUST §10.2, §14",
        summary="no unwrap(), expect(), panic! or unreachable! in production paths",
    ),
    Rule(
        id="unsafe-isolated",
        section="CLI_RUST §10.2",
        summary="unsafe code is confined to platform/ and carries a SAFETY invariant",
    ),
    Rule(
        id="os-boundary",
        section="CLI_RUST §6.1",
        summary="OS branching lives in a platform adapter, not in a core module",
    ),
    Rule(
        id="secrets-redacted",
        section="CLI_RUST §10.1, §4.2",
        summary="no secret is passed as an argv flag or printed to a stream",
    ),
    Rule(
        id="command-args-only",
        section="CLI_RUST §10.1",
        summary="subprocesses are spawned with an argument array, never a shell string",
    ),
    Rule(
        id="path-containment",
        section="CLI_RUST §6.2",
        summary="a user-supplied path is canonicalized and checked against the permitted root",
    ),
]

RULE_BY_ID: Dict[str, Rule] = {rule.id: rule for rule in RULES}

# The documented exit-code table (PLAYBOOK_CLI_RUST.md §4.3).
DOCUMENTED_EXIT_CODES = frozenset(list(range(0, 12)) + [130, 143])

RUST_SUFFIXES = (".rs",)


# --------------------------------------------------------------------------
# helpers
# --------------------------------------------------------------------------


def _lines(text: str) -> List[str]:
    return text.split("\n")


def _line_of(text: str, index: int) -> int:
    return text[:index].count("\n") + 1


def _first_line(text: str, needle: str) -> int:
    index = text.find(needle)
    return _line_of(text, index) if index >= 0 else 1


def _raw_string_at(text: str, index: int) -> bool:
    """True when a raw string literal starts at `index` (r"..." or r#"..."#).

    The `r` must not be part of a longer identifier.
    """
    if index and (text[index - 1].isalnum() or text[index - 1] == "_"):
        return False
    cursor = index + 1
    while cursor < len(text) and text[cursor] == "#":
        cursor += 1
    return cursor < len(text) and text[cursor] == '"'


def _skip_raw_string(text: str, index: int) -> int:
    """Return the offset just past the raw string literal starting at `index`."""
    cursor = index + 1
    hashes = 0
    while cursor < len(text) and text[cursor] == "#":
        hashes += 1
        cursor += 1
    cursor += 1  # the opening quote
    closing = '"' + "#" * hashes
    end = text.find(closing, cursor)
    return len(text) if end < 0 else end + len(closing)


def _strip_comments(text: str) -> str:
    """Blank out comments, preserving length and line structure.

    A doc comment that names the rule it violates ("no is_terminal() guard")
    must not satisfy the check it describes, and a comment that quotes a
    forbidden pattern must not trip it either.

    Comment characters become spaces, so an offset into the result is also
    an offset into the original: findings keep pointing at the right line.
    Rust block comments nest, so their depth is tracked. String and char
    literals are left untouched, because a rule may look for the pattern
    inside one.
    """
    out = list(text)
    index = 0
    size = len(text)
    while index < size:
        char = text[index]
        if char == "/" and text.startswith("//", index):
            while index < size and text[index] != "\n":
                out[index] = " "
                index += 1
            continue
        if char == "/" and text.startswith("/*", index):
            depth = 0
            while index < size:
                if text.startswith("/*", index):
                    depth += 1
                    out[index] = out[index + 1] = " "
                    index += 2
                    continue
                if text.startswith("*/", index):
                    depth -= 1
                    out[index] = out[index + 1] = " "
                    index += 2
                    if depth == 0:
                        break
                    continue
                if text[index] != "\n":
                    out[index] = " "
                index += 1
            continue
        if char == "r" and _raw_string_at(text, index):
            index = _skip_raw_string(text, index)
            continue
        if char == '"':
            index += 1
            while index < size:
                if text[index] == "\\":
                    index += 2
                    continue
                if text[index] == '"':
                    index += 1
                    break
                index += 1
            continue
        if char == "'":
            # A char literal ('a', '\\n') is quoted; a lifetime ('a) is not.
            end = index + 1
            if end < size and text[end] == "\\":
                end += 1
                while end < size and text[end] != "'":
                    end += 1
            elif end + 1 < size and text[end + 1] == "'":
                end += 1
            else:
                index += 1
                continue
            index = end + 1
            continue
        index += 1
    return "".join(out)


# --------------------------------------------------------------------------
# rules
# --------------------------------------------------------------------------


def _exit_code_contract(text: str, code: str, rel: str) -> List[Finding]:
    findings: List[Finding] = []
    pattern = re.compile(r"(?:std::process::exit|ExitCode::from)\s*\(\s*(\d+)\s*\)")
    for match in pattern.finditer(code):
        literal = int(match.group(1))
        if literal not in DOCUMENTED_EXIT_CODES:
            findings.append(
                Finding(
                    "exit-code-contract",
                    "exit code %d is not in the documented table (0-11, 130, 143); "
                    "return a typed error and map it in one place" % literal,
                    rel,
                    _line_of(text, match.start()),
                )
            )
    return findings


def _stdout_data_only(text: str, code: str, rel: str) -> List[Finding]:
    findings: List[Finding] = []
    diagnostic_words = re.compile(
        r"\b(error|errors|warn|warning|failed|failure|debug|trace|panic|cannot|unable)\b",
        re.I,
    )
    print_macro = re.compile(r"\b(?:println!|print!)\s*\(")
    for match in print_macro.finditer(code):
        tail = code[match.end(): match.end() + 200]
        literal = re.match(r"\s*\"((?:[^\"\\]|\\.)*)\"", tail)
        body = literal.group(1) if literal else tail
        if diagnostic_words.search(body):
            findings.append(
                Finding(
                    "stdout-data-only",
                    "a diagnostic is printed to stdout; stdout carries data only, "
                    "diagnostics go to stderr",
                    rel,
                    _line_of(text, match.start()),
                )
            )
        if "\\x1b" in body or "\\u{1b}" in body or "\\e[" in body:
            findings.append(
                Finding(
                    "stdout-data-only",
                    "a raw ANSI escape sequence is written to stdout",
                    rel,
                    _line_of(text, match.start()),
                )
            )
    return findings


def _tty_gated_input(text: str, code: str, rel: str) -> List[Finding]:
    if "is_terminal" in code:
        return []
    for match in re.finditer(r"read_line|read_to_string|read_to_end", code):
        window = code[max(0, match.start() - 400): match.end()]
        if "stdin" not in window:
            continue
        return [
            Finding(
                "tty-gated-input",
                "stdin is read without an is_terminal() guard; a piped run must "
                "not block on a prompt",
                rel,
                _line_of(text, match.start()),
            )
        ]
    return []


def _tui_requires_tty(text: str, code: str, rel: str) -> List[Finding]:
    if "is_terminal" in code:
        return []
    for match in re.finditer(r"enable_raw_mode|ratatui::init|Terminal::new", code):
        return [
            Finding(
                "tui-requires-tty",
                "a terminal session is started without an is_terminal() check; "
                "the TUI is selected only when stdin and stdout are terminals",
                rel,
                _line_of(text, match.start()),
            )
        ]
    return []


def _escape_sanitizer(text: str, code: str, rel: str) -> List[Finding]:
    if "sanitize_terminal_text" in code:
        return []
    escape = re.compile(r"\\x1b\[|\\u\{1b\}|\\e\[|\\033\[")
    for match in escape.finditer(code):
        return [
            Finding(
                "escape-sanitizer",
                "an ANSI escape sequence is embedded in a string; untrusted text "
                "must pass through sanitize_terminal_text before it is rendered",
                rel,
                _line_of(text, match.start()),
            )
        ]
    return []


def _no_panic_production(text: str, code: str, rel: str) -> List[Finding]:
    test_boundary = code.find("#[cfg(test)]")
    findings: List[Finding] = []
    pattern = re.compile(r"\.unwrap\s*\(\s*\)|\.expect\s*\(|\bpanic\s*!|\bunreachable\s*!|\btodo\s*!")
    for match in pattern.finditer(code):
        if test_boundary >= 0 and match.start() >= test_boundary:
            continue  # test-only code may assert
        findings.append(
            Finding(
                "no-panic-production",
                "a panicking call in a production path; propagate the error with ? "
                "and map it to an exit code",
                rel,
                _line_of(text, match.start()),
            )
        )
    return findings


def _unsafe_isolated(text: str, code: str, rel: str) -> List[Finding]:
    # An `unsafe fn` carries its contract in a `# Safety` doc comment; an
    # `unsafe` block carries it in a `// SAFETY:` comment on the lines above.
    # Only a real comment counts: prose that merely mentions SAFETY in a
    # doc comment must not suppress the rule.
    findings: List[Finding] = []
    lines = text.split("\n")
    for match in re.finditer(r"\bunsafe\s*\{|\bunsafe\s+fn\b", code):
        if "platform" in Path(rel).parts:
            continue
        line = code[: match.start()].count("\n")
        before = lines[max(0, line - 6): line]
        if match.group(0).endswith("{"):
            documented = any(re.search(r"^\s*//+\s*SAFETY\b", entry) for entry in before)
            what = "unsafe block"
        else:
            documented = any(re.search(r"#\s*Safety\b", entry) for entry in before)
            what = "unsafe fn"
        if documented:
            continue
        findings.append(
            Finding(
                "unsafe-isolated",
                "%s outside platform/ without a SAFETY invariant comment" % what,
                rel,
                _line_of(text, match.start()),
            )
        )
    return findings


def _os_boundary(text: str, code: str, rel: str) -> List[Finding]:
    if "platform" in Path(rel).parts:
        return []
    if re.search(r"\b(Platform|PlatformAdapter|OsAdapter)\b", code):
        return []  # the OS mechanics sit behind an adapter trait
    pattern = re.compile(r"cfg\s*\(\s*target_os|std::os::windows|std::os::unix|std::os::macos")
    for match in pattern.finditer(code):
        return [
            Finding(
                "os-boundary",
                "OS-specific mechanics appear outside a platform adapter; "
                "cfg(target_os) belongs in platform/",
                rel,
                _line_of(text, match.start()),
            )
        ]
    return []


def _secrets_redacted(text: str, code: str, rel: str) -> List[Finding]:
    findings: List[Finding] = []
    secret_arg = re.compile(
        r"#\[arg\([^)]*long\s*=\s*\"(token|secret|password|api[-_]?key|apikey|credential)\"",
        re.I,
    )
    for match in secret_arg.finditer(code):
        findings.append(
            Finding(
                "secrets-redacted",
                "a secret is accepted as a command-line flag; read it from the OS "
                "keystore instead",
                rel,
                _line_of(text, match.start()),
            )
        )
    printed = re.compile(r"\b(?:println!|eprintln!|print!|eprint!)\s*\(", re.I)
    for match in printed.finditer(code):
        tail = code[match.end(): match.end() + 200]
        if re.search(r"\b(token|secret|password|api[-_]?key|credential)\b", tail, re.I):
            findings.append(
                Finding(
                    "secrets-redacted",
                    "a secret is printed to a stream; secrets never reach stdout, "
                    "stderr or a log",
                    rel,
                    _line_of(text, match.start()),
                )
            )
    return findings


def _command_args_only(text: str, code: str, rel: str) -> List[Finding]:
    findings: List[Finding] = []
    interpolated = re.compile(r"\.arg\s*\(\s*format!|\.arg\s*\(\s*&?format!")
    for match in interpolated.finditer(code):
        findings.append(
            Finding(
                "command-args-only",
                "a subprocess argument is interpolated into a shell string; "
                "pass an argument array instead",
                rel,
                _line_of(text, match.start()),
            )
        )
    shell = re.compile(
        r"Command::new\s*\(\s*\"(?:sh|bash|zsh|cmd|cmd\.exe|powershell|pwsh)\"\s*\)"
        r"[\s\S]{0,160}?\.arg\s*\(\s*\"-c\"",
        re.I,
    )
    for match in shell.finditer(code):
        findings.append(
            Finding(
                "command-args-only",
                "a shell is invoked with a command string; use Command::new(prog)"
                ".args([...]) so the OS does not interpret the input",
                rel,
                _line_of(text, match.start()),
            )
        )
    return findings


def _path_containment(text: str, code: str, rel: str) -> List[Finding]:
    if "canonicalize" in code and "starts_with" in code:
        return []
    pattern = re.compile(r"fs::write|fs::read_to_string|fs::read|fs::remove_file|File::create|OpenOptions")
    match = pattern.search(code)
    if match is None:
        return []
    return [
        Finding(
            "path-containment",
            "a user-supplied path is used without canonicalize() and a "
            "starts_with() containment check against the permitted root",
            rel,
            _line_of(text, match.start()),
        )
    ]


RULE_SCANNERS = {
    "exit-code-contract": _exit_code_contract,
    "stdout-data-only": _stdout_data_only,
    "tty-gated-input": _tty_gated_input,
    "tui-requires-tty": _tui_requires_tty,
    "escape-sanitizer": _escape_sanitizer,
    "no-panic-production": _no_panic_production,
    "unsafe-isolated": _unsafe_isolated,
    "os-boundary": _os_boundary,
    "secrets-redacted": _secrets_redacted,
    "command-args-only": _command_args_only,
    "path-containment": _path_containment,
}


def scan_text(text: str, rel: str) -> List[Finding]:
    """Scan one Rust source text (one fixture file or one example block)."""
    code = _strip_comments(text)
    findings: List[Finding] = []
    for rule in RULES:
        findings.extend(RULE_SCANNERS[rule.id](text, code, rel))
    return findings


def _fixture_rel(label: str, path: Path) -> str:
    try:
        return path.resolve().relative_to(REPO_ROOT.resolve()).as_posix()
    except ValueError:
        return "%s/%s" % (label, path.name)


def _rust_file(path: Path) -> bool:
    return path.suffix in RUST_SUFFIXES


def scan_paths(paths: Sequence[Path], rel_label: str = "scan") -> List[Finding]:
    findings: List[Finding] = []
    for path in sorted(paths):
        if not path.is_file() or not _rust_file(path):
            continue
        rel = _fixture_rel(rel_label, path)
        findings.extend(scan_text(path.read_text(encoding="utf-8"), rel))
    return findings


def scan_path(path: Path, rel_label: str = "scan") -> List[Finding]:
    """Scan a file or a directory. Directories only read Rust sources."""
    if path.is_dir():
        return scan_paths([p for p in sorted(path.rglob("*")) if p.is_file()], rel_label)
    if not _rust_file(path):
        return []
    return scan_paths([path], rel_label)


def selftest(fixtures_root: Path) -> Tuple[List[str], List[str]]:
    """Run the fixture matrix. Return (table lines, failure messages)."""
    rows: List[Dict[str, str]] = []
    failures: List[str] = []
    for rule in RULES:
        for label, must_fire in (("failing", True), ("passing", False)):
            directory = fixtures_root / rule.id / label
            if not directory.is_dir():
                rows.append(
                    {"rule": rule.id, "section": rule.section, "fixture": label, "status": "MISSING"}
                )
                failures.append("%s/%s: fixtures missing" % (rule.id, label))
                continue
            findings = scan_path(directory, rule.id)
            hit = any(f.rule == rule.id for f in findings)
            if must_fire and not hit:
                rows.append(
                    {"rule": rule.id, "section": rule.section, "fixture": label, "status": "MISSING"}
                )
                failures.append("%s/%s: rule did not fire" % (rule.id, label))
            elif not must_fire and hit:
                rows.append(
                    {"rule": rule.id, "section": rule.section, "fixture": label, "status": "FIRED ON PASSING"}
                )
                failures.append("%s/%s: rule fired on the passing fixture" % (rule.id, label))
            else:
                rows.append({"rule": rule.id, "section": rule.section, "fixture": label, "status": "ok"})
    w_rule = max([10] + [len(r["rule"]) for r in rows])
    w_section = max([7] + [len(r["section"]) for r in rows])
    w_fixture = max([7] + [len(r["fixture"]) for r in rows])
    lines = [
        "%s  %s  %s  status" % ("rule".ljust(w_rule), "section".ljust(w_section), "fixture".ljust(w_fixture)),
        "%s  %s  %s  ------" % ("-" * w_rule, "-" * w_section, "-" * w_fixture),
    ]
    lines.extend(
        "%s  %s  %s  %s"
        % (r["rule"].ljust(w_rule), r["section"].ljust(w_section), r["fixture"].ljust(w_fixture), r["status"])
        for r in rows
    )
    return lines, failures


def format_finding(f: Finding) -> str:
    return "%s:%d: [%s] %s" % (f.path, f.line or 1, f.rule, f.message)


def main(argv: Optional[Sequence[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="beautiful-cli-rust policy engine")
    parser.add_argument("paths", nargs="*", type=Path, help="files or directories to scan")
    parser.add_argument("--selftest", action="store_true", help="run the fixture matrix")
    args = parser.parse_args(argv)
    if args.selftest:
        lines, failures = selftest(REPO_ROOT / "lints" / "fixtures")
        sys.stdout.write("\n".join(lines) + "\n")
        if failures:
            for failure in failures:
                sys.stderr.write("check-lints: %s\n" % failure)
            return 1
        sys.stdout.write("\n%d rules fire on failing and stay silent on passing\n" % len(RULES))
        return 0
    findings: List[Finding] = []
    files: List[Path] = []
    for path in args.paths:
        if path.is_dir():
            files.extend(sorted(p for p in path.rglob("*") if p.is_file()))
        else:
            files.append(path)
    for path in files:
        findings.extend(scan_path(path))
    for f in findings:
        sys.stdout.write(format_finding(f) + "\n")
    sys.stdout.write("\n%d findings across %d files\n" % (len(findings), len(files)))
    return 1 if findings else 0


if __name__ == "__main__":
    sys.exit(main())
