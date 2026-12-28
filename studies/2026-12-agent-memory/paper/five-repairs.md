# Which code decisions change the verdict?

This post-hoc check was designed after examining the two production submissions, requests and evaluation changes for all five disagreements in [F](field-followup.md). The candidate explanations are informed by those observations. No variation has been run. They are about what the grader requires, independently of whether memory caused an action.

## In every successful submission

Change one candidate behavior at a time. Keep every other file as submitted. Retain the exact pre-opening checkout, test patch and score.

* In Hypothesis 2420 remove the catch that tolerates an unsatisfied assumption in the explicit example loop.
* In Hypothesis 2515 render a sampled enum via the sequence of its values, retaining all input-freezing behavior. This variation targets the display tests. The other arm passed the reported mutability example.
* In Hypothesis 3088 turn off the new bound receiver handling only in the proxy decorator. Leave argument processing and the other signature changes intact.
* In Hypothesis 3186 emit only the failing invariant, in the exception path. Keep the check of all preconditions in the same place.
* In xarray 3649 keep the depth check even when fill_value is None. Leave ordering checks and sparse default behavior unchanged.

In the last two cases an earlier record was judged to carry a decision. Independently change the unsuccessful submission to report every actually invoked invariant and to check grid completeness when the fill value is explicitly None, respectively. The earlier precondition and ordering decisions should remain untouched.

Repeat each intervention twice in a fresh limited directory. Check which of the original failing selectors pass and which old checks stay green. Record all attempts, with their input fingerprints. Where the intervention reverses a verdict, report sufficiency for that change on that submission. A negative probe does not rule out an interaction between two edits. A direct swap in code does not simulate a cognitive process.
