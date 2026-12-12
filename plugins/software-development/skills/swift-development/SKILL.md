---
name: swift-development
description: >-
  Use for Swift source, SwiftPM packages, or tooling: optionals, errors, value and reference semantics, ARC, async/await, actors, Sendable, and API or ABI compatibility. Excludes Apple-UI-only, signing, and Xcode-project work.
---

# Swift Development

Read and apply [Software Foundation](../software-foundation/SKILL.md) once for this task.

Read `Package.swift`, resolved dependencies, Xcode settings and CI for the tools version, language mode, upcoming features and concurrency checks. Preserve platform floors, availability, library evolution, ABI and Objective-C or C interop where supported.

- Prefer value semantics for independent values and reference identity where shared identity or lifecycle is part of the domain; choose among structs, classes, actors, enums, protocols, generics, and existentials by the semantics required, and keep mutation and visibility as narrow as callers need.
- Optionals express meaningful absence, and `throws` or the repository's result model expresses recoverable failure; handle a failure at the layer that can add actionable context or recover.
- Avoid force unwraps (`!`) and force casts (`as!`) at caller-controlled and environmental boundaries; use them only where a local invariant is reviewable or the repository explicitly treats a violation as programmer error.
- A protocol, type erasure, dependency wrapper, or generic layer needs a real substitution or testing boundary.
- A cross-platform target uses the Foundation framework or Apple-only APIs only where its platform contract provides them.
- Make closure capture and object lifetime explicit where work is retained or escapes, and choose `weak` or `unowned` from actual lifetime guarantees; neither is a universal cycle fix.
- Actor state can change while an isolated method suspends. Recheck assumptions before committing an effect after `await`. Preserve task, continuation and `Sendable` contracts. Propagate cooperative cancellation where the operation must stop.
- Consider `async let` for a fixed set of independent calls or a task group with bounded admission for variable work. Respect actor isolation and avoid blocking cooperative executor threads. Child tasks can share an executor.
- Fix isolation at the owner of the state. Do not use `@unchecked Sendable`, a detached task or an unsafe continuation to silence a diagnostic. If the design needs one, justify how it preserves the relevant safety guarantees.
- Review a public API change for source compatibility, overload resolution, default arguments, protocol conformances, enum exhaustiveness, availability, symbol exposure, and generated Objective-C names; a change to actor isolation, `async`, `throws`, `Sendable`, ownership, or callback execution context is an API change.
- Implementation-only dependencies and platform types stay out of public signatures unless intentionally exposed.
- Compiler diagnostics and strict-concurrency checking do not replace runtime and integration tests.

Read [ownership and concurrency](references/ownership-and-concurrency.md) for ARC cycles, captures, value and reference semantics, async/await, child tasks and task groups, actors, cancellation, `Sendable`, or isolation diagnostics, and [packages, interop, and compatibility](references/packages-interop-and-compatibility.md) for SwiftPM manifests, module or public API changes, availability, library evolution, Objective-C/C interop, or cross-platform builds.
