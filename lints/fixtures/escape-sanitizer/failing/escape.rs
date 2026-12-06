//! Failing fixture: a CSI escape sequence embedded in a string that reaches
//! the terminal. PLAYBOOK_CLI_RUST.md §10.1 and Appendix D.

fn render_branch(name: &str) -> String {
    let server_value = format!("{}\x1b[31mred\x1b[0m", name);
    println!("{}", server_value);
    server_value
}
