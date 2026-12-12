---
name: software-foundation
description: "Shared design and verification guidance for writing, changing or reviewing code in any language. Excludes prose, conceptual questions and Git-only work."
---

# Software Foundation

Use the repository’s conventions and supported targets. In reviews, flag concrete departures and unnecessary scope. In implementation, preserve what callers rely on unless a change is required.

- Follow the requested behavior through the actual caller, including errors, ordering, stored data and side effects. Check the assumption behind a proposed fix when the evidence points elsewhere.
- Give each rule one owner. Group code that changes for the same reason. Let similar code diverge when its contracts differ. Build an abstraction or add a dependency for a current need.
- Keep dependencies acyclic and point them toward stable contracts. When compatibility is unsettled, preserve it and identify what remains unverified.
- Test where the failure would reach the consumer. Exercise the real workflow or the closest integration that can expose the risk. A local invariant may need only a narrow check.
- Derive expectations from the contract. Find two inputs a plausible shortcut would confuse and exercise the difference through the caller. A useful regression check rejects the broken behavior and accepts other correct implementations. Add checks for distinct risks.
- Run required checks. Match each claim to what actually ran, including the build, selected cases and failure reason. A green command can select zero tests. A test can fail for an unrelated reason.
- Choose algorithms and memory use for real inputs. Before replacing repeated scans with an index, check how keys compare and what happens to order and duplicates. Bound queued work as well as active work.
- Own resources and background work through completion, failure and cancellation. A deadline on the caller may leave the operation running. Handle the remaining effects and propagate failures with useful context.
- Keep blocking work off responsive executors. Overlap independent work when the gain justifies coordination and the caller’s ordering and capacity allow it.
