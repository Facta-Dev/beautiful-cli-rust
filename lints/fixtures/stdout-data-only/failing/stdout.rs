//! Failing fixture: diagnostics and a raw ANSI escape on stdout.
//! PLAYBOOK_CLI_RUST.md §4.1: stdout carries data only.

fn report(name: &str) {
    println!("error: project {} could not be deployed", name);
    println!("\x1b[31mthe deployment failed\x1b[0m");
}
