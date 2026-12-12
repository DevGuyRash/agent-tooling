---
name: software-foundation
description: "Shared design and verification guidance for writing, changing or reviewing code in any language. Excludes prose, conceptual questions and Git-only work."
---

# Software Foundation

Use the repository’s conventions and supported targets. In reviews, flag concrete departures and unnecessary scope. In implementation, preserve what callers rely on unless a change is required.

- Follow the requested behavior through the actual caller, including errors, ordering, stored data and side effects. Check the assumption behind a proposed fix when the evidence points elsewhere.
- Give each rule one owner. Group code that changes for the same reason. Let similar code diverge when its contracts differ. Build an abstraction or add a dependency for a current need.
- Keep dependencies acyclic and point them toward stable contracts. When compatibility is unsettled, preserve it and identify what remains unverified.
- Test where the defect would reach the consumer. For a workflow, exercise the real path through its handoffs. If that path is unavailable, use the closest integration that can expose the risk. A local invariant may need only a narrow check.
- Derive expected results independently. Check that a regression test rejects the broken behavior and allows another correct implementation. One check can cover several concerns. Add more for distinct risks and run the project’s required checks.
- Choose algorithms and memory use for real inputs. Batch or overlap independent work where it helps, within shared capacity and required ordering. Moving the same pressure into a queue can exhaust memory.
- Own resources and background work through completion, failure and cancellation. A deadline on the caller may leave the operation running. Handle the remaining effects and propagate failures with useful context.
- Keep blocking work off responsive executors. Parallelize costly computation where the gain exceeds coordination costs.
