# Does the particular reason survive?

A citation can identify a regression without endorsing the reasoning behind the old change. This additional reading follows the [message audit](return-reading.md). We have seen those messages, ratings and the aggregate Git coverage, including 189 hits in the first five combined results on 384 engineering pairs. We have not run the historical store comparison. Keep those ratings, cases and comparisons intact. The purpose of this reading is to bound a much more specific opportunity. Do not select cases for it from the retrieval results.

## One earlier statement before comparison

Include all 421 different earlier changes among the 384 engineering pairs and 87 outright reversals. Read each earlier message on its own in the order given by the SHA-256 of `origin|project|earlier`. Withhold later messages, original codes, counts of later uses, paths outside the message and ranks in this view. This is a second reading by the same assessor. It cannot remove recognition, hindsight or selection on later citation.

Write one short paraphrase of the first applicable item in this priority order. Limit the claim to what the earlier message supports.

1. **R** for an explicit dependency, causal explanation, risk, reason for choosing one approach over another or assumption about how the solution works. Give the operative condition where stated. A bare chronology or a general desire to fix a bug does not suffice.
2. **G** for an explicit behavioral goal or constraint. Look for a checkable distinction that applies in a stated situation. A requirement in the subject can qualify. Do not infer a rationale from a bare change in implementation, a report of one symptom alone or the name of a test.
3. **E** for a description of the change, problem or topic without either of these. Give a short description for auditing.
4. **U** where reading the message does not support a classification.

For multiple candidates of the same kind take the first substantive one in message order. Cite a line number in the local redacted message. Preserve one statement for all occurrences of the same source. Seal the list before viewing the later side again. Expect differences from the first reason mark, especially at the boundary of an edit and a goal. Report them.

## What happens to that statement?

For each occurrence with R or G, read the saved statement and later message in order of the hash of `fate|project|later`. Withhold original letter codes, ranks, earlier message and other occurrences. Keep the reversals separate in analysis. Record a line and a short justification.

* **Q** when the later message explicitly qualifies, contradicts or withdraws the particular claim. Include a counterexample to a stated generalization and an exception to an earlier requirement. Replacing a method while retaining its goal is insufficient on its own.
* **S** when the later work explicitly relies on, restates or protects that point, including changing a method to keep a stated behavior. An independent reader should be able to name how that point bears on this later work. A shared feature or ticket alone is insufficient.
* **L** when the later change concerns the same work but the fate of this particular point is unstated. Include bare reverts, a bug traced to the earlier patch without a consequence for the claim, and cases where an implementation could change either way.
* **U** when association or interpretation remains doubtful.

Where a qualification also preserves part, choose Q. Retain all original pairs in denominators, including those without a claim. This strict test can miss a valuable fact further down the old message, implicit constraints in the code, other participants' knowledge and facts no one recorded. A statement useful at review may have been redundant to the implementing agent.

## Was a substitute visible?

For every Q and S read the earlier statement against two fixed ordinary sources. First use the parent code from the [ten-line attribution windows](return-routes.md) at the actual later edit. This is a deliberately localized test, limited to production. Then read the messages at the first five combined Git results, including the cited change if retrieved. Hide the later message, Q or S, rank order, identities and store results in this view. Shuffle messages by the hash of `substitute|project|later|candidate`. A previously read message may be recognizable. Exclude headers and personal trailers as in the message audit.

For each source separately record **D** for direct support for the same point, **P** for a clue or partial support, **N** for none in the material checked, **C** for direct contrary evidence without support, or **U** for uncertainty. An implementation can establish a behavior. It does not show a causal reason just because it is consistent with one. Give a reference for positive or contrary evidence. Cap each source at 16,000 characters, retaining the leading text in its fixed order, and count any shortening. Keep truncated or missing evidence separate when attributing gaps. If Git returns the target, also credit it mechanically, with any difference from the reading shown. Where earlier and opposite advice coexist, favor direct support and flag the conflict.

Join the judgments to retrieval only after sealing. Show how often an earlier point was sustained or qualified, its coverage in ordinary material, how often the store could point to it, and what the pointer added after ordinary coverage. Use the preassigned rank and warning definitions. Display the results with and without Django. Break out the cases with any missing or shortened material and include a generous sensitivity crediting clues. Retain the actual candidate counts. A pointer still requires reading a record. An obsolete assumption is a lead to check. Neither a new lead nor confirmation of an existing lead is evidence of a change in a worker's success rate.
