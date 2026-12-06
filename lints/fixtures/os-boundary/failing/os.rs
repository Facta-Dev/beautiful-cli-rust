//! Failing fixture: cfg(target_os) and std::os::windows in a core module.
//! PLAYBOOK_CLI_RUST.md §6.1.

pub fn open_editor(path: &str) {
    #[cfg(target_os = "windows")]
    {
        use std::os::windows::process::CommandExt;
        let _ = Command::new("notepad").creation_flags(0x08000000).arg(path).spawn();
    }
    #[cfg(not(target_os = "windows"))]
    {
        let _ = std::process::Command::new("vi").arg(path).spawn();
    }
}
