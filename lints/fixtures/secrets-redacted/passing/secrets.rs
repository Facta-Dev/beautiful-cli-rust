//! Passing fixture: the token comes from the OS keystore, is never echoed and
//! is never an argv flag. PLAYBOOK_CLI_RUST.md §10.1.

use clap::Parser;

#[derive(Parser)]
struct Args {
    /// The profile whose token is read from the OS keystore.
    #[arg(long = "profile", default_value = "default")]
    profile: String,
}

fn token_for(profile: &str) -> Result<String, String> {
    let entry = keyring::Entry::new("myapp", profile).map_err(|e| e.to_string())?;
    entry.get_password().map_err(|e| e.to_string())
}

fn main() {
    let args = Args::parse();
    match token_for(&args.profile) {
        Ok(_token) => {}
        Err(message) => eprintln!("error: {}", message),
    }
}
