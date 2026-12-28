# How to read the source judgments

This is one investigator’s screen of the 36 changes drawn in [the plan](logs-plan.md). The sample frame and public discussion cutoffs were fixed before this screen. The investigator has seen the titles and discussions of all sampled changes. Some concern the same feature, including the attrs converter series. This overlap means the coding is not blind to all subsequent work. No 180-day candidate list or follow-up scoring has been used for these decisions.

Each row of [the decision sheet](../results/logs-origins.csv) names one practical point, the proposed check, evidence in the code and initial terms for locating follow-ups. The last column assists review, with no role in establishing a match by itself. [The source index](../results/logs-constraints.json) resolves the evidence numbers to public links and records the earlier lines and their hashes. The document numbers are one-based in the admitted subset for that row, ordered by publication time and URL. Related discussions are one hop from the merge message or eligible PR text, restricted to direct same-repository issue and PR references. The archive is a snapshot of visible public bodies. Deleted and private records and text before later edits are unavailable. A document can qualify under more than one origin date.

| Label | Strongest basis I found for the selected point |
| --- | --- |
| stated | The checked-out source, documentation or an explicit test expresses the operating rule. History or review can add context. |
| git | A commit explains a relevant dependency or limitation left implicit by the checkout. This includes side commits that are ancestors of the merge. |
| behavior | The code or tests show the choice. A cost, counterexample or reason for rejecting an alternative is clearer in discussion. |
| thread | The specific process, dependency or outstanding concern is in a discussion. Related code may still allow recovery by reasoning or experiment. |
| none | No separate actionable constraint was selected. Most or all of the discussion states the patch or a local preference. |

Check the actual statement and sources before treating a boundary between levels as definitive. In particular, the behavior group does not necessarily need additional context to act correctly. The thread group is not a proof of absence. All of these public threads could in principle be searched. A contributor’s report or proposal is evidence of what was said, with a different status from a verified failure or a binding decision.

## Later decisions

Check the next 180 days on the first-parent line. Screen subjects, same-file changes and relevant diff lines across files for every origin. Review plausible returns against the earlier constraint, including material carried forward, changes in a related dependency and later reversals. For a qualified return require that the new work makes a choice about this point, or that applying the earlier rule would change a credible solution or an important check. Mechanical edits, common vocabulary, a repeated filename or an unrelated use of the same component do not qualify.

Keep the first consequential opportunity, including one where the current code is enough or the older view should be reconsidered. Count later tasks once across origins and disclose near misses. Recheck the prior evidence at the later parent and inspect the public request when available. A release note after the work and a commit explaining a fix are not evidence of what a fresh agent would have been told beforehand. Missing requests remain unknown. The investigator can see the future commit during matching, so these judgments estimate opportunities. They do not measure causal effects on agents.
