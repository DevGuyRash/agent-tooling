---
name: java-development
description: >-
  Use for Java source, builds, or tooling: JDK and --release compatibility, collections and equality, exceptions, interruption, executors and virtual threads, and binary compatibility. Excludes framework-only work.
---

# Java Development

Read and apply [Software Foundation](../software-foundation/SKILL.md) once for this task.

Read the build wrapper, toolchain settings, version catalogs and CI to distinguish the compile JDK, `--release` or source and target settings, and supported runtime JDKs. Check module boundaries in `module-info.java` where present.

- Preserve the declared toolchain, plugins and dependencies outside the change. Update generated sources, wrappers and locks through their owning tools.
- Check language and library support on each affected target. A newer compile JDK can expose APIs absent at runtime.
- Check both existing binaries and recompiled callers. Adding an overload can change which method a source call selects.
- Follow the change through implementations, reflection and service loading. Preserve public wire and persistence formats and command behavior.
- Keep ownership of resources, tasks, executors, cancellation, and mutable state explicit.
- Overlap independent blocking calls with the application’s executor or supported virtual threads. Limit access to scarce connections or downstream services at the point of use, even with a thread per task.
- Build and test through the repository's wrapper; an IDE result or a run on an unsupported runtime does not show that the code works.

Read each reference that matches the task:

- [Language and API](references/language-and-api.md): Java semantics, collections, generics, null contracts, equality, streams, public API design.
- [Errors and concurrency](references/errors-and-concurrency.md): exceptions, resources, interruption, executors, futures, virtual threads, parallel streams, shared state.
- [Build and compatibility](references/build-and-compatibility.md): JDK and bytecode compatibility, Maven, Gradle, JPMS, dependencies, generation, packaging.
- [Testing and verification](references/testing-and-verification.md): JUnit or TestNG, focused tests, analyzers, integration tests, release verification.
