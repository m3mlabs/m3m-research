# Searching for the same rule away from the current thread

A good reply to a ticket may be worth attaching because it is hard to find elsewhere. Yet a worker might also have learned the rule from tests, documentation, an old change or another issue. We have already examined the [discussion and the notes](available.md), P and J results, the earlier retrieval studies and the [historical follow-up](after-integration.md). We are collecting [existing test evidence](opening-tests.md). No M agent has started. This is a retrospective content audit on the same 24 choices, with no additional model calls or changes to the study.

## Where we will look

Use the 24 pre-opening checkouts, the request and the same dated worklog as M. Remove the current request and its discussion from the search space. Never search the later commit or the experimental notes. Search separately in four collections.

1. All ordinary text files at the opening, including docs, source and tests. Exclude nonregular files, binary files and files over two million bytes.
2. The dated worklogs attached to earlier releases. Keep any incidental overlap with the current request. These are the public records in the benchmark, not the whole account of a project's work.
3. Commit message bodies and subjects on the history reachable from the opening checkout.
4. Earlier Python and documentation additions on its first-parent chain. Use Git's text patches from parent to child, including merges compared with their first parent. Keep Python, reStructuredText, Markdown and plain text extensions. Divide by commit and path. This preserves lines once added even when they no longer appear in the checkout. Changes outside these paths and lines removed before a branch merged can be missed.

Use no external service or fresh project data. Search text locally without executing repository programs. Do not publish bodies, mail addresses, notification links or authors. Preserve identifiers and digests for the results and the search code.

## Two fixed searches

Use the request alone as in the full checkout, with the date and source URL header removed. For a second, deliberately advantaged search, use the earlier decision description in `thread-effects.csv` and the body of the calibrated choice program. Both have been chosen with knowledge of the proposed repair. This second search asks whether a reader who already knows what to look for could find supporting evidence. Do not interpret the result as deployable retrieval.

Cut each document into 1,200-character windows starting at intervals of 900 characters. End after the first window reaching its end. Exclude windows with no tokens. Use lowercase alphanumeric runs, distinct query words and BM25 within each collection, with k1 of 1.2 and b of 0.75. Use content digests and source locations to break ties. Take the two highest scoring positive windows from distinct documents per query and collection. Deduplicate shared windows when displaying them. Give no extra ranking weight to the accepted paths, the current discussion, known implementation or agreement with the grader.

As a check on search sensitivity, use the specific whole comment previously judged to support the choice where there is one. In a separate calculation give it the score it would get as one document against the earlier worklog windows, using the frozen term frequencies and mean length. Report its rank against the best windows of distinct documents. A long comment receives a length penalty. This calculation never puts the current discussion into a candidate set used for inspection. Even a high score here cannot establish completeness of any other search.

## Evidence standard

Inspect the resulting windows for each case with the response and grade files closed. Classify the best support separately for each collection and query. Cite a returned window. Count an explicit instruction, test, example or existing implementation specifying the same observable choice as direct. Include a proposal that explicitly recommends that choice. An analogous API, a general rule requiring interpretation, or naming part of the mechanism counts as partial. If there is only direct evidence for an incompatible action, mark incompatible. With neither, mark none. Identify a competing direct statement even if the correct one also appears. Use only the displayed material. Knowledge of the current issue and previous outcomes could bias these judgments.

Keep the direct request, full thread and handoff ratings. Compare the direct and partial findings to these prior judgments. Show opportunity separately for each query and in their union. Count choices for which a handoff supplies the only **observed** direct support beyond the current discussion, and how many of those already had a supporting request. Check what changes if all partial clues are treated as useful. A failed search does not prove that information was missing. It limits claims about which cases were easy to reconstruct in this specific replay. The [same-evidence construction](counterfactual.md) remains the separate test of true unavailability.
