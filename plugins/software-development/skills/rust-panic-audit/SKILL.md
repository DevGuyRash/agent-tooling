---
name: rust-panic-audit
description: "Use to audit direct panic surfaces (unwrap, expect, panic macros, indexing, arithmetic) in a Rust scope that a request or policy names, such as hostile-input, embedded, FFI, or high-availability boundaries. Compose with rust-development; exclude routine review."
---

# Rust Panic Audit

Read and apply [Software Foundation](../software-foundation/SKILL.md) once for this task.

Audit the named direct panic surfaces. Preserve the policy's package, features, targets, toolchain and lints. A consumer build and a policy audit can require different selections. Use Cargo's defaults where the owner left them in force.

Before running the audit, account for build scripts and procedural macros. For trusted code that must leave the source untouched, work in a disposable copy. Untrusted build code needs an approved isolation boundary. A worktree alone cannot contain it. If those conditions are unavailable, report the blocked scope without running the build.

Use `core` for direct unwrap, expect and explicit panic-family constructs. `strict-boundary` adds supported indexing, slicing, arithmetic and result-return lints plus production assertion candidates.

```text
python3 <skills-file-root>/scripts/panic_audit.py \
  --manifest-path <Cargo.toml> \
  --profile core|strict-boundary \
  [--workspace] [--package <name> ...] [--all-targets] \
  [--no-default-features] [--all-features | --features <csv>] \
  [--target <triple>] [--timeout-seconds <seconds>] \
  [--max-command-output-bytes <bytes>] [--json]
```

Pass a member's manifest when auditing that member. The runner supports Cargo's default targets or `--all-targets`. For a narrower selector such as `--lib`, run the exact Cargo and Clippy commands directly. Do the same if Python 3 is unavailable. Mark the supplemental lexical pass incomplete in either case. Even with all targets selected, it excludes conventional root test and fixture directories and definitely test-only items.

Interpret the exit status before reporting.

- `0` means the requested direct checks completed with no findings.
- `1` means compiler findings or lexical candidates need review.
- `2` means incomplete evidence. Identify the blocked check. After a timeout or output limit, resolve the cause or deliberately adjust the bound and rerun the same scope. A narrower pass leaves the original question open.

Use [interpretation and residual risk](references/interpretation-and-residual-risk.md) to assess unavailable lints, intentional exceptions, execution effects and boundary claims. Separate compiler diagnostics from text matches. Review the invariant behind any suppression. Report the profile, exact scope, findings, remaining gaps and observed workspace effects. Even a clean audit cannot establish freedom from panics.
