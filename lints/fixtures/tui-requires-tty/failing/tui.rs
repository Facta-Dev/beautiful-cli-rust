//! Failing fixture: the ratatui terminal is initialized with no TTY check.
//! PLAYBOOK_CLI_RUST.md §2.1 and §4.1.

use ratatui::Terminal;
use ratatui::backend::CrosstermBackend;

fn start() -> std::io::Result<Terminal<CrosstermBackend<std::io::Stdout>>> {
    enable_raw_mode()?;
    let mut stdout = std::io::stdout();
    Terminal::new(CrosstermBackend::new(stdout))
}

fn enable_raw_mode() -> std::io::Result<()> {
    Ok(())
}
