---
name: csharp-development
description: >-
  Use for C# source, projects, or .NET tooling: nullable references, records and equality, exceptions, disposal, async/await, cancellation, channels, multi-targeting, and NuGet. Excludes ASP.NET- or EF-only work.
---

# C# Development

Read and apply [Software Foundation](../software-foundation/SKILL.md) once for this task.

Resolve the SDK from `global.json` and the build, then check the effective settings for each affected target framework and runtime. Project files and imported `Directory.Build.*` and `Directory.Packages.props` can change language version, nullable context, implicit usings and package selection. Verify against CI and the project's NuGet sources.

- Preserve build settings, analyzers and dependencies outside the change. Update generated code, lock files and API baselines through their owning tools.
- Check language and BCL support on every affected target.
- Check both existing binaries and recompiled callers. Call sites can embed optional defaults and use parameter names.
- Trace changed signatures through dependency injection, generated code and reflection. Check serialization, configuration, COM and native consumers where relevant.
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
