//! Passing fixture: errors propagate with ? and a typed error enum; the
//! test-only unwrap stays in the test module. PLAYBOOK_CLI_RUST.md §10.2.

use std::fs;

#[derive(Debug)]
enum ConfigError {
    Io(String),
    Parse(String),
}

fn load_config(path: &str) -> Result<String, ConfigError> {
    let text = fs::read_to_string(path).map_err(|e| ConfigError::Io(e.to_string()))?;
    parse(&text)
}

fn parse(text: &str) -> Result<String, ConfigError> {
    if text.is_empty() {
        return Err(ConfigError::Parse("empty config".to_string()));
    }
    Ok(text.to_string())
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn parses_a_value() {
        assert_eq!(parse("a").unwrap(), "a");
    }
}
