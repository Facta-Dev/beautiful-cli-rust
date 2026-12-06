//! Passing fixture: an argument array, no shell string.
//! PLAYBOOK_CLI_RUST.md §10.1.

use std::process::Command;

pub fn deploy(branch: &str) -> std::io::Result<std::process::Child> {
    let program = "git";
    Command::new(program).args(["push", "origin", branch]).spawn()
}
