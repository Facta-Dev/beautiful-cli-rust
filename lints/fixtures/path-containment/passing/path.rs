//! Passing fixture: the path is canonicalized and checked against the
//! permitted root before the write. PLAYBOOK_CLI_RUST.md §6.2.

use std::fs;
use std::path::Path;

pub fn write_report(root: &Path, name: &str) -> std::io::Result<()> {
    let permitted = root.canonicalize()?;
    let target = permitted.join(name).canonicalize()?;
    if !target.starts_with(&permitted) {
        return Err(std::io::Error::new(
            std::io::ErrorKind::PermissionDenied,
            "path escapes the permitted root",
        ));
    }
    fs::write(target, "report")
}
