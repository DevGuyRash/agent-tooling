---
name: software-foundation
description: "Shared design and verification guidance for writing, changing or reviewing code in any language. Excludes prose, conceptual questions and Git-only work."
---

# Software Foundation

Check the rules and tooling that apply where you are working. Compare a maintained neighbor and its callers before inferring a convention. Generated copies and older code can outnumber the examples that still apply. Preserve supported targets and caller behavior outside the requested change.

In review, trace the request to the delivered behavior to find omissions and defects. Then work back from each new option, layer and piece of state. What needs it? Does existing code already provide it? Flag excess and preserve unusual behavior the contract requires.

- Follow the requested behavior through the actual caller, including errors, ordering, stored data and side effects. Check the assumption behind a proposed fix when the evidence points elsewhere.
- Give each rule one owner. Reuse it or extract the common decision when callers must change together. Keep similar code separate when the contracts differ. Add an abstraction or dependency for a current need.
- Keep dependencies acyclic and point them toward stable contracts. When compatibility is unsettled, preserve it and identify what remains unverified.
- When components interact, cover changed behavior with a repeatable integration test through the public entry point and real collaborators. Extend existing coverage where it falls short. For a user journey, drive it end to end and assert the final effect. One test can cover both. A mock returning its configured value cannot establish the effect. Use unit tests for distinct local risks or isolated logic.
- Derive expectations from the contract. Try inputs a plausible shortcut would confuse. Could the test still pass if the caller stopped using the change? Check that it rejects the broken behavior for the right reason and accepts another correct implementation.
- Run the required checks against the delivered change. Verify which artifact and cases ran before claiming coverage. A green command can select zero tests.
- Size work and memory for real inputs. Before indexing a repeated search, check equality, ordering and duplicates. Stream large inputs or batch repeated calls when the contract permits.
- Own resources and background work through completion, failure and cancellation. Derive deadlines from the caller or service budget. A timed-out operation can still have effects. Account for them and propagate failures with useful context.
- Keep blocking work off responsive executors. Overlap independent waits or parallelize computation when the gain justifies coordination. Preserve required ordering and bound queued work as well as active work.

Before delivery, review the combined diff. Remove unnecessary machinery, copied rules and leftover scaffolding. For structural cleanup apply `refactoring` and the language’s idioms. Preserve contract differences and useful explanations. Rerun affected checks after cleanup.
