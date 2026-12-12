---
name: javascript-development
description: >-
  Use for JavaScript, JSX, or JSDoc-checked code: modules, promises and async flow, collections, mutability, prototypes, and errors. Excludes TypeScript-only and Node-runtime-only work.
---

# JavaScript Development

Read and apply [Software Foundation](../software-foundation/SKILL.md) once for this task.

JavaScript code fits the repository's language level, runtimes, module system (ESM or CommonJS, as `package.json`, file extensions, and bundler configuration set it), package manager, and tools. Generated, vendored, and compiled output changes at its source.

- Choose `??` or `||` from what a falsy value means in the domain, and keep missing, `undefined`, and `null` distinct where callers can see the difference.
- Use strict equality by default, keeping a deliberate coercive comparison only where its contract is clear and tested.
- Choose arrays, objects, `Map` and `Set` for key, ordering, identity and serialization semantics. Repeated linear searches with `includes`, `indexOf` or `find` can dominate large inputs.
- Copies and adapters keep prototypes, descriptors, symbols, and class identity.
- Iteration order, sort stability, and locale-sensitive comparison are observable when output depends on them.
- Limit requests before invoking an eager operation such as `fetch`. Awaiting results in sequence can leave previously started work concurrent. Use sequential starts when later effects depend on earlier ones.
- Observe rejections, including background work. `Promise.all` can reject while siblings continue. A timeout or lost race can also leave effects in progress. Use cancellation the operation supports and account for late outcomes.
- Keep long computation off a responsive event loop. Worker overhead includes transferring inputs and results.
- Error identity and `cause` stay intact where callers inspect them, and listeners, timers, and subscriptions are removed on success, failure, and cancellation.
- Exported names, default versus named exports, whether a function returns a promise, module side effects, package entry points, and import timing are public behavior, and the module system stays as it is unless the request changes it; dependencies, transpilation targets, and tooling change only for a task-specific reason, and environment-specific APIs stay behind an explicit boundary when code runs in more than one runtime.

Read each reference that matches the task:

- [Language and modules](references/language-and-modules.md): values, objects, compatibility, module loading.
- [Async, errors, and APIs](references/async-errors-and-apis.md): promises, cancellation, event APIs, resource lifetime, error contracts.
- [Testing and tooling](references/testing-and-tooling.md): choosing tests, changing dependencies or build targets, tool disagreement.
