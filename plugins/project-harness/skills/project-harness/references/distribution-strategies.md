# Distribution Strategies

Load this file when the question is really about distribution policy, not just syntax.

The right answer depends on who consumes the repo, how often outputs change, and how much git history growth you can tolerate.

## Strategy 1: Source only

Shape:

- source code only
- no committed `dist/`
- users bootstrap or build locally

Best for:

- libraries
- early-stage repos
- teams where every user already has the toolchain

Recommended harness:

- architecture: `general` or `local-dist`
- dist storage: `none`
- CI mode: `just` or `direct`

## Strategy 2: Commit `dist/` in normal git

Shape:

- source plus committed outputs
- clone-and-run is the goal

Best for:

- personal tooling
- config repos
- small internal utilities
- small agent-skill binaries

Tradeoff:

- git history accumulates every binary revision
- repo cloning stays simple, but history and fetch size grow over time

Recommended harness:

- architecture: `committed-dist` or `cross-os-dist`
- dist storage: `git`

## Strategy 3: Commit `dist/` but track it with Git LFS

Shape:

- `dist/` stays part of the repository contract
- payloads move out of normal git blob history

Best for:

- clone-and-run repos whose outputs have become too large or too noisy for normal git
- small-team repos that still want committed deliverables

Tradeoff:

- consumers need Git LFS support when interacting with the repo normally
- archive/download expectations must be checked carefully
- bandwidth/storage policy starts to matter

Recommended harness:

- architecture: `committed-dist` or `cross-os-dist`
- dist storage: `git-lfs`

## Strategy 4: CI artifacts or Release assets only

Shape:

- repository stays source-first
- CI builds and uploads outputs

Best for:

- open-source CLIs
- public repos
- multi-platform releases
- large or fast-changing binaries

Tradeoff:

- clone-and-run is gone unless a bootstrap step downloads artifacts
- more CI/release plumbing is required

Recommended harness:

- architecture: `general` or `local-dist`
- dist storage: `artifacts`
- add the cross-OS overlay when binaries are a deliverable

## Cross-OS notes

For Linux, Windows, and macOS outputs, decide these from the evidence first:

- do all three belong in the repo, or only in CI artifacts?
- is macOS arm64 enough, or is macOS x64 also required?
- do native-per-runner builds suffice, or is explicit cross compilation needed?

Prefer native-per-runner builds for the first version of the harness. Cross compilation is a follow-on concern and should be introduced only when the repo already has a proven target matrix.

### Package one declared cross target

For example, to ship a Windows x64 CLI from a different host:

1. Track a regular file named `project-harness.package.json` at the repo root:

   ```json
   {"cross":{"windows-x86_64":{"recipe":"stage-windows","binaries":["demo"]}}}
   ```

2. Provide the staging recipe in the repo's root Justfile. The script below is yours to supply; it uses your toolchain to build for Windows x64 and writes `demo.exe` directly inside the directory it receives.

   ```just
   # Build the Windows x64 executable into the supplied staging directory
   stage-windows stage:
       ./scripts/build-windows-x86_64 {{quote(stage)}}
   ```

   That one argument is a fresh, absolute directory. Stage exactly the declared binaries, with the `.exe` suffix for Windows. Do not copy runtime data into staging: declare each repo-relative data file with `--package-file` to include it in both native and cross ZIPs.

3. Run `update <repo> --native-package`. If the existing Justfile is preserved, merge the `package` recipe from `.local/harness/render/justfile` into that file; do not create a second Justfile with a different spelling. From the repo root, run `just package target=windows-x86_64`. The result is `dist/packages/cross-windows-x86_64.zip`.

The declared recipe is ordinary repo code and runs only when you explicitly package its cross target. The harness validates the archive inputs and checks executable headers; it does not sandbox the recipe. Run it only from a checkout you trust.

Target names pair `linux`, `windows`, or `macos` with `x86_64` or `aarch64`. Declare only combinations the project actually builds. A produced ZIP is not proof its executable runs on the target; smoke-test it on that OS/architecture before promising support.

## Heuristics by project type

### Single-user or tiny team

Bias toward simplicity:

- committed outputs are often okay
- repo growth is usually less painful than extra infrastructure

### Internal multi-repo team tool

Bias toward balance:

- small outputs may still live in git
- larger outputs usually justify Git LFS or artifacts

### Public open-source project

Bias toward source-first history:

- artifacts or releases are usually better than committed binaries
- CI minutes/storage and release ergonomics matter more than clone-and-run

## History-growth rule of thumb

As binary size and update frequency rise, prefer this progression:

- `git`
- `git-lfs`
- `artifacts`

Move to a later option only when the repo shows the earlier one failing.
