//! Passing fixture: untrusted text passes through the terminal sanitizer
//! before it is rendered. PLAYBOOK_CLI_RUST.md Appendix D.

fn sanitize_terminal_text(text: &str) -> String {
    text.chars()
        .filter(|c| !c.is_control() || *c == '\n')
        .collect::<String>()
}

fn render_branch(name: &str) -> String {
    let server_value = format!("{}\x1b[31mred\x1b[0m", name);
    let safe = sanitize_terminal_text(&server_value);
    println!("{}", safe);
    safe
}
