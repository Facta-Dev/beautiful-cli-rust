//! Failing fixture: exit codes outside the documented table.
//! PLAYBOOK_CLI_RUST.md §4.3 allows 0-11, 130 and 143 only.

use std::process::ExitCode;

fn main() -> ExitCode {
    if run().is_err() {
        std::process::exit(42);
    }
    ExitCode::from(99)
}

fn run() -> Result<(), String> {
    Ok(())
}
