# Testing the explanations for the Opus repair differences

This post hoc check follows the [audit of 21 assignments](patch-audit.md). Each had one answer different in verdict from the other two. Two edits were not applicable. A third run with extra failure reporting reproduced the original outcomes for all 21 distinct failing edits that could be parsed. Those observations and the code informed [these judgments](patch-reasons.tsv). The same judgment applies to both discordant pairings in each case. Two jobs have different applicable failures in the two losing arms.

[The transformations](../paper_lab/patch_changes.py) cover every affected task and all 23 distinct failed responses, counting an identical parsed edit twice only when it occurs on different jobs. Work on one representative when two arms produced the same failed edit. Freeze the [27 resulting digests](patch-trials.jsonl) before testing. Three variations reproduce another arm's passing edit byte for byte after parsing. These are known positive controls. Report them separately. Changing a failing submission after seeing the answer is an explanation of a grading difference. It is not an estimate of how many repairs the model could have done unaided.

## Scope

Apply the original test patch and the normal production edit rules. Run every variation twice in different network-denied sandboxes. Preserve the original adjudication. Count a repair under a variation only when both verdicts pass. Keep the whole list of partial, unsuccessful and successful variations. Record whether the run still fails originally passing checks. Do not revise any primary model grade.

* On the xarray display question, change the base version to call the previously missing hook with the supplied width. Also try that hook with a fixed large width. The earlier point was width. The new method name chosen by the passing versions was absent from all three packets.
* On the two SymPy boundary-condition answers change only the derivative predicate. Leave the predicate for function values untouched. On the series issue add the negative-order guard to each failed answer.
* On the symmetry question try a special case for modulus one, retaining just one symmetric order, and the combination. This separates a point in the full note from the earlier coprimality assessment. On the recursive comparison try canonicalizing children or removing sign-flipped candidates, separately.
* Elsewhere make one localized change such as moving the decorators, correcting a keyword, dropping a recursive branch or using the adjoint. For a malformed answer change only the line number or take only its own final correction. These diagnoses are specific to the supplied code and the test suite. The alternative changes need not be generally correct.
