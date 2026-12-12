---
name: c-development
description: "Use for C source, build-classified headers, or tooling: ownership, bounds, undefined behavior, threads, ABI, and errors. Excludes C++-only work."
---

# C Development

Read and apply [Software Foundation](../software-foundation/SKILL.md) once for this task.

Check the actual compile commands for language mode, extensions and warning policy. Keep the supported compiler and target matrix, ABI and allocator conventions. A header’s callers decide which languages it must support.

- Check language overrides even for a `.c` file. For `.h` files, follow the includers and linkage declarations. Compile a shared interface as both C and C++.
- Each resource has one identifiable owner and one release contract, with allocation and deallocation families paired; where types cannot say so, document whether a parameter or returned pointer is borrowed, transferred, retained, nullable, counted, or NUL-terminated.
- Initialize state before any failure path can inspect or release it, release partially acquired resources through a single cleanup path (`goto cleanup` included) where that makes them visibly correct, and let control flow and local state prevent reuse after transfer or release.
- Validate sizes before allocation, multiplication, addition, narrowing, pointer movement, and indexing; a successful allocation does not prove the size calculation valid.
- Signedness, integer promotions, shifts, overflow, and sentinel conversions are semantic decisions.
- Byte counts stay distinct from element counts, the terminating NUL is counted only where the representation requires one, and each length-aware operation truncates and terminates as the code requires on every target.
- Check return values that affect correctness. Save `errno` when the API makes it significant, before another call can change it. On failure, leave outputs and owned resources in their promised state and propagate the status or roll back as required.
- Assume nothing about pointer width, `char` signedness, alignment, byte order, structure padding, or atomic lock-freedom; fixed-width integers are for exact-width external representations, not a replacement for natural size types.
- Compiler extensions, pragmas, attributes, packed layouts, VLAs, and platform APIs follow the declared target matrix; compile every impacted target and configuration available, C++ consumers of a shared header included.
- Reference counting, global singletons, and wrapper layers need a real ownership problem.
- For independent I/O, use the project’s thread or readiness model. With nonblocking descriptors, handle partial transfers and readiness changes. Define which thread closes each descriptor.
- Tests reach the empty, maximum, malformed, partial-failure, allocation-failure, aliasing, and cleanup cases the change touches; run configured static analysis, sanitizers, and fuzzers on high-risk paths, knowing a clean run samples behavior and does not prove undefined behavior absent.

Read [ownership and undefined behavior](references/ownership-and-undefined-behavior.md) for pointer arithmetic, allocation, buffers, ownership transfer, concurrency, parsing, or suspected undefined behavior, and [ABI and portability](references/abi-and-portability.md) for public headers, FFI, shared libraries, struct layout, wire or file formats, or compiler and OS portability.
