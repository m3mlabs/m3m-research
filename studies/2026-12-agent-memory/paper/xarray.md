# What a comment could have carried forward

This follow-up starts with two accounts of an inline explanation in the [context audit](intent-context.md). The first 211 histories have been read. Both accounts fell outside our definition of a question about an earlier decision within the same project. In [xarray 3393](https://github.com/pydata/xarray/pull/3393) the writer reports having removed a check despite having written an explanation. In [8326](https://github.com/pydata/xarray/pull/8326) a reviewer asked for an explanation of a dependency's behavior to be recorded next to the code. We have read the corresponding threads and exercised these projects in other work. We have yet to identify and test these particular comment histories. The choice is illustrative. A request to write something down and a report of forgetting both deserve attention outside the question count.

## Look for a trace

Use the pinned first-parent history, event addresses and opening or integration snapshots. Locate the comment or record why it could not be identified. Inspect nearby tests, the introduction of the behavior where identifiable, subsequent removal or qualification, mainline messages and blame. In the first case distinguish the release history from the development branch tested downstream. In the second compare the point made in review to what actually survived the integration. Follow the specific code and explanation forward to the last available snapshot. An edit to a comment alone cannot establish that the behavior changed.

## Check what would be visible

Where the claimed explanation exists in a production file, link a generic pointer to its lines in an isolated store before the later change. Also test a narrower pointer at the operation or check it explains. Use the existing release, tree safety checks and native CLI. Do not replace the text with a more informative statement, update it along the way or provide any new information to a coding agent. Look at prior drift, review on the change, subsequent drift and direct lookup where the original file and location still make sense. Preserve rejections and ambiguity. Compare ordinary access via local code and Git at the same stages. If the second example survives unaltered, record that fact and use the first subsequent touch of the file for a negative comparison.

## Check the regression

For 3393, run the minimal example from the discussion and the relevant regression test on either side of the implicated refactor and the repair. Check the smallest feasible restoration or removal of the relevant behavior to establish which part is material. Keep inability to load a project separate from a demonstrated wrong result. Use a scratch interpreter with compatible available wheels and the same isolated test restrictions as the [four earlier cases](intent-cases.md). Repeat in fresh processes. For 8326, start with the text and program history. If part of the explanation was superseded, check the changed constraint against the code before attributing any risk to stale guidance.

Report what the records say and exactly what the mechanical checks establish. A surfaced line is an opportunity to inspect an explanation. No coding participant saw these interventions. Nothing here measures a person's probability of heeding a warning or avoiding a mistake.
