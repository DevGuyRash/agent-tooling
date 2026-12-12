---
name: kotlin-development
description: >-
  Use for Kotlin source, builds, or tooling: null safety, data classes and collections, coroutines, Flow, cancellation, Java interop and binary compatibility, and Multiplatform source sets. Excludes Android-only work with no Kotlin changes.
---

# Kotlin Development

Read and apply [Software Foundation](../software-foundation/SKILL.md) once for this task.

Kotlin code fits what the repository declares in its Gradle or Maven wrapper, version catalogs, convention plugins, and CI, including the Kotlin, language and API, plugin, JVM toolchain and target, Java, and platform versions, none of which is inferred from local installations. It follows the repository's source-set boundaries, null conventions, coroutine ownership, and Java interop patterns.

- Kotlin, Gradle, plugins, targets, and dependencies stay as declared unless the task requires a change; generated code, wrapper files, lock files, and published API dumps change only through the tools that own them.
- Code lives in the source set that owns its behavior and uses only language, standard-library, and compiler features that every target it compiles for has, whether JVM, JavaScript, Native, Wasm, or several through Multiplatform.
- Public contracts, serialization, reflection, Java signatures, generated names, and binary behavior that consumers use stay as they are unless the request changes them.
- Callers rely on Kotlin's JVM signatures, default-argument stubs, parameter names in named calls, and public inline bodies, not only on source.
- Trace a changed API through its Java and other platform callers, library consumers, reflection and serialization use, and the owner of the coroutine scopes it touches.
- Preserve caller-visible nullability, ownership, mutability, blocking and dispatch behavior. In suspending code, `runCatching` and broad catches also catch `CancellationException`. Propagate caller cancellation before retrying or returning a fallback.
- Use the caller’s coroutine scope and the failure policy the operation needs. For independent suspending calls, bound access to the shared resource. Choose a dispatcher supported by the source set and workload. A coroutine alone promises no parallel execution.
- Build and test through the repository's wrapper; IDE analysis is not evidence of behavior, and compiling one target or testing on one platform does not show that the others work.

Read each reference that matches the task:

- [Language and API](references/language-and-api.md): Kotlin semantics, types, collections, equality, extension functions, API design.
- [Coroutines and interop](references/coroutines-and-interop.md): null boundaries, coroutines, cancellation, Java and JVM interop, Multiplatform behavior.
- [Build and compatibility](references/build-and-compatibility.md): compiler and target compatibility, Gradle or Maven, source sets, dependencies, generation, packaging.
- [Testing and verification](references/testing-and-verification.md): kotlin.test, JUnit or Kotest, coroutine tests, analyzers, API checks, release evidence.
