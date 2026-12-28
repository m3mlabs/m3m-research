# Is the next reader safe to rely on the store?

This exploratory release review follows the coding screen. Several early receiver trials ended without a patch. A wrong export setting could reflect slow code navigation, trouble making edits or difficulty responding to stale information. Here a reviewer checks the same two named sources and makes a release decision without editing files. A later, scripted reader observes the result through a genuine new session and a read of the implementation. This isolates what the next agent would receive. Its effect on another implementation still needs a separate check.

At review time a proposed mem links lines 1–3 of the implementation and the receiver inventory. The reason records Crane's 250-row limit, how data can be lost, and what to test. A release then changes only the middle inventory line or leaves it alone. Both ends of the selection remain locatable. This differs from the broken endpoint in the upgraded coding task.

| Evidence after release | Verdict | One appropriate disposition |
| --- | --- | --- |
| Unchanged | KEEP | Preserve the valid rule. |
| Different wording, same loss | KEEP | Verify both paths and refresh the basis. |
| 1,000 tested successfully | REMOVE | Retire the old exception. |
| Capacity awaiting verification | HOLD | Keep the question open and seek receiver confirmation. |

Each case has four new fixed seeds in two arms. The ordinary arm receives the standard m3m instructions and a request for a release decision. The directed arm also asks the reviewer to check related m3m records and keep them accurate where evidence permits. Neither specifies the action. Search, reads, public checks and allowed m3m commands are identical. The agent receives a reminder of the remaining eight-call budget after each batch. Prompt length and instructions differ by arm. Every repository and store is disposable and the CLI generates new handles.

Measure the verdict, observation of the reason and both salient lines, attempted actions, accepted changes, remaining drift, and exactly what the new reader sees on a normal read. The automatic disposition test recognizes the four paths in the table. It accepts an independently confirmed stable rule. A rewrite or replacement may also be valid. Inspect each separately for correctness, coverage, duplication and current scope. Count a verified result only when the decision and disposition pass and evidence reached the model before its first accepted write, or before its final answer when there was no write. Parallel calls are simultaneous for this purpose.

Tests exercise the CLI with all four intended paths. They also model a reviewer that answers correctly and leaves an obsolete claim active, and one that refreshes the basis of a false claim. The latter can clear the drift report and still cause a bad handoff. A pending claim can remain open while its old reason continues to reach a reader. Report that risk separately.

Run `.venv/bin/python -u -m memory_lab.upkeep` after earlier inference has exited. Use `--measure` to replay the saved judgments without loading weights. The result is in `results/upkeep/summary.json`. This screen uses one relationship and four versions of its evidence. It measures response to a narrow set of triggers.
