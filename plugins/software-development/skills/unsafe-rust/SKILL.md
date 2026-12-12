---
name: unsafe-rust
description: "Use for unsafe Rust contracts, raw access, initialization, FFI and layout, unsafe traits or attributes, pin projection, unchecked thread safety, inline assembly and target features. Exclude safe-only borrowing, atomics and ordinary panic audits."
---

# Unsafe Rust

Read and apply [Software Foundation](../software-foundation/SKILL.md) once for this task.

First try to express the invariant with safe ownership or a checked API. A borrow error calls for a lifetime or ownership decision. For a proposed speedup, measure the safe path first. Use `unsafe` only for the operation that needs it.

At the boundary, distinguish imposing an obligation from discharging one. Document what callers and implementors must guarantee, including on private interfaces. Put public obligations in the API's safety documentation. For each unsafe operation, implementation, declaration or attribute, connect its preconditions to the facts that establish them in a nearby `SAFETY` comment. Keep validation and ordinary control flow safe. Follow the project's explicit-block and lint policies, including inside `unsafe fn`.

Check the exact contract of each pointer operation. Establish allocation, range, alignment, validity, lifetime and aliasing before forming a reference. Even a zero-length slice requires a non-null, aligned pointer. Keep raw access and lifetime choices inside the layer that can justify them.

Try to invalidate the argument using only the safe API. Consider partial construction, panic, reentrant calls, concurrent teardown and a caller that forgets a guard. Safe Rust can skip destructors. If any safe sequence can break the invariant, change the interface or its implementation before exposing it.

Exercise the safe boundary, including inputs that must be rejected before raw access. Use Miri, sanitizers, concurrency models or target tests where applicable. Investigate a finding against the operation's contract. An experimental model can expose a problem without defining the language, and a clean run covers only the executions it observed.

Use the references for the hazards involved. A foreign callback with concurrent teardown brings together FFI and concurrency.

- [Pointers, validity, and initialization](references/pointers-validity-and-initialization.md): raw pointers, manual allocation or ownership, `MaybeUninit`, `UnsafeCell`, volatile access, or pointer and address conversion.
- [FFI and layout](references/ffi-and-layout.md): crossing an ABI, or `repr`, unions, variadics, callbacks, unsafe attributes, inline assembly, intrinsics, or target features.
- [Pinning and concurrency](references/pinning-and-concurrency.md): pin projection, self-reference, atomics, lock-free code, unsafe `Send` or `Sync`, or a thread-affine owner.
