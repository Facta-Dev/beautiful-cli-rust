//! Failing fixture: stdin is read with no is_terminal() guard.
//! PLAYBOOK_CLI_RUST.md §4.1.

use std::io::Read;

fn ask_name() -> String {
    let mut buffer = String::new();
    std::io::stdin().read_line(&mut buffer).ok();
    buffer.trim().to_string()
}
