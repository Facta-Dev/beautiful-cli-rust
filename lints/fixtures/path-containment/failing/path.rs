//! Failing fixture: fs::write on a user-supplied path with no containment
//! check. PLAYBOOK_CLI_RUST.md §6.2.

use std::fs;

pub fn write_report(root: &std::path::Path, name: &str) -> std::io::Result<()> {
    let target = root.join(name);
    fs::write(target, "report")
}
