# Worked review: a Rust `deploy` command

The full report shape applied to a small command that an agent wrote without
the skill. The findings are in ranking order: architecture first, then the
stream contract, then the exit code, then the terminal lifecycle.

## The code under review

```rust
use std::io::{self, IsTerminal, Write};

fn main() {
    println!("Deploying...");
    let name = ask("Project name? ");
    let token = std::env::var("DEPLOY_TOKEN").unwrap();
    let result = deploy(&name, &token);

    if result.failed {
        eprintln!("error: {}", result.message);
        std::process::exit(1);
    }

    println!("Deployed {}", result.id);
}

fn ask(prompt: &str) -> String {
    print!("{}", prompt);
    io::stdout().flush().ok();
    let mut buffer = String::new();
    io::stdin().read_line(&mut buffer).ok();
    buffer.trim().to_string()
}
```

## Verdict

The command works when a developer runs it in a terminal and nothing goes
wrong. It breaks in every other context: a CI job that pipes the output gets
a progress line on stdout, a scripted run hangs on the prompt because stdin
is not a terminal, a usage error and a server error share one exit code, and
the API token is read from the environment and can end up in a log. The
single most important thing to fix is the layer violation: the whole command
is written in `main`, so there is nothing to test and nothing to reuse.

## Must fix

1. **`src/main.rs:1-30` — the command *is* the application.** The handler
   reads the environment, prompts, calls the API, prints and exits, all in
   one function. There is no use case, no port and no output port, so the
   behavior cannot be tested without a terminal and cannot be reused by the
   TUI or the print mode.
   **Rule:** CLI_RUST §3.1 — the application layer holds the use cases and
   the port traits; the handler is an adapter.
   **Fix:** move the deploy call behind a `DeployPort` trait, move the output
   behind an `OutputPort`, and reduce `main` to parse → call → map.

2. **`src/main.rs:4` — a progress line on stdout.** `println!("Deploying...")`
   shares stdout with the result, so `myapp deploy | jq` sees two JSON
   values and fails.
   **Rule:** CLI_RUST §4.1 — stdout carries data only; diagnostics go to
   stderr (lint rule `stdout-data-only`).
   **Fix:** `eprintln!("Deploying...")` — and only when `stderr.is_terminal()`.

3. **`src/main.rs:5,22-27` — an interactive prompt with no TTY gate.**
   `read_line` on stdin blocks forever in a pipeline or a CI job.
   **Rule:** CLI_RUST §4.1 — interactive controls only when stdin and stdout
   are terminals (lint rule `tty-gated-input`).
   **Fix:** guard the prompt with `io::stdin().is_terminal()` and add a
   `--no-input` path that fails with exit code 2.

4. **`src/main.rs:9` — the wrong exit code.** A usage error and a server
   error both exit 1, and the usage error should be 2.
   **Rule:** CLI_RUST §4.3 — the exit-code table is a versioned contract
   (lint rule `exit-code-contract`).
   **Fix:** map the typed error to the documented code in one place:
   `CliError::Usage => 2`, `CliError::NotFound => 5`, `CliError::Server => 10`.

5. **`src/main.rs:7` — the token is read with `unwrap()` and travels as a
   plain string.** A missing variable aborts the process, and the token ends
   up in a crash message.
   **Rule:** CLI_RUST §10.1 and §10.2 — no secrets in logs, and no
   panicking calls in a production path (lint rules `secrets-redacted` and
   `no-panic-production`).
   **Fix:** read the token from the OS keystore through a `SecretStorePort`,
   and let a missing token be a typed error that maps to exit code 3.

## Should fix

1. **`src/main.rs:6` — `deploy` is called with no timeout, no retry and no
   error envelope.** A network error surfaces as a generic failure.
   **Rule:** CLI_RUST §7 — the SDK carries the middleware (trace, timeout,
   retry) and the error taxonomy.
   **Fix:** call the generated SDK client through the port.

2. **`src/main.rs:24` — the error is printed but the program keeps the raw
   message.** The user gets no next step and no documentation URL.
   **Rule:** CLI_RUST §4.5 — errors are actionable.
   **Fix:** print `error: <message>` plus the next step and the docs URL.

3. **No golden output test and no exit-code test.** The command ships with
   no proof that its output shape stays stable.
   **Rule:** CLI_RUST §13.2 — contract and golden tests.
   **Fix:** one `insta` golden per output mode, one test per exit code.

## Notes

- The `println!("Deployed {}", result.id)` on the last line is correct
  today — it is the data — but it is correct by accident, because nothing
  else was on stdout. Once the output goes through the port, both lines use
  the same channel and the distinction is explicit.
- `io::stdout().flush().ok()` discards the flush error. When the output goes
  through the port, a failed flush becomes a typed error rather than a
  silently truncated prompt.

## Waived gates

None. Nothing in this diff weakens a lint, a test or an exit code.

## The fix

The same command, headless, with the contracts in place:

```rust
use std::process::ExitCode;

trait OutputPort {
    fn data(&mut self, text: &str);
    fn diagnostic(&mut self, text: &str);
}

trait DeployPort {
    fn deploy(&self, name: &str) -> Result<DeployResult, CliError>;
}

#[derive(Debug)]
enum CliError {
    Usage,
    Auth,
    NotFound,
    Server,
}

impl CliError {
    fn exit_code(&self) -> u8 {
        match self {
            CliError::Usage => 2,
            CliError::Auth => 3,
            CliError::NotFound => 5,
            CliError::Server => 10,
        }
    }
}

fn run_deploy(name: Option<&str>, io: &dyn OutputPort, deploy: &dyn DeployPort) -> ExitCode {
    let name = match name {
        Some(name) => name,
        None => {
            io.diagnostic("error: a project name is required\n");
            return ExitCode::from(2);
        }
    };
    match deploy.deploy(name) {
        Ok(result) => {
            io.data(&format!("{}\n", result.id));
            ExitCode::SUCCESS
        }
        Err(error) => {
            io.diagnostic(&format!("error: {}\n", error));
            ExitCode::from(error.exit_code())
        }
    }
}
```

Every finding above is now structurally impossible: the handler is an
adapter, stdout carries only the result, the exit code is mapped in one
place, and there is no prompt to block on because the caller supplies the
name.
