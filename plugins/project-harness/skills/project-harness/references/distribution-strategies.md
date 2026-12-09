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

Track a regular file named `project-harness.package.json` at the repo root. Target names pair `linux`, `windows`, or `macos` with `x86_64` or `aarch64`. Every target requires a repo-owned `recipe` and at least one output across its optional `binaries` and `artifacts` lists.

The recipe receives one argument: a fresh, absolute staging directory. It must stage exactly what the target declares:

- `binaries`: executable basenames at the staging root, with `.exe` added to filenames for Windows. The harness checks executable images and puts them in `bin/` inside the ZIP.
- `artifacts`: exact, portable file paths relative to staging, such as `wheels/demo_tool-1.2.3-py3-none-any.whl`. Only directories that lead to declared files are allowed. Use distributable paths such as `wheels/` or `bundle/`; do not stage into `dist/`, `build/`, or `node_modules/`. There are no globs, directory-only entries, or automatic picks from caches or previous archives. Each artifact goes under `artifacts/<path>` as a data file (mode 0644).
- For repo files shared across packages, declare each file with `--package-file` instead of copying it into staging.

#### An executable package

For a Windows x64 CLI, declare the following:

```json
{"cross":{"windows-x86_64":{"recipe":"stage-windows","binaries":["demo"]}}}
```

Add this recipe to the repo's root Justfile. Supply the script that builds for Windows x64 and writes `demo.exe` into the supplied directory.

```just
# Build the Windows x64 executable into the supplied staging directory
stage-windows stage:
    ./scripts/build-windows-x86_64 {{quote(stage)}}
```

#### An artifact-only package

For a pure-Python project named `demo-tool` at version 1.2.3 whose build produces `demo_tool-1.2.3-py3-none-any.whl`, declare only the wheel. Here `linux-x86_64` is the intended delivery target, not a claim that the wheel is architecture-specific.

```json
{"cross":{"linux-x86_64":{"recipe":"stage-wheel","artifacts":["wheels/demo_tool-1.2.3-py3-none-any.whl"]}}}
```

With `build` and the project's build dependencies installed in the active Python environment, stage the wheel directly:

```just
# Build the declared wheel into the supplied staging directory
stage-wheel stage:
    python -m build --wheel --no-isolation --outdir {{quote(stage + "/wheels")}}
```

Keep the declared filename in sync with the wheel the project builds. This produces a ZIP containing the wheel at `artifacts/wheels/demo_tool-1.2.3-py3-none-any.whl`, not an executable or a replacement wheel.

#### Enable and run

Run `update <repo> --native-package`. If the existing Justfile is preserved, merge the `package` recipe from `.local/harness/render/justfile` into that file; do not create a second Justfile with a different spelling. From the repo root, run `just package target=windows-x86_64` or `just package target=linux-x86_64` as declared. The result is `dist/packages/cross-<target>.zip`.

#### Reuse a declaration for native packaging

On Linux x86-64, if the wheel project above has no automatic native executable plan, both commands run `stage-wheel`; only the outer ZIP name differs:

- `just package target=linux-x86_64` writes `dist/packages/cross-linux-x86_64.zip`.
- `just package target=native` (or just `just package`) writes `dist/packages/native-linux-x86_64.zip`.

A working built-in native plan always takes precedence. A blocked or failed built-in plan is not retried with a staging recipe. If there is no automatic plan and no manifest entry for the exact host, the native invocation fails rather than choosing another target.

The declared recipe runs when its target is requested by name, or when native packaging selects it as described above. It is ordinary repo code, not sandboxed, so run it only from a checkout you trust. Packaging does not automatically alter CI or release workflows, inspect artifact contents, or check wheel ABI compatibility. Smoke-test the output on the target before promising support.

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
