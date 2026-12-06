//! Passing fixture: documented codes only, errors travel as typed values.
//! PLAYBOOK_CLI_RUST.md §4.3.

use std::process::ExitCode;

#[derive(Debug)]
enum CliError {
    Usage,
    NotFound,
}

fn main() -> ExitCode {
    match run() {
        Ok(()) => ExitCode::SUCCESS,
        Err(CliError::Usage) => ExitCode::from(2),
        Err(CliError::NotFound) => ExitCode::from(5),
    }
}

fn run() -> Result<(), CliError> {
    Ok(())
}
