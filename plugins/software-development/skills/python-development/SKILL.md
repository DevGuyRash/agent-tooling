---
name: python-development
description: >-
  Use for Python source, stubs, or pyproject tooling: typing, imports, exceptions, resources, asyncio, threads, processes, and subprocesses. Excludes conceptual Q&A, throwaway one-liners, and publication-only work.
---

# Python Development

Read and apply [Software Foundation](../software-foundation/SKILL.md) once for this task.

Identify supported interpreters from `pyproject.toml` and CI. Use the repository’s dependency and lockfile workflow, formatter, linter, type checker and test runner.

- Use only syntax and standard-library APIs that the declared minimum interpreter supports.
- The package manager, layout, formatter, type checker, test framework, and minimum Python version change only when the request changes them.
- Imports stay acyclic and follow the existing package dependency direction; a module-level import cycle runs code against a partially initialized module.
- Check imports, keyword calls, exceptions and sync or async behavior from a consumer. Preserve iterator and context-manager timing. Frameworks may inspect descriptors, decorator metadata, annotations and registrations. Keep stubs and `py.typed` aligned with the installed package.
- Replace repeated membership scans with a set or dictionary only when values are hashable and the required equality, multiplicity and ordering survive.
- For large inputs, check what stays live across each yield. A generator can retain its source, a growing buffer or an open file. Unbounded `read()`, `readlines()` and `list()` can materialize the entire input.
- Overlap independent waits using tasks or workers suited to the caller. Move blocking calls off an event loop. Check interpreter, serialization and startup costs before choosing threads or processes for computation.
- Bound submissions as well as execution. A semaphore inside each coroutine can still leave a task per input in memory. For large streams use bounded workers or a submission window such as `Executor.map(buffersize=...)` on Python 3.14+.
- The interpreter lock is no synchronization contract.
- Identify the owner of each open file, connection, task and process, including after early exit from iteration.
- Check what a context manager actually closes. A `sqlite3.Connection` context manages the transaction and leaves the connection open. Close owned connections separately.
- After cancellation or a timeout, establish what stopped. A timed `Thread.join()` returns `None` even when the thread is alive. Check `is_alive()` before releasing shared state.
- Catch an exception only where the code can recover, translate it, add boundary context, or clean up.
- A translated exception keeps its cause through `raise ... from`.
- A bare `except` or `except BaseException` also catches cancellation and interpreter exit.

Read each reference that matches the task:

- [Project and verification](references/project-and-verification.md): dependencies, environments, project metadata, tool configuration, tests, supported versions.
- [Types and APIs](references/types-and-apis.md): annotations, public signatures, imports, protocols, data models, decorators.
- [Errors, resources, and concurrency](references/errors-resources-and-concurrency.md): exceptions, cleanup, context managers, subprocesses, threads, processes, async code, cancellation, task lifetimes.
