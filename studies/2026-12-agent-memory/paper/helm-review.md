# What was available to the Helm reviewers?

This supplements the [three mainline changes](helm-lint.md). We have read the public discussions, seen the branch diffs, and inspected Git blame of the validation function at the base of the July 2025 branch. The original 2023 decision actually appears in the body of the blamed commit on that earlier branch. Our first-parent searches would see only the short merge title and number. The 2026 mainline correction did cite both. The mainline builds are in progress. We have not run any of the chart fixtures or this store replay.

## Intermediate decisions

Trace the July 2025 branch from the base of its initial commit through each of its non-merge edits, the mainline parent and the landing. At the initial version the existence check returns early. The warning appears in a subsequent revision. Run the same chart probes at the base, opening, intermediate validation edit, warning edit and proposed tip. Time-order the commits and the public reviews. A discussion that precedes an edit need not have caused it.

Check also the **unmerged** [June 2026 proposal](https://github.com/helm/helm/pull/32208) and its own parent. Verify production edits against the published diff and test its new assertions. Use the same source screens and offline checks as on mainline. Confirm any difference in the results of automated tests and the charts. If the history cannot be recovered, keep this comparison separate as an unverified proposal. Preserve the timing of the later repair, including the comment pointing out the effect on validation.

## Reachability with a deliberately good record

Use only material available in 2023. Save a paraphrase of the public reason for removing the warning, including the effect of strict mode and the issue and change numbers. Do not put the later subchart-schema finding in the record. Compare three user choices in otherwise independent stores.

1. The lines changed by 11586 in the validation function.
2. The separate call to that function and the optional-directory comment.
3. A changed text fixture in the ordinary expected output for a quiet check with a warning.

Keep the placement screen and single retry on the first-parent landing of 11586. Report adjustments or failures. Try both proposed and confirmed records. At each visit before the change and during review, check direct lookup of the file, of the controlling call and of the validation function. Include a distant line and the actual altered spans. Check drift, individual range review and the aggregate review of the branch against the common ancestor. Repeat after the actual mainline integration. Preserve previous warnings, the distinction between a mere proposal and a changed selection, and any differences in scope. Use path-screened source views without executing repository code, the same client as in the other historical replays and fresh isolated stores. Compare committed and visible locations with `show --at`. Keep the study stores separate from the build tree.

For search, check both attribution methods on the same lines, compare message evidence at the two attributed revisions and inspect earlier history of the file. Record when the behavior could be reconstructed from the parent or its tests. The comparator is a competent searcher who can examine ordinary blame, earlier branches and past reviews. None of these interventions estimates what a particular reviewer would read.
