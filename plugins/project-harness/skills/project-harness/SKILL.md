---
name: project-harness
description: >-
  Detects repo languages, frameworks, task runners, distribution shape, and CI
  surface, then scaffolds or updates a repo-level harness: justfile, GitHub
  Actions CI/dist workflows, .gitignore/.gitattributes support files, and
  local state under .local/harness/. Use when the task involves:
  (1) Bootstrapping a new or existing repo with a standardized command surface,
  (2) Creating or updating a justfile with build, test, lint, fmt, ci, dev,
  or dist recipes, (3) Scaffolding GitHub Actions CI or distribution workflows,
  (4) Configuring .gitignore, .gitattributes, or Git LFS for a project,
  (5) Standardizing or updating a project command surface without rewriting
  build system internals, or (6) Any task requiring repo-level harness
  scaffolding or project command surface management.
license: MIT
metadata:
  author: DevGuyRash
  version: "2.6.2"
  category: development
compatibility: >-
  Requires Python 3.11+ to run the bundled CLI. Optional: just, git, git-lfs,
  gh, Docker, and language-specific toolchains. Works best on Linux, macOS,
  and Windows when bash, Git Bash, or WSL is available for POSIX-shell recipes.
---

# Project Harness

Create or update a repo-wide command harness, leaving the repo's package manifests, lockfiles, and build internals as they are.

Answer questions like:

- how should this repo expose bootstrap, build, test, lint, fmt, ci, dev, and dist?
- should `dist/` stay local, be committed, be tracked with Git LFS, or come only from CI?
- should CI call `just ci`, mirror commands directly, or stay off until the repo is better defined?
- how should a monorepo expose both per-component and aggregate recipes?
- when should a contributor-heavy repo split CI into stable `lint`, `test`, and `build` jobs?
- how should a repo with no existing examples still get a usable starting harness?

## What this skill owns

You own the repo-level wrapper surface:

- `justfile`
- `.github/workflows/ci.yml`
- `.github/workflows/release-cross-os.yml`
- `githooks/pre-push` when the selected architecture uses committed dist outputs
- `.gitignore` additions related to `.local/` and `dist/`
- `.gitattributes` managed section with broad text/EOL and binary defaults, plus `dist/**` Git LFS tracking when selected
- `.local/harness/state.json`
- `.local/harness/render/*` candidate files

Leave these unchanged:

- `Cargo.toml`
- `package.json`
- `pyproject.toml`
- `pom.xml`
- `go.mod`
- existing build manifests in general

Leave governance enforcement such as required checks, CODEOWNERS reconciliation, review policy, and branch/ruleset policy to repository policy plus native host tooling such as `git`, `gh`, and official GitHub or GitLab integrations.

Repo-owned Git hooks are a local convenience overlay, not the authoritative enforcement surface. Keep CI and branch governance authoritative even when you emit `githooks/pre-push` and a `hooks-install` recipe.

## Justfile quality bar

The generated `justfile` is a user interface, not just a dump of commands.

WHEN you generate a public recipe THEN you SHALL place a one-line description comment directly above it. WHEN the recipe is scoped to a component, platform, or distribution surface THEN you SHALL name that scope in the description. WHEN the repo has non-obvious operational surfaces such as packaging, dist refresh, hooks, or Docker workflows THEN you SHOULD add a short header comment block with two or three example invocations.

Preferred description style:

- one line
- outcome-first
- precise about scope and side effects
- written so it still reads cleanly in `just --list`

Good examples:

- `# Install dependencies, tooling, and local prerequisites for normal development`
- `# Compile only crates/render-table in the default build profile`
- `# Compile release outputs and stage them into dist/ for local packaging`
- `# Remove staged dist payloads without touching source files`

Weak examples:

- `# Run linters`
- `# Build the project`
- `# Clean`

## Default workflow

1. Detect the repo shape.

```bash
python <skills-file-root>/scripts/project_harness.py detect /path/to/repo --pretty
```

2. Choose the command and CI axes:

- architecture: `general`, `local-dist`, `committed-dist`, or `cross-os-dist`
- dist storage: `none`, `git`, `git-lfs`, or `artifacts`
- CI mode: `none`, `just`, or `direct`
- CI shape: single-job direct CI by default, with `--ci-layout split` as an opt-in contributor-scale overlay
- change detection: `none` by default, with `--change-detection git-diff` as an opt-in build-lane overlay for split direct CI
- path filters: manual opt-in only when component ownership is explicit

3. Preview candidate files without touching managed targets.

```bash
python <skills-file-root>/scripts/project_harness.py render /path/to/repo --pretty
```

4. Apply the managed update.

```bash
python <skills-file-root>/scripts/project_harness.py update /path/to/repo --pretty
```

`update` writes managed files by default. Use `render` when you want a dry preview.

