---
name: cpp-development
description: "Use for C++ source, build-classified headers, or tooling: RAII and lifetimes, templates, undefined behavior, threads and futures, ABI, and errors. Excludes C-only work."
---

# C++ Development

Read and apply [Software Foundation](../software-foundation/SKILL.md) once for this task.

Identify the standard, accepted extensions and compiler and library versions from the build. Keep the project's exception, RTTI, sanitizer and warning settings. Check both source and binary consumers before changing a public interface.

- Follow the language flags in actual compile commands, including for modules. Check each language that includes a `.h` file. Keep C interfaces usable by C callers.
- Values hold independent value-like state and RAII owners hold resources; choose `unique_ptr`, `shared_ptr`, weak observation, or a raw non-owner from the actual ownership graph.
- Use references, pointers, spans, views, and iterators as non-owning vocabulary only where their valid lifetime and nullability are clear; never return or store a view into a temporary, a moved-from object, a reallocated container, or an owner whose lifetime is not tied to the view.
- Interfaces stay narrow and make ownership transfer visible; a move is a state transition whose valid post-move use is documented where callers depend on it.
- Declare `noexcept` only where the operation satisfies it; termination caused by a false declaration is observable behavior.
- Destructors and cleanup paths stay safe during partial construction and stack unwinding where exceptions are enabled.
- For binary consumers, check layout, vtables, calling convention and exported symbols. Inline code, template instantiations and standard-library types can tie clients to a particular build. Keep allocation and release compatible across the boundary and honor its exception policy.
- Prefer standard algorithms and library types where supported and clearer than handwritten control flow; templates, concepts, inheritance, type erasure, and metaprogramming need a variation or constraint boundary that exists now.
- Use the project’s executor or supported threading facilities for independent work. Retain futures and observe failures. Releasing the last reference to work launched with `std::launch::async` can block. Deferred work can remain uninvoked if nobody waits for it.
- Build every impacted configuration and compiler and standard-library variant available, C consumers of a shared header included.
- Tests reach the construction-failure, destruction, copy and move, empty and boundary, iterator and view invalidation, exception or error, and concurrency cases the change touches; run configured static analysis and sanitizers for lifetime, race, and undefined-behavior risks, and treat a clean run as evidence, not proof.

Read [ownership and lifetimes](references/ownership-and-lifetimes.md) for ownership transfer, views, iterators, callbacks, moves, RAII, exceptions, concurrency, or lifetime failures, and [templates, ABI, and build](references/templates-abi-and-build.md) for templates, concepts, public headers or modules, ODR, linkage, shared libraries, ABI, or build configuration.
