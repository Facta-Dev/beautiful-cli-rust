# beautiful-cli-rust - Architecture Diagrams

Rendered with [Archify](https://github.com/tt-a1i/archify). Each entry is a standalone,
explorable HTML page (inline SVG, dark/light themes, live motion) paired with its source
JSON candidate and an SVG export. The set documents the contracts this repository teaches
and enforces: the container view of the delivery mechanism and of the Rust CLI it teaches,
the layer walls between them, the credential and trust boundary, the synchronization path,
the stream delivery contract, the data flow through the stdlib policy engine and the
terminal lifecycle guard.

| Diagram | Type | What it shows | JSON | HTML | SVG |
|---|---|---|---|---|---|
| c4-containers | architecture | Container view: the agent runtime loads three Agent Skills over the facta playbook contract, enforced by the stdlib Python lint pack and four CI gates; on the runtime side the clap command frontend and the ratatui TUI are clients of one headless core, whose ports reach the adapters and the `platform/` boundary, the only OS branch | [json](c4-containers.json) | [html](c4-containers.html) | [svg](c4-containers.svg) |
| services-slices | architecture | Module topology: `cli`/`bin`, `domain` + `application`, `adapters`, `platform/`, `tui`, `contracts/`, `lints/` and `tests/`, with the walls that keep business rules out of the OS branch and the terminal out of the core | [json](services-slices.architecture.json) | [html](services-slices.architecture.html) | [svg](services-slices.architecture.svg) |
| auth-algorithm | workflow | The credential algorithm, adapted from an auth service: establish the credential (device flow into the OS keystore, no secret on argv), attach and call, and let the server decide | [json](auth-algorithm.workflow.json) | [html](auth-algorithm.workflow.html) | [svg](auth-algorithm.workflow.svg) |
| outbox-algorithm | workflow | The synchronization path, adapted from a transactional outbox: produce the result, stage and commit it with an atomic temp file plus rename, then flush to the event stream or roll back | [json](outbox-algorithm.workflow.json) | [html](outbox-algorithm.workflow.html) | [svg](outbox-algorithm.workflow.svg) |
| auth-sequence | sequence | The device-flow request end to end: only the CLI touches the credential and only the server decides, the token lands in the OS keystore, and the `user_code` never reaches stdout | [json](auth-sequence.sequence.json) | [html](auth-sequence.sequence.html) | [svg](auth-sequence.sequence.svg) |
| outbox-sequence | sequence | The output path in time, adapted: stdout carries data, stderr carries diagnostics, and the exit code is the transaction boundary that closes the delivery | [json](outbox-sequence.sequence.json) | [html](outbox-sequence.sequence.html) | [svg](outbox-sequence.sequence.svg) |
| database-dataflow | dataflow | Where the bytes go: Rust source and the failing/passing fixture matrix in, `_strip_comments` cleans the code, the policy engine emits one finding per hit, and the formatted finding plus exit 1 come out; no database, the fixture matrix is the only persistence | [json](database-dataflow.dataflow.json) | [html](database-dataflow.dataflow.html) | [svg](database-dataflow.dataflow.svg) |
| runtime-lifecycle | lifecycle | The terminal states of the TerminalGuard: TTY detect, setup, the render loop, restore and exit, with the panic and signal branches that still restore the terminal | [json](runtime-lifecycle.lifecycle.json) | [html](runtime-lifecycle.lifecycle.html) | [svg](runtime-lifecycle.lifecycle.svg) |

The diagrams are conceptual and source-backed: every component, boundary and edge traces to
this repository's `README.md`, to
[`skills/cli-rust-best-practices/SKILL.md`](../../skills/cli-rust-best-practices/SKILL.md)
and to [`lints/engine.py`](../../lints/engine.py), pinned at revision
`3f276f5bf56e601dcfd725985e1df209db4debba`. Two roles are adapted for a skills pack with no
runtime and none is invented: **auth** is the credential and trust boundary the pack teaches
(the OS keystore, no secret on argv, server-side authorization) and **outbox** is the
synchronization path of atomic temp+rename state writes and the in-process event stream.
Both adaptations are stated in each diagram's subtitle and legend.

Authored with Archify, sibling set of the facta Beautiful series.
