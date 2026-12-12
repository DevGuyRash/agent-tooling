---
name: csharp-development
description: >-
  Use for C# source, projects, or .NET tooling: nullable references, records and equality, exceptions, disposal, async/await, cancellation, channels, multi-targeting, and NuGet. Excludes ASP.NET- or EF-only work.
---

# C# Development

Read and apply [Software Foundation](../software-foundation/SKILL.md) once for this task.

C# code fits what the repository declares in its `global.json`, solution and project files, `Directory.Build.*`, `Directory.Packages.props`, NuGet configuration, and CI, including the SDK, target frameworks, C# language version, nullable context, implicit usings, and runtime identifiers, none of which is inferred from the installed SDK. It follows the repository's namespace, nullability, exception, disposal, async, dependency, and construction patterns, and keeps the source, binary, behavioral, and serialization contracts of what the code is: an application, a tool, an internal assembly, or a published library.

- The SDK, language version, target frameworks, packages, and analyzers stay as declared unless the task requires a change; generated code, lock files, central package files, and API baselines change through the process that owns each.
- Use only language features and BCL APIs that every supported target framework and runtime has.
- Public contracts and the serialization, reflection, COM and native, configuration, and generated contracts consumers use stay as they are unless the request changes them.
- Callers rely on C# binary signatures, optional-parameter defaults compiled into their call sites, and parameter names used as named arguments, not only on source.
- Trace a changed API through its implementations, callers, reflection and dependency-injection use, native and platform use, and async and concurrency ownership.
- Keep ownership of disposable resources, tasks, cancellation, synchronization, and mutable state explicit.
- Propagate async calls where the API permits. If a signature must stay synchronous, prefer a supported synchronous path. Check thread affinity, deadlock and starvation before bridging. Blocking on `Task.Run` still occupies the caller’s thread.
- For bounded fan-out, acquire a shared permit before starting the operation or use an appropriately limited `Parallel.ForEachAsync` where supported. `Task.WhenAll` observes a group without limiting admission or cancelling siblings.
- Reuse connections through a long-lived `HttpClient` or clients from `IHttpClientFactory`. DNS changes are picked up on new connections. Where addresses rotate, choose a suitable connection lifetime or handler rotation policy supported by the target.
- Restore alone, IDE analysis, or a build of one target framework does not show that every supported target builds and passes, or that the configured trimming and AOT checks hold.

Read each reference that matches the task:

- [Language and API](references/language-and-api.md): C# semantics, nullable references, values, records, equality, LINQ, API design.
- [Exceptions, async, and concurrency](references/exceptions-async-and-concurrency.md): exceptions, disposal, tasks, cancellation, synchronization, concurrent state.
- [Projects and compatibility](references/projects-and-compatibility.md): SDK and MSBuild compatibility, projects, target frameworks, NuGet, generation, packaging.
- [Testing and verification](references/testing-and-verification.md): xUnit, NUnit, or MSTest, focused tests, analyzers, API checks, release evidence.
