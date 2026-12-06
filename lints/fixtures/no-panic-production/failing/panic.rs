//! Failing fixture: panicking calls in a production path.
//! PLAYBOOK_CLI_RUST.md §10.2 and §14.

use std::fs;

fn load_config(path: &str) -> String {
    let text = fs::read_to_string(path).unwrap();
    let value = parse(&text).expect("config must parse");
    value
}

fn parse(text: &str) -> Result<String, String> {
    if text.is_empty() {
        panic!("empty config");
    }
    unreachable!("the parser always returns a value")
}
