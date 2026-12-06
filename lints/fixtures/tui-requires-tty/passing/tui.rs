//! Passing fixture: the mode router selects the TUI only when stdin and
//! stdout are terminals. PLAYBOOK_CLI_RUST.md §2.1.

use std::io::IsTerminal;

use ratatui::Terminal;
use ratatui::backend::CrosstermBackend;

enum Mode {
    Text,
    Tui,
}

fn select_mode() -> Mode {
    let stdin_terminal = std::io::stdin().is_terminal();
    let stdout_terminal = std::io::stdout().is_terminal();
    if stdin_terminal && stdout_terminal {
        Mode::Tui
    } else {
        Mode::Text
    }
}

fn start() -> std::io::Result<Terminal<CrosstermBackend<std::io::Stdout>>> {
    let mut stdout = std::io::stdout();
    Terminal::new(CrosstermBackend::new(stdout))
}
