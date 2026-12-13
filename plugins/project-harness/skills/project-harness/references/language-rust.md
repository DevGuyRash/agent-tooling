# Rust Commands

Use this file when the repo uses Rust.

## Detection priorities

- `Cargo.toml`
- workspace tables
- `[[bin]]` entries
- `src/main.rs`
- `examples/` only if examples are intentionally part of the command surface

## Default command family

```text
build      cargo build
release    cargo build --release
test       cargo test
lint       cargo clippy -- -D warnings
fmt        cargo fmt
fmt-check  cargo fmt --check
clean      cargo clean
bootstrap  cargo fetch
```

## Workspace variant

Prefer workspace-wide commands when the repo already acts like one project:

```text
cargo build --workspace
cargo test --workspace
cargo fmt --check
cargo clippy --workspace -- -D warnings
```

Add crate-specific recipes only when contributors need them.

## Description examples

Rust repos usually have enough structure to support precise `just` descriptions.

Good workspace-level descriptions:

- `# Install Cargo dependencies and warm the workspace for local development`
- `# Compile the Rust workspace in the default build profile`
- `# Run workspace tests with the locked dependency graph`
- `# Run Clippy across the workspace and fail on warnings`

Good crate-scoped descriptions:

- `# Compile only crates/render-table in the default build profile`
- `# Run automated tests only for crates/render-table`
- `# Compile optimized outputs only for crates/docker-architect-image`

## Dist patterns

For generated `just dist` and the cross-OS release overlay, stage the executable paths Cargo reports in the current release build, matched to their manifest and binary target. Cargo must include `manifest_path` in its `compiler-artifact` messages. This works with shared workspaces, configured target triples, and `CARGO_TARGET_DIR`. A failed build or missing expected executable fails staging rather than reusing an older file. Existing unrelated files in `dist/` are left alone.

- `local-dist` and `committed-dist` stage in `dist/`; `cross-os-dist` uses `dist/<os>-<arch>/`.
- Local Rust staging needs Bash, Cargo, and Python 3.6+ (`python3` or `python` on `PATH`). On Windows, use Git Bash with the native tools for native `.exe` outputs. No Python packages are required. Native staging rejects a Cargo output with an unexpected filename (for example, a Windows `.exe` for a Linux run), but does not detect all foreign binaries that use the same filename; use the matching host for the generated matrix.
- The generated release workflow sets up Python for staging. Ordinary Rust CI and `just build`/`just release` do not acquire a Python dependency.
- For special feature sets or custom packaging, use a repo-owned recipe rather than relying on guessed artifacts.

To exercise both generated staging routes with the native host tools (no Cargo dependencies are fetched):

```bash
python3 "<skills-file-root>/scripts/selftest_project_harness.py" --skill-root "<skills-file-root>" --native-rust-dist
```

## Cross-compilation

There are three valid approaches:

1. native builds on each OS
2. CI matrix builds
3. explicit cross-compilation tooling such as target triples or platform- specific builder images

Prefer native per-OS builds; they are often simpler and more reliable than cross-compilation.

## Bootstrap realism

`cargo fetch` is a good minimal bootstrap. `cargo build` is acceptable when the team wants a stronger readiness check.

## When not to guess

Stage only explicit binary targets or packages that are clearly tools.
