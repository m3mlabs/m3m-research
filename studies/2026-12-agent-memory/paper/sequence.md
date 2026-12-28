# What changed between assignments?

## Why run a denser history?

The [follow-up on later assignments](after-integration.md) found 404 passing openings out of 440 relationships to 24 earlier decisions. We have seen the historical control results, four successful [manual adjustments](later-interfaces.md) at sampled openings, the results on submitted edits and some of the reversal counts. The passing submissions examined so far have preserved the behaviors that worked on their opening checkouts. We also know [review results on sampled releases](change-review.md). The milestones in those experiments can be months apart. A decision might have broken in between and been repaired by the time of another assignment.

We will look in the gaps using archived public commits and local tools. No new participant, change to a submitted edit, selection of later model inputs or confirmatory hypothesis. This is a retrospective analysis of **observable behavior and review signals**. A regression in a historical implementation need not arise from forgetting. Conversely, a stable output does not establish that developers would have managed without any help.

## Chronological frame

Start with all 24 programs in [the decision study](triage-decisions.md). Follow every first-parent revision from integration through the last eligible later opening used in the previous study. For each decision include the starting state even when there is no subsequent change. We counted 22,213 decision and transition combinations, including 1,162 where a log restricted to the earlier production paths reports a change. There are six projects and 7,199 distinct first-parent steps. Preserve each history, all repository revisions, package version assignments and the parent chain.

Use the exact earlier program and also the four already fixed alternatives wherever applicable, including before their known points of divergence. At each revision use the environment of the closest calibrated opening or integration on the same first-parent history, measured by number of steps. Include the beginning and end, use the earlier position for an equal distance and check consistency of coincident choices. This is an operational choice for the replay. Historical developers may have used other dependency versions. We cannot assume a program or test still has the same interpretation at every revision.

## Execution

Use safety-checked disposable repositories, disabled Git hooks and fresh isolated Python processes. Keep the repository read-only to the historical program. Permit output only in scratch space. No external network, model, subscription, package installation or build is needed. Keep rejected trees, exceptions and timeouts separate. Compare every overlapping observation to the earlier historical trials. Keep disagreements.

Run once across the complete sequences. For each program repeat both ends, the immediate neighbors on both sides of every change of result or interpreter and a deterministic sample of other checks. Sample by interpreting the first eight hexadecimal digits of SHA-256 of the program digest, a vertical bar and revision as an integer divisible by 100. At an environment transition test both sides under both environments. A claim that a behavior was newly lost requires two passes on the parent, the same nonpass twice on the child and no conflicting observation under the common environment. Attribute a change only visible when the interpreter changes to uncertain execution. Distinguish a negative answer, an exception or a limitation of the runner. Inspect the code at each confirmed departure, including recoveries. Describe when the original program became unsuitable for checking its intended claim. Treat the four alternate programs as a separate sensitivity, never a replacement.

## What an integration could raise

Register one pointer at each original landing through the same eight-location candidate rule and bounded recovery as [L](accumulation.md). Confirm it in a disposable local m3m store. Use only the original integration to choose its locations. A pointer identifies the integration and asks the reader to check the old tests. It contains no later evidence or prescription for the change under review. Audit the original selections where the two studies overlap. Keep unmet registrations. Hold the pointers fixed. At every subsequent change compare the following opportunities for inspection.

1. Recheck every earlier decision.
2. Recheck if any original production Python path changed relative to the first parent.
3. Recheck if a path with a registered location changed.
4. Recheck when m3m review raises the confirmed pointer. Also count the narrower queues of changed content and of raises absent from the parent drift list.

Use the real client, full checkout, main branch and a first-parent range. Include both old and new paths of a rename. Keep examples where a problem surfaces elsewhere. Report the number of inspections per policy, distinct decisions, integrations and which transitions were covered. On a skipped checkout the opportunity is unverified. A persistent warning can consume repeated review, even if a reader would dismiss it after one inspection. This replay does not simulate a person clearing warnings, distinguish every benign change from a costly one, or estimate the productivity of an automated reviewer.

Count transitions once per decision and program. Show actual changes to the measured outputs alongside cases where only the old test interface changed. No test of significance follows. Neighboring states frequently contain identical code. Most observations come from a handful of histories. The unit count here measures the volume of maintenance work that could arise, never the number of independent deployments.
