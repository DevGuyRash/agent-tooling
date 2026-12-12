---
name: php-development
description: >-
  Use for PHP source, Composer setup, or PHP tooling: types and coercion, public APIs, errors, resources, workers, processes, and security-sensitive input. Excludes framework-only work.
---

# PHP Development

Read and apply [Software Foundation](../software-foundation/SKILL.md) once for this task.

Compare Composer’s PHP and extension requirements, lockfile and `config.platform` with the actual deployment SAPI, loaded extensions and `php.ini`. Follow the existing autoloader, bootstrap and framework lifecycle. Apply PSR or PER conventions where the project adopts them.

- Use only syntax and APIs the declared minimum PHP version and required extensions support.
- The minimum PHP version, framework, package layout, style standard, analyzer, test runner, and dependency policy change only when the request changes them.
- Follow the repository's `declare(strict_types=1)` policy; adding it changes a file's scalar coercion.
- Use accurate native declarations where supported, and PHPDoc only for analyzer information PHP cannot express.
- Make scalar coercion, array-key normalization, missing-versus-null, and comparison semantics explicit at trust and public API boundaries.
- When missing and present-null differ, check presence before defaulting. On arrays, `array_key_exists()` sees a null-valued key that `isset()` misses.
- After `foreach ($items as &$item)`, break the reference with `unset($item)` before reusing that variable. A later loop can otherwise overwrite the last element.
- Before indexing repeated searches, check strict comparison and PHP array key conversions. The keys `1` and `"1"` occupy one slot even though strict membership distinguishes them.
- For large input, check what the generator and consumer retain. `fgets()` may read a long line or just part of a record. `file()` and an unbounded `file_get_contents()` can load the entire file.
- Catch only where the code can recover, translate, add boundary context, or clean up.
- `Throwable` spans `Exception` and engine `Error`s such as `TypeError`, so catching it also catches programming defects.
- Make ownership of streams, locks, transactions, temporary files, processes, and long-lived services visible.
- Release owned resources with `finally` where the lifetime requires it. A destructor can run too late. Handle transaction failure and process shutdown according to the resource’s contract.
- For concurrent HTTP requests, use the client’s facilities or `curl_multi` where supported. Fibers need cooperative scheduling and an I/O mechanism that yields. A blocking call can stall every fiber on that loop.
- Progress every owned pipe of a child process without deadlock, bound the wait, and keep termination request, process exit, pipe completion, reaping, and descendant ownership distinct.
- Check public changes through real callers. Named arguments depend on parameter names. Preserve by-reference and variadic behavior, inheritance variance, magic methods and reflection-visible metadata. Test array shapes, aliasing and order across serialization or framework boundaries where they matter.
- After a Composer metadata or lock change, run Composer validation and check lock consistency deliberately.
- When distribution files, autoloading, or package metadata change, build or inspect the package artifact.
- When PHP, extension, SAPI, or deployment compatibility changes, check the platform requirements against the actual runtime; a run with ignored platform requirements is not success evidence.

Read each reference that matches the task:

- [Project and verification](references/project-and-verification.md): PHP versions, SAPIs, Composer, extensions, dependencies, project metadata, tests, verification.
- [Types and public APIs](references/types-and-public-apis.md): `strict_types`, coercion, declarations, PHPDoc, public signatures, named arguments, inheritance, compatibility.
- [Errors, resources, and security](references/errors-resources-and-security.md): `Throwable`, error handling, cleanup, streams, transactions, workers, serialization, SQL, output encoding, secrets, untrusted input.
- [Interoperability and style](references/interoperability-and-style.md): PSR/PER decisions, autoload interoperability, shared interfaces, formatting, comments, framework boundaries.
