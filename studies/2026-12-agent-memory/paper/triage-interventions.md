# Which submitted choices can account for a test result?

This is a post hoc mechanism check after the complete [disagreement inspection](triage-disagreements.md) at 7b52b59 and the [choice programs](triage-decisions.md) at eb440c0. We already know the historical solutions and have read the attempts. Some jobs overlap the earlier [P+ variations](patch-trials.md), including the keyword dispatch and recursive comparison examples. Treat these as interventions on code. No additional participant attempts. Keep the original decisions, grade, denominators and intervals. The exercise can establish whether changing a line can change a grader result. It cannot tell why a participant chose the line.

## Where the submissions diverged on the nominated point

Include all six jobs with at least one Different rating. Five gained both with the discussion and with the handoff relative to the new base. For each of these, add the candidate change to the failing base. Also withdraw it from each of the two successful edits. Preserve all other changes. The plan covers 15 variations on these five, two on the type regression and six on the handle.

* 12, SymPy 26955. Reject a negative order by raising ValueError. For the reverse check, keep conversion to an integer when present and remove only the rejection. The issue and comment do not specify the exception class.
* 41, Hypothesis 3246. Use the keyword dispatch check from the earlier repairs. In the thread edit, retain positional status on the recognized parameters instead. In the handoff edit, send positional-or-keyword arguments down the positional path. The earlier P+ variant is a known control if the digests coincide.
* 67, SymPy 22483. Recursively canonicalize the relational children before the loop. Return a Boolean if reconstruction produces one. In the augmented submissions use the unchanged arguments instead.
* 74, Hypothesis 3455. The new base stops on a skip. Add only the deletion of earlier errors in that case. Remove this deletion from the alternatives. Keep the earlier classification of an unrecognized exception in the original probe. The separately graded regression reports a failure instead of a skip.
* 86, dataclasses-jsonschema 110. Accept the literal argument name validate_enums in the base without changing its handling of unknown values. Rename this argument consistently within the two additions. These are checks on the availability of the option. Merely accepting the argument might be insufficient.

On 65, mpmath 854, the thread follows a proposed fix that incorrectly turns complex input into a real return when its imaginary part is zero. Add the type check to the thread edit and delete it from the handoff edit. Check whether the results exactly reproduce the opposite submissions. This decision was classified as conflicting with the accepted behavior. It has no separate choice program.

## Where an individual decision and the entire task came apart

On 72, Hypothesis 2970, both additions agree with the advice to add a handle. Neither passes the check on its contents. Keep the handle. In the first invalid wrapper independently replace the inner function with the original, supply the wrapper itself as the fuzz target instead of a factory, and apply both. Leave any other edits intact. This case is selected after observing a loss against both base samples.

Trace all cases with a separate passing decision check and a failing whole task, including the earlier base. These are 7, xarray 3228, and 42, dataclasses-jsonschema 105. Rerun the unmodified failing submissions for these two jobs to identify the failing checks and the distance between the two criteria. Share identical attempts by digest. Record a compact account without releasing private logs.

## Checks

Freeze the input and variation digests before evaluation. Work on copies through the existing edit parser. Keep all variants within the originally allowed locations. Run the original historical grader on every planned variation twice in separate restricted directories. Check the corresponding decision probe twice where available, reusing sealed evidence of identical programs and complete files. Record the failing selector named in advance, changes to other tests, nonexecution and any instability. For the diagnostics without an intervention compare the new failure list with the original. Inspect all differences. Report the outcomes and any contrary cases. No iterative retries to make a change work.
