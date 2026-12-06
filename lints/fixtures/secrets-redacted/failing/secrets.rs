//! Failing fixture: a token printed to stderr and a --token clap argument.
//! PLAYBOOK_CLI_RUST.md §10.1 and §4.2.

use clap::Parser;

#[derive(Parser)]
struct Args {
    /// The API token.
    #[arg(long = "token")]
    token: String,
}

fn main() {
    let args = Args::parse();
    eprintln!("using token {}", args.token);
}