5. Bootstrap or run through the harness.

```bash
python <skills-file-root>/scripts/project_harness.py bootstrap /path/to/repo
python <skills-file-root>/scripts/project_harness.py run /path/to/repo test
python <skills-file-root>/scripts/project_harness.py doctor /path/to/repo --pretty
```

## Default decision rules

### When the repo already has a clear build surface

Detect and mirror it first.

Examples:

- package scripts -> generate matching `just` recipes
- Cargo binaries -> generate `build`, `release`, and dist staging candidates
- Makefile or Taskfile -> preserve them, map canonical targets where obvious
- monorepo/workspace -> emit both per-component recipes and aggregate top-level recipes

Also generate recipe descriptions that explain what each recipe does, not just its canonical name.

### When the repo has **no** examples

Generate a minimal canonical harness with placeholder recipes and a comment block that explains what to replace.

Default behavior for no-example repos:

- generate a `justfile`
- keep CI at `none` unless manifests name the setup
- leave distribution mode at `general` unless the repo already shows binary/dist intent
- store decisions and warnings in `.local/harness/state.json`
- include recipe descriptions plus a short header block that shows how the placeholder harness is meant to be used

Load `<skills-file-root>/references/generic-harnesses.md` for the full no-example policy. Load `<skills-file-root>/references/extrapolation-protocol.md` when you need the full detect -> infer -> render protocol for partially explicit repos.

## Distribution choices

Use three separate questions.

### 1) Architecture

- `general`: command wrapper only, no dist section
- `local-dist`: stage artifacts into ignored `dist/`
- `committed-dist`: keep `dist/` in git for clone-and-run workflows
- `cross-os-dist`: stage per-platform outputs into `dist/<os>-<arch>/`

### 2) Dist storage

- `none`: there is no committed dist story yet
- `git`: keep `dist/` in normal git history
- `git-lfs`: keep `dist/` committed but move payloads out of normal git blobs
- `artifacts`: prefer CI artifacts or release assets instead of committed outputs

### 3) Release overlay

The generated cross-OS workflow is an artifact-oriented overlay. For true GitHub Release assets, start from `<skills-file-root>/assets/workflow-release-assets-cross-os.yml.tpl`.

### Local native ZIP (opt-in)

Use `render <repo> --native-package` to preview, or `update <repo> --native-package` to add `just package target=native`. This selection persists until `--no-native-package`; disabling it leaves existing archives untouched. Package-related updates and later refreshes preserve edited or unverified existing Justfiles. Review the candidate at `.local/harness/render/justfile` and merge recipe changes manually when the generator reports a candidate-only update. For a purely local first setup you can also choose `--architecture general --ci-mode none --no-release-overlay`.

When Project Harness has a built-in native plan, the recipe builds the detected Go and Rust executables into private temporary paths and writes them under `bin/` inside `dist/packages/native-<os>-<arch>.zip`. It needs Bash, Python 3.6+, and the planned build tools on `PATH`. It does not run `just dist` or read prior staged outputs. Failed builds leave the previous archive intact. The recipe only replaces an existing ZIP marked as Project Harness-managed in its ZIP comment. The default payload is executable-only. Use a repo-owned recipe for generated assets, custom build steps, or ambiguous output names. Existing dist and workflow policies continue to apply independently.

Both native and declared-target archives use Deflate when Python's optional `zlib` is available. Otherwise they store the same entries uncompressed. Neither mode requires a separate archive tool.

When there is no automatic native executable plan, `target=native` can instead use the staging recipe declared for the current machine's exact `<os>-<arch>` in `project-harness.package.json`. It writes the same `native-<os>-<arch>.zip` name. An absent host declaration, a blocked automatic plan, or a failed automatic build stops packaging; it never selects a different target or tries a different recipe.

To include individual distributable runtime files, use `update <repo> --native-package --package-file "share/app/banner note.txt"`. Repeat `--package-file` to set the complete list. Later refreshes retain it; `--clear-package-files` resets it. The recipe copies each file to the same relative archive path with mode 0644. It reads only declared regular files, before building, and refuses glob patterns, hidden/local or credential-like paths, symlinks, and extract-path collisions. A missing or unsafe file leaves the previous ZIP intact. These path safeguards are not a secret scanner; declare only files intended for distribution.

Flat dist modes (`local-dist`, `committed-dist`) reserve `dist/packages` for archives, so the package recipe refuses a binary named `packages` or a portable case/Unicode alias; ordinary `just dist` is unchanged. `general` and `cross-os-dist` do not have this collision. Existing `just clean-dist` removes the whole `dist/` tree, including archives, in flat modes. In `cross-os-dist` it removes only the current platform's staged directory; `general` does not generate `clean-dist`.

### Explicit cross-target ZIP (same opt-in)

