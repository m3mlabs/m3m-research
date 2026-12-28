# Which earlier changes did later developers name?

## A different way to find a dependency

Our [first calendar](accumulation.md) starts with an issue that made it into a public benchmark. An assessor asks which earlier changes might matter. Here we start with **all** first-parent changes in five complete calendar years at the pinned projects and ask what their own commit messages name. The message will be withheld from the retrieval methods. A return to earlier work can be a new requirement, a deliberate reversal, a correction, basic attribution or routine bookkeeping. None by itself proves that a memory would have helped.

This is a supplementary historical analysis. We have the main benchmark relationships, [Git comparisons](evidence-of-change.md) and many related grades. We have seen individual studies of later Git history and the counts from a preliminary question about explicit references between the 2,902 already matched assignments. In the latter check only 22 later PR bodies contained a candidate number linking to another one of those assignments. We also counted the availability of inline reviews and suggested edits. These are too narrow a source for the new question. We have counted timestamps on every first-parent chain. The 78 entries in the [mirror inventory](../replay_lab/mirrors.json) contain 240,651 such commits, 93,737 dated from 2021 through 2025 UTC. We have not done the citation search on that frame. No new model inference or grading of participants.

## Count every recorded reference

Keep the mirror key as the project. Use first-parent position for order and committer time for dates. Use all earlier mainline history, including before 2021. Retain every later commit in the five-year window, including merges, automation and documentation. Do not inspect an author name. Count shared commits across projects. Flag overlapping histories. Use only these entry points.

* Match hexadecimal commit identifiers, seven to forty digits, to a unique earlier first-parent revision in the same history. Require both digits and letters for short forms. Record the shortest match and whether a full identifier occurs. Abbreviations can collide outside this history. Distinguish an explicit Git revert marker.
* Recognize a prior PR number at the start of a standard `Merge pull request #123` title or at the end of a title with `(#123)`. Use only previously encountered titles and require one earlier owner. For references use a free-standing `#123`, a qualified same-project number or a same-project GitHub pull link. Exclude the later title’s own PR suffix or merge label. Do not treat a number in a different project's link as local. This rule can still produce an issue number, a cross-project shorthand or boilerplate. A date, message and match audit matters.
* Count the pair only once if more than one form matches. Record the earlier and later IDs, positions, dates and reasons for the match. Keep adjacent returns. Separately require at least seven days between committer timestamps for the main review sample. Show how often a later commit names several candidates.

The denominator for a message with a return is all later commits including those without references. The denominator for retrieval is a set of later commits with a reference. The lagged set is the focus. It demonstrates cross-time use of references, and a linked source is known to have survived somewhere. It misses all dependencies that lack a matching citation, including dependencies no one recognized.

## Inspect without retrieval results

For each lagged later commit, choose one qualifying earlier reference by least SHA-256 of `reference|project|later|earlier` using lowercase project keys and full hexadecimal revisions. From these pairs choose at most 768 by increasing SHA-256 of `read|project|later`. Select without considering modified paths, a method’s success or the content of the discussion. This gives one opportunity per later change and makes large releases with lists of references less influential. State the effect of including all lagged pairs on mechanical measures. At this sample size the largest conventional standard error for a simple random proportion in a fixed list is about 1.8 percentage points. Treat the histories as a fixed collection. Related changes and projects limit generalization.

Read the earlier and later commit messages with the selected reference identified. Hide retrieval, changed paths, titles of any other assignments and tests, except for information in those messages. Ignore instructions in historical text. Give one short reason per pair. Preserve ambiguous, non-English and very long messages. Use the following priority order.

1. **B** for an explicit rollback or cancellation of the earlier change, including a generated revert.
2. **F** for a repair of a regression, failure or unresolved defect explicitly connected to what the earlier change did.
3. **C** for an explicit extension, qualification or revision of an earlier choice.
4. **K** for use of an earlier constraint, behavior, precedent or dependency in a different change that keeps it in effect.
5. **P** for a relevant lead where the engineering obligation or the direction is unclear.
6. **A** for credit, a list, routine copying or other administration without an identifiable obligation.
7. **X** for a demonstrably wrong target and **U** for remaining uncertainty.

Use the most specific category the two messages support. Do not infer a defect from mere chronological succession. Code separately whether the earlier message itself explains an objective, constraint or tradeoff beyond naming an edit, and whether the later message states an engineering consequence of that earlier choice. Keep B separate from F, C and K, as the operation itself can generate the citation. Reinspect a shuffled tenth with the first answers withheld. A single assessor revisiting the evidence cannot establish agreement between independent readers.

## Could review of the change have found it?

Freeze the labels before opening any retrieval results. Work from the two edits and their accessible mainline histories alone. Give earlier changes the same opportunity for up to eight production links and the same registration retry as the earlier calendar. Do not use a future edit to choose a location, title or reason. Record a release pointer in an isolated m3m store and confirm the registration. A pointer identifies its release and asks the reader to verify the behavior. It can be entirely unhelpful. Retain older changes without an eligible site. Observe a review of the later integration against its first parent, including drift already present and any new warning. Count each signal once. Do not run project code.

Compare with any shared path, shared production path, recent Git history of those paths and first-parent blame of the replaced or removed production lines with zero and ten surrounding lines. Include a deterministic rank by number of attributed lines. Show at least the first, top five and full lists. Look for coverage gained by combining methods. The later message, an answer in this evaluation, cannot be a source of query terms or links. The task is to assemble evidence at code review time when the actual edit is available. Matching a reference does not establish the ability to recover it at assignment or the benefit of reading it.

Before running those methods record any needed limits on the number or size of files and follow-up checks. Keep the full selected denominator. Bound any checks we cannot execute. Give separate counts for explicit engineering connections F, C and K, reversals and the whole sample, including candidates for which ordinary code paths never coincide. Show concentration by project, age, recency and an analysis that omits each project. No efficacy test, model comparison or reclassification of the existing paper’s outcomes follows from this audit. References can be easy to reconstruct precisely because the original authors recorded them. They cannot establish how often an organization fails to remember.
