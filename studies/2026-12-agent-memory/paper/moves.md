# Following file moves to the next edit

## Why test this mechanism?

In [one Helm case](helm-move.md), confirming a record when a file moved changed whether an eventual deletion appeared in review. This observation motivated a new question. When a file moves and the recorded statement is still applicable, can acknowledging that move restore a warning at the next edit? We have seen the three Helm histories, related earlier analyses of persistence, project sizes and some individual moves. We have not searched for this pattern across projects. This is a supplementary test of the product mechanism using historical changes. It uses no model inference and changes no participant grade.

## Count moves and follow every destination

Take the 78 [pinned histories](../replay_lab/mirrors.json) and the same 93,737 mainline changes dated 2021 through 2025 UTC as in the [earlier reference audit](returns.md). Keep time order by first-parent position. Classify renames with Git, a similarity threshold of 50% and a rename limit of 1,000. Count skipped inexact comparisons where Git warns. Keep exact matches separate. Count each history, commit and destination. Renaming can be inferred incorrectly and bulk moves can dominate. Keep nonproduction moves in the inventory.

Follow each destination on the same first-parent chain to its next touch of any kind through the pinned tip. Report no further touch, regular edit at the same name, deletion, further move, or other event including file mode changes. Record the lag, the number of intervening changes and any reuse of the original name. Count arrivals that can be checked at least a week later. A destination still untouched at the tip is censored. A file rename does not imply that its contents deserve a memory.

## Which lines can test the claim?

Restrict the primary evaluation to two regular production paths under the [previous rules](../review/citation_history.py), with a later change to a different regular blob at the same destination. Also inspect later deletion as a separate group. Never substitute a deletion of the whole file for an edit where it survives. Bound the effort of reading file contents to UTF-8 blobs of at most 512 KiB without NUL. Keep CRLF and final newline status when comparing lines. Flag unusual names and unsupported contents. Keep the total enrollment counts in the report.

Take lines that occurred exactly once before the move and exactly once after it in the file, with at least 16 nonspace bytes and a letter, no more than 300 bytes in total and no change in those bytes. Use two selections.

1. **Early placement.** Choose one eligible line by a stable hash before consulting the later content. Retain edits that do not touch this line. This asks how often a prior marker could reasonably need attention on the next edit, under this particular placement policy.
2. **Exposed placement.** Among eligible lines entirely absent from the edited file, choose one by the same rule. This uses the answer to ensure a useful stress test of the mechanism. It cannot estimate a writer’s ability or the frequency of exposed lines. Keep cases without such a line out of this conditional denominator.

Use the least SHA-256 of `place|project|move|source|destination|number` with lowercase project keys, full move commit IDs, literal paths and one-based decimal line number before the move. Save line numbers and hashes, without source text. An identical line in another file can cause a real ambiguity for the store. Preserve it. Line loss is a reason to recheck a statement and gives no verdict on its validity.

## Follow-up decision

Freeze the inventory and eligible lines before the product run. With that information choose and record a computational limit, a sampling rule that limits concentration by commit and project, worktree rules and the intended observations. Hold the text and placement fixed between responding to the move and doing nothing. Measure refusals, the need for upkeep, returns during the next change and pending warnings separately. A direct lookup and a full drift scan can succeed when review misses. Include a plain file-history check and an exact Git attribution check. Do not infer the benefit of a warning from the ability to display it.
