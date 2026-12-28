# How to read the decision histories

The [protocol](channel-upkeep.md) preceded assembly of these histories. The same AI assessor that located the earlier witnesses read each sequence. This reading is informed by the earlier outcomes. It is not an independent replication. Here are the conventions used to record those judgments in [the coding sheet](questions/upkeep.tsv).

## Locating the evidence

The columns give report number, status at the last observed revision, selected changes and a rationale. A dash records no qualifying action located. The complete event list includes all visits to the original path. Each displayed card contained a masked subject up to 92 characters and up to two changed lines of about 137 characters each. A double dot in the private display marked omitted changes. The [collector](../paper_lab/watch_history.py) checks every hunk against both versions and records line numbers, total extent and display hashes. It gives priority to lines near the anchor and containing search terms. This can favor related changes close to that line. The review included all 1,928 cards, with wider inspection on ambiguity. The full patch of every unrelated entry was not read.

A code such as `3B!d7` would mean the third file visit, a qualification requiring amendment, citing the seventh line in the file diff. Count visits and lines from one, in the order in [the calendar](upkeep-paths.jsonl). A leading `o` uses the separate list of earlier known returns that did not touch the file. Line numbers use the following sources.

| Letter | Evidence |
| --- | --- |
| d | Diff to the first parent, only this file, no context |
| a | Entire first-parent diff with three lines of context |
| m | Full commit message including subject and blank lines |
| f | Resulting file at this revision |

Both diffs disable renames, external commands, conversion and color. The [verification script](../paper_lab/watch_evidence.py) checks these lines in the pinned mirrors. The released ledger preserves addresses and hashes without republishing source passages. A citation is a starting point. A note that mentions other lines or related work can require more than one view of a change.

## What would a maintainer do?

C marks an action that uses, supports or newly documents the same choice. B qualifies the choice or changes its scope or purpose. R reverses the policy or the behavior. A change in an interface that preserves the name explicitly can count as C. Reformatting, a new spelling of a local variable or an unrelated use of the same component cannot. Reworking a previously withdrawn operation to address the exact stated defect can count as B. These are observations of action on the specific decision, not evidence that anyone read the earlier discussion.

* `!` marks the first clear need to qualify, amend or retire the original advice. This includes the removal of the very feature or compatibility arrangement it addressed. Report direct substitutions and reversals separately from retirements and the exception to wheel exclusion.
* `?` marks a possible need. We keep these separate. With the less demanding interpretation, include the earliest such event even if there is a later firm finding.
* `^` marks a different situation noticed during reading. A later fix or the code indicates a departure from the standing policy. The implementation needed attention even though the same advice could have helped correct it. This further distinction is exploratory. We did not conduct a systematic bug search or execute historical projects.

K means the evidence at the tip fits the original advice, A that the advice needs revision or retirement, and U that the present status is ambiguous. These judgments are scoped to the example or policy in the claim. They cannot certify the whole project, the continued truth of a historical explanation or a library to which responsibility has passed.

## Exceptions and corrections

For report 1655 the [first reading](questions/channel-returns.tsv) described a fix as dropping a request on all Fedora versions. The edit does remove the explicit argument. The helper’s default remained true, so the effective request survived. The earlier B label still describes an attempted change to the policy. Use the interpretation in the new coding sheet for behavior. For report 140 the restored draft value is a fallback under configuration. It is no longer a constant assignment in the exporter.

The CLI run began separately during reading. A parser assumed every raised side would include an optional evidence block. The resulting exception revealed that a warning had occurred somewhere in the second history, report 140, which already had a documented reversal. No responsible revision, message or full response was displayed. We checked the schema handling, retained the first completed history and restarted the affected history from the original registration. No further result was used to code the histories. The analysis reports the effect of dropping this case.