With `--native-package` selected, a tracked `project-harness.package.json` at the repo root can map a target to a repo-owned staging recipe and its exact outputs. A target can package executables, artifacts such as a Python wheel or Node bundle, or both. Run `just package target=windows-x86_64` for a declared target; the harness does not infer a build command, inspect package compatibility, or fall back to native. See [Distribution Strategies](references/distribution-strategies.md#package-one-declared-cross-target) for both setups.

## CI choices

- `none`: do not generate CI yet
- `just`: CI installs toolchains plus `just`, runs `just bootstrap`, then `just ci`
- `direct`: CI installs toolchains, runs bootstrap steps directly, then explicit checks; contributor-heavy repos may opt into stable `lint`, `test`, and `build` jobs

Use `direct` for monorepos, matrices, or polyglot repos. Use `just` for smaller repos where `just ci` should stay the source of truth. Use split direct CI only when the user or stored selection chose it and stable per-job checks outweigh a single `ci` check surface. Keep change detection at `none` unless the repo has an expensive, distinct `build` lane worth gating. The generated `git-diff` overlay targets split direct CI only. Keep path filters manual and explicit; do not infer them unless the repo truly has stable ownership boundaries.

Load `<skills-file-root>/references/ci-workflows.md` for workflow quality rules, runner notes, contributor-scale guidance, governance boundaries, and open-source versus private-repo tradeoffs.

When examples do not match the repo exactly:

- explore the actual repo first
- infer from strong signals before weak ones
- prefer generated defaults when the evidence supports them
- prefer placeholders, candidate renders, or `none` when the safety boundary is unclear
- treat example-only assets as patterns, not as repo truth
- detect broadly, but only promote runnable repo-owned surfaces into generated recipes and workflows
- leave weak nested surfaces in notes and state instead of turning them into decorative scaffolding

## Existing-file policy

`update` overwrites only absent or managed files; for an unmanaged target it writes a candidate under `.local/harness/render/` and leaves the target as it is.

`.gitattributes` is managed by section instead of by whole file. WHEN you update `.gitattributes` THEN you SHALL preserve human-authored rules outside the project-harness managed section. WHEN `.gitattributes` already exists without a project-harness section THEN you SHALL insert the managed section after leading comments and blank lines so later repo-specific rules can override the baseline. WHEN `.gitattributes` already contains a project-harness section THEN you SHALL replace only that section.

Load `<skills-file-root>/references/existing-files.md` before changing a repo with an existing `justfile`, workflow set, or custom dist layout.

## References to load on demand

Load these only when relevant:

- `<skills-file-root>/references/detection.md`
- `<skills-file-root>/references/selection.md`
- `<skills-file-root>/references/distribution-strategies.md`
- `<skills-file-root>/references/generic-harnesses.md`
- `<skills-file-root>/references/extrapolation-protocol.md`
- `<skills-file-root>/references/scenarios.md`
- `<skills-file-root>/references/ci-workflows.md`
- `<skills-file-root>/references/existing-files.md`
- `<skills-file-root>/references/docker-workspaces.md`
- `<skills-file-root>/references/makefile-migration.md`
- `<skills-file-root>/references/state-and-recovery.md`
- `<skills-file-root>/references/language-rust.md`
- `<skills-file-root>/references/language-python.md`
- `<skills-file-root>/references/language-javascript.md`
- `<skills-file-root>/references/language-compiled.md`
- `<skills-file-root>/references/language-other.md`

## Bundled assets

Operational templates:

- `<skills-file-root>/assets/just-general.just.tpl`
- `<skills-file-root>/assets/just-local-dist.just.tpl`
- `<skills-file-root>/assets/just-committed-dist.just.tpl`
- `<skills-file-root>/assets/just-cross-os-dist.just.tpl`
- `<skills-file-root>/assets/workflow-ci-just.yml.tpl`
- `<skills-file-root>/assets/workflow-ci-direct.yml.tpl`
- `<skills-file-root>/assets/workflow-ci-direct-split.yml.tpl`
- `<skills-file-root>/assets/workflow-release-cross-os.yml.tpl`

Generalized examples:

- `<skills-file-root>/assets/just-no-example.just.tpl`
- `<skills-file-root>/assets/workflow-ci-direct-component-paths.yml.tpl`
- `<skills-file-root>/assets/workflow-release-assets-cross-os.yml.tpl`
- `<skills-file-root>/assets/gitattributes-baseline.tpl`

## Bundled scripts

- `<skills-file-root>/scripts/project_harness.py`
- `<skills-file-root>/scripts/validate_skill.py`
- `<skills-file-root>/scripts/selftest_project_harness.py`

## Validation

```bash
python <skills-file-root>/scripts/validate_skill.py <skills-file-root> --pretty
python <skills-file-root>/scripts/validate_skill.py <skills-file-root> --pretty --smoke
```
