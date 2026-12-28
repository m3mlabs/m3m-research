# What if the repair leaves the old line alone?

This diagnostic arose during the historical handoff audit, after 79 of 167 jobs had been read. No public repair answers or scores have been examined. In one Fibonacci example, the old text, the handoff and a hunk of the eventual repair concern the same return statement. There is also a new symbolic rewrite. It is unclear whether the tests would object to keeping that return statement. The handoff audit is already recording this sort of tension. This test must not change those assessments.

## Intervention

Use all 60 jobs in `windows.csv` for which the historical production edit replaced or deleted the line used to find the earlier change. Take the full accepted production Python files and undo only the contiguous change containing that old line. Define a change as one non-equal opcode from Python's `SequenceMatcher` on lines including endings, with automatic junk suppression off. Do not merge distant changes. If more than one change exists, repeat with a second, different change undone instead. Choose one minimizing absolute difference in the total number of old and new lines spanned, then prefer the same file, then break ties by path and old and new start position. This compares two parts of a real fix. It cannot isolate a causal effect of line selection, since size, coupling and semantics can all differ. When there is only one change, a reversal simply removes the whole Python fix.

Run each version twice with the same restricted test setup as P. Both complete versions must pass the strict original assessment. Compare them to each omission using the original required failures, prior passes and other checks. Record counts, errors and missing selectors separately. Distinguish syntactically broken versions, failures to collect, unstable results, lost new or old checks and full passes. Keep all jobs in the accounting. Reproduction for a comparison requires two identical selector outcomes for each condition. Use the same validated pre-opening control as P.

## Limits

An effect demonstrates dependence on an edit block under this patch and test suite. The tests may exercise another line in the block. Reverting a block can destroy consistency with changes elsewhere. Passing does not prove that a change is unnecessary. These tests do not measure what an agent thinks a note means or how it acts on it. This analysis uses hidden patches solely for evaluation. It is an exploratory supplement to the public patch study.
