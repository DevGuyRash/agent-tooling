---
name: rust-development
description: "Use for Rust source, Cargo, or tooling: ownership and borrowing, APIs and errors, features, workspaces, MSRV, threads, and verification. Composes with async-rust, unsafe-rust, and rust-panic-audit; excludes workflow-only work."
---

# Rust Development

Read and apply [Software Foundation](../software-foundation/SKILL.md) once for this task.

Use the member manifest, workspace root, toolchain and CI to identify the crate's role, edition, minimum Rust version, targets and feature policy. Preserve `no_std` support, dependencies, feature defaults and lockfile policy unless the change requires otherwise.

- Implement the requested behavior in the language of the code you are changing. Shipped code that runs a program written in another language, through an interpreter, a shell, or a copy embedded in it, keeps that language's runtime as a dependency and makes the requested code a launcher rather than the implementation; port the logic, even when a working version in another language sits in the repository. Running a program the request names, or running another implementation only to compare results in tests, is not this.
- Decide who owns a value before cloning it. Borrow when the owner can guarantee the needed lifetime. Transfer ownership when the callee consumes the value or must keep it independently. Encode invariants with types. Keep types concrete until a real substitution boundary calls for a trait.
- Return a recoverable error to the caller that can handle it. Preserve its cause when adding context. Use a default only when the contract defines that recovery. Reserve panics for explicit policy or violated invariants. An `expect` in production should explain the local fact that makes failure impossible or fatal.
- Check changed public behavior from a dependent crate. Inference, auto traits and feature availability can change even when the declaration looks the same. Keep implementation dependencies out of public signatures unless intended.
- Distinguish overlapping waits from parallel computation. Joined futures can share one thread. For independent CPU work, consider scoped threads or the existing executor within the crate's runtime and version constraints.

Declare the dependency features the crate needs, or gate the code that uses them. Build each affected target and supported feature set. Build a member alone when a sibling could supply a missing feature. `--no-default-features` applies to the selected packages, leaving their dependencies' own defaults to the manifests.

Check what Cargo actually built. `cargo check` skips final code generation and linking. `cargo test --all-targets` skips doctests. Exercise the affected consumer, including published examples. Measure performance under the profile and features users run.

Read each reference that matches the task:

- [Fallibility](references/fallibility.md): designing a fallible public API, deciding whether a panic is acceptable, or changing error context.
- [Cargo contracts](references/cargo-contracts.md): features, workspace structure, Cargo metadata, MSRV, platform gates, or dependency exposure.
- [Public contracts](references/public-contracts.md): public traits, types, bounds, opaque returns, iterators, or downstream compile behavior.
- [Synchronous concurrency](references/sync-concurrency.md): synchronous threads, channels, shared state, worker shutdown, or atomics.
