# A stronger check on discovery at an actual read

This additional analysis follows the [exposure review](reach-audit.md). We know that 31 of 64 automatic returns outside the top five discussion matches were judged to contain a decision, including 11 revisions. All 31 have evidence in the current code or request. One of these includes a direct citation. A comparison with discussion ranking alone says little about the benefit beyond an agent's ordinary tools. Keep the labels fixed. The collection runs without model calls or knowledge of their results.

## Comparison

Use all 1,419 original localized reads in L. For each, use exactly the same path and line interval on the same assigned commit, up to the actual end of file. Read the complete first-parent attribution of those lines from Git. Separately request the five most recent first-parent changes to that file with a path-limited log, without following renames. Keep full commit identifiers even when they point to work outside the calendar. Use no future revisions or discussion. Verify the blob and compare each attributed line against the file before saving identifiers. Exclude the original text.

Compare coverage of the identical earlier integration by the following routes, pooled across a job's reads.

* The original top five discussion results and any earlier work directly cited in the issue or its discussion before opening.
* Also inspect up to five distinct blame commits per job, ordered by number of lines in the inspected windows, with ties resolved by first encounter across the ordered reads. Include all commits as candidates.
* Also inspect all remaining blame entries and the five recent changes per file. Report the number of candidate revisions required. This is a deliberately generous alternative. It is a union of routes without equal budgets.
* For a comparison that knows the calendar, restrict the blame ranking to eligible prior writers before taking the first five. A project with a catalog of decisions could do this without storing handoffs. Keep the matched audience assumption explicit.

Measure the increment of wider automatic returns over each alternative. Report it for all exposures, marked exposures, assessed preserve and revise connections and the subset outside the top five. The last two sets are restricted to the existing judgments. Give details on residual cases including which are marked. Separately show the unassessed remainder. Count the candidates for each precision denominator, with no negative label imputed for an unreviewed pair. These checks are conditional on privileged localization. Line-based marks favor blame. The same operational fact may independently occur in other commits or current code.

A recovery means a route points to an earlier commit. Interpreting the diff, verifying whether the earlier decision still holds, or obtaining a private reason omitted from that commit all require more. This check cannot estimate a worker's probability of issuing these commands, the utility of doing so or the cost of a handoff.
