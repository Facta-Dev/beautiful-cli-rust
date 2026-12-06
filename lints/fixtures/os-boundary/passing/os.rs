//! Passing fixture: the OS mechanics live behind a platform adapter trait.
//! PLAYBOOK_CLI_RUST.md §6.1.

pub trait Platform {
    fn open_editor(&self, path: &str);
}

pub struct Launcher;

impl Platform for Launcher {
    fn open_editor(&self, path: &str) {
        let _ = std::process::Command::new("vi").arg(path).spawn();
    }
}
