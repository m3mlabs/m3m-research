# Three failures that resisted one change

This second, explicitly post hoc check follows [the 27 variations](patch-trials.md) reported at 2d13f11. In 18 of 21 jobs at least one variation passed twice, including three known positive controls. Full grades are still zero for every variation of three jobs. Keep the earlier diagnoses and results. With all other changes fixed, test the following on these remaining cases. Use the same harness, hidden tests, two fresh runs, and no new agent calls.

* In SymPy 23987 the raw reader recursively flattens branches but skips folding a nested Piecewise expression before flattening. A final second pass was insufficient. Try folding the expression first even when it is Piecewise. Compare with doing this and applying the final pass.
* In SymPy 27904 the base answer checks whether a diagonal element is real and also uses a conjugate. Replacing the conjugate with the adjoint alone failed. Remove the diagonal guard, first retaining conjugation and then using the adjoint. All four versions iterate only over present entries.
* In SymPy 22483 the base answer does not canonicalize nested relations before comparing sides. It also attempts sign reversal on nonnumeric operands. Each of the two changes alone failed to pass the full suite. Try their combination.

These probes test interactions between edits. Even full resolution cannot show that a model would have found the change in another sample or identify its reason. This ends the intervention series regardless of outcome.
