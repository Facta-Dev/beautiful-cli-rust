//! Failing fixture: a shell is invoked with an interpolated command string.
//! PLAYBOOK_CLI_RUST.md §10.1.

use std::process::Command;

pub fn deploy(branch: &str) -> std::process::Child {
    let script = format!("git push origin {}", branch);
    Command::new("sh").arg("-c").arg(script).spawn().expect("spawn")
}
