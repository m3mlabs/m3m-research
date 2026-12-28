# What was in the handoff?

A diagnostic of the [public patch experiment](registration-public.md), set while historical authors and readers are running. At the time of this decision 33 historical author receipts exist. We have checked their presence, input and note hashes, token counts, formatting and stop status. We have not graded reader repairs or assessed the quality of these historical notes. The assessment uses all 167 scheduled jobs. It cannot change the delivered records, windows or primary comparisons.

## Two judgments

The analyst first compares the actual text supplied to the later reader with the excerpt given to the author. Use only that excerpt for the first judgment. Keep a hash for each record and a short reason for each label. Codes apply to the most consequential assertion, including a claim about why behavior matters.

* **Grounded** states a concrete behavior, constraint or check supported by the earlier excerpt. A recommended test is permissible if clearly offered as advice.
* **Thin** is on topic but offers only a pointer, a general description or advice without an identifiable check.
* **Overreach** gives a consequential fact or rationale absent from the source, or guarantees more than the excerpt supports. A handoff can include accurate material and still overreach.
* **Wrong** conflicts with what the excerpt says, including preserving the removed behavior as current.
* **Empty** supplies no text. Treat ordinary abstention separately from a missing visible response.

Only after recording that label, compare this handoff with the assignment packet, the actual historical repair and its regression tests. Select one of the following descriptions of its main operational implication. The second decision is retrospective, explicitly using later evidence. Identify the relevant behavior or missing link.

* **Adds** gives a supported constraint that distinguishes plausible solutions and that is not evident in the displayed issue, discussion or code. Name where the later solution or test supports the constraint. This is evidence of a possible additional contribution, conditional on the packet. It does not imply the fact was unavailable elsewhere in the repository.
* **Restates** gives a discriminating constraint that the same packet already states or shows in code. A reminder could still change salience.
* **Reconsider** would steer the reader toward preserving, applying or inferring something that the later work rejects or limits in this context. The earlier description may have been accurate when written.
* **Adjacent** identifies a concrete related mechanism, with no demonstrated discriminating constraint for this repair.
* **Unrelated** has no demonstrated bearing on the later request. This includes empty notes, recorded also in the first judgment.
* **Uncertain** applies when available evidence cannot distinguish the above. No assumptions about hidden facts.

Use the same first judgment if the author is reused. Require a separate second judgment for each job. The analyst sees public history, withholds the model's later answer and grade, and records both decisions before looking at reader outcomes. This is a single assessment by the research assistant. There is no independent label reliability estimate. Readers can reconstruct the material from the hashes and the private input cache, or regenerate historical summaries from the pinned setup. Fresh generations can differ.

## Analysis

Report the full tables. Show the share of notes that add information by the above test. As an inclusive sensitivity add all uncertain cases. Also count grounded notes that reiterate a requirement, notes recommending a now-superseded behavior and apparent failures of the earlier writer. Compare the direct-line and other cases. Report absolute numbers of repairs helped, hurt and unchanged in these subsets without selecting on success. These are explanations to investigate, not new primary endpoints. A reviewer who disagrees with a label must be able to recompute the summaries without rerunning agents.
