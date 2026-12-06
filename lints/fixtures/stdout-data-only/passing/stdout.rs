//! Passing fixture: the result goes through the output port, diagnostics to
//! stderr. PLAYBOOK_CLI_RUST.md §4.1.

use std::io::Write;

trait OutputPort {
    fn data(&mut self, text: &str);
    fn diagnostic(&mut self, text: &str);
}

fn report(out: &mut dyn OutputPort, name: &str) {
    out.diagnostic("error: the deployment failed\n");
    out.data(name);
}

fn main() {
    let mut sink = std::io::stdout();
    let _ = sink.flush();
}
