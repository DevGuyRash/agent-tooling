---
name: software-foundation
description: "Shared design and verification guidance for writing, changing or reviewing code in any language. Excludes prose, conceptual questions and Git-only work."
---

# Software Foundation

Use the repository’s conventions and supported targets. In reviews, flag concrete departures and unnecessary scope. In implementation, preserve what callers rely on unless a change is required.

- Follow the requested behavior through the actual caller, including errors, ordering, stored data and side effects. Check the assumption behind a proposed fix when the evidence points elsewhere.
- Give each rule one owner. Group code that changes for the same reason. Let similar code diverge when its contracts differ. Build an abstraction or add a dependency for a current need.
- Keep dependencies acyclic and point them toward stable contracts. When compatibility is unsettled, preserve it and identify what remains unverified.
- Verify at the boundary where a failure would reach the consumer. For a workflow, exercise the whole path, including the handoffs a local test could miss. For a local invariant, a narrow check can suffice.
- Derive expectations independently. A regression check should reject the broken behavior and accept a valid alternative implementation. Add coverage for distinct risks. Required checks still apply.
- Choose algorithms and memory use for real input sizes. Batch repeated calls when the interface preserves the needed behavior. Overlap independent waits within the shared capacity limit. Keep ordered effects ordered.
- Give resources and background work an owner through completion, failure and cancellation. Bound the operation itself when a deadline applies. Recover where correctness can be restored or propagate the failure with useful context.
- Keep blocking work off responsive executors. Parallelize costly computation where the gain exceeds coordination costs.
