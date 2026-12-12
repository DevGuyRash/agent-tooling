---
name: kotlin-development
description: >-
  Use for Kotlin source, builds, or tooling: null safety, data classes and collections, coroutines, Flow, cancellation, Java interop and binary compatibility, and Multiplatform source sets. Excludes Android-only work with no Kotlin changes.
---

# Kotlin Development

Read and apply [Software Foundation](../software-foundation/SKILL.md) once for this task.

Read the build wrapper, convention plugins, version catalogs and CI for the Kotlin compiler, language and API levels. Check each source set's supported platforms. For JVM code, distinguish the build JDK from the target and Java compatibility level.

- Keep the declared toolchain, plugins and dependencies outside the change. Update generated sources, wrappers, locks and API dumps through their owning tools.
- Place code in the source set that owns it. Verify common code against every platform that compiles it.
- Check binary signatures, generated JVM names and default-argument stubs. Named calls use parameter names. Existing clients can retain copies of public inline bodies.
- Follow a changed API into Java and other platform callers, reflection, serialization and the scopes that own the work.
- Preserve caller-visible nullability, ownership, mutability, blocking and dispatch behavior. In suspending code, `runCatching` and broad catches also catch `CancellationException`. Propagate caller cancellation before retrying or returning a fallback.
- Use the caller’s coroutine scope and the failure policy the operation needs. For independent suspending calls, bound access to the shared resource. Choose a dispatcher supported by the source set and workload. A coroutine alone promises no parallel execution.
- Build and test through the repository's wrapper; IDE analysis is not evidence of behavior, and compiling one target or testing on one platform does not show that the others work.

Read each reference that matches the task:

- [Language and API](references/language-and-api.md): Kotlin semantics, types, collections, equality, extension functions, API design.
- [Coroutines and interop](references/coroutines-and-interop.md): null boundaries, coroutines, cancellation, Java and JVM interop, Multiplatform behavior.
- [Build and compatibility](references/build-and-compatibility.md): compiler and target compatibility, Gradle or Maven, source sets, dependencies, generation, packaging.
- [Testing and verification](references/testing-and-verification.md): kotlin.test, JUnit or Kotest, coroutine tests, analyzers, API checks, release evidence.
