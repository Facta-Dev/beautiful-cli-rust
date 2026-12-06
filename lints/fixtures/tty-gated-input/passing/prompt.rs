//! Passing fixture: the prompt is gated on IsTerminal and a --no-input path
//! exists. PLAYBOOK_CLI_RUST.md §4.1.

use std::io::{BufRead, IsTerminal};

fn ask_name(no_input: bool) -> Result<String, String> {
    let stdin = std::io::stdin();
    if no_input || !stdin.is_terminal() {
        return Err("no terminal attached".to_string());
    }
    let mut buffer = String::new();
    stdin.lock().read_line(&mut buffer).map_err(|e| e.to_string())?;
    Ok(buffer.trim().to_string())
}
