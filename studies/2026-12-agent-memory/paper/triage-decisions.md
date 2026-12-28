# Does the patch implement the decision?

This behavioral check supplements [J](triage.md). We know the comments and historical solutions, F grades, technical progress on P, P+ and operations to date. We have frozen the 114 nominations and historical assessments through commit e10cc58. We have not inspected P or P+ grades. J has no participant sessions yet. This analysis is retrospective with respect to the historical labels. It will not change the endpoint or any membership. It uses no new model calls.

## Why repeat a check on the same tasks?

A complete repair can fail because of a different requirement or even the exact wording of an error. The earlier discussion could still have changed how the contested choice was implemented. We want to measure these two steps on the same code. This matters especially for implementation suggestions, unfinished proposals and reservations expressed during a discussion.

Use all 24 nominations labeled as both a choice and required by an original failing selector. Evaluate the choice separately in the three J conditions and the earlier P+ baseline. All four attempts include the issue, localized code and results of search in earlier work. These are repeated outputs for 24 tasks. Preserve the exact selectors as a second, mechanical sensitivity. The added behavioral checks target a salient part of what those selectors cover. They can be narrower, more tolerant of surface form, or exercise the same contract on a different input. Preserve strict grades and show all discrepancies. Track clean runs, explicit rejections, missing APIs, lack of any submitted patch, and probe errors. Never repair a submission on behalf of a participant.

Write the behavior checks using the two frozen ratings and the historical evidence before reading any P+ or J repair grades. Run each on the original and accepted production trees twice, in separate restricted environments. Resolve setup errors using those two trees only. Keep all 24 visible. If a check cannot differentiate the original and accepted states on both runs, label it uncalibrated and give it zero weight in the behavioral comparison. Retain the selector comparison. Seal code and controls first. Execute submitted variants twice. Count confirmed passes over all calibrated tasks, record any inconsistency and report the possible range when an execution is unclear. Withhold all J grades until transmission judgments are fixed. The second request-only pass is an estimate of repetition noise. These checks cannot distinguish attention from availability or make this conditional subset representative.

## Concrete criteria

Use the permanent numbers in [the input index](thread-inputs.jsonl). For each require the following observable behavior. The corresponding implementation in [choices.py](../paper_lab/choices.py) spells out inputs, spellings and exception checks.

| Number | Behavior |
| ---: | --- |
| 5 | An attempt to rename an attached node is rejected with a diagnostic about the relationship, independent of exact wording. |
| 6 | The generic symbol retains its factor of three in the modulus. |
| 7 | The missing variable is named and explained in an exception beyond a bare lookup failure. |
| 8 | Empty grouping raises ValueError at construction. |
| 12 | A negative series count is rejected. |
| 16 | Unification produces a primitive modulus in the reported example. |
| 17 | The left limit is negative one. |
| 18 | A positive force pushes the two ends apart along the path. |
| 24 | Setting a row cap via the library options limits displayed variables. Accept either the proposed example keyword or the integrated name. |
| 36 | The noncommuting exponential remains in the numerator. |
| 40 | The additional linear equation receives a Bernoulli label. |
| 41 | An inner function that takes only keyword arguments works under a wraps decorator. |
| 42 | The proposed class keyword selects one property for serialization. |
| 44 | Constructing IdentityOperator warns about deprecation. |
| 47 | The proposed class keyword can turn off additional properties. Keep the default separate. |
| 56 | The newly named decorator registers a callback that actually runs. |
| 62 | The proposed false flag retains a non-identity kinematic coefficient. |
| 64 | A dataclass's custom JSON method wins without extra configuration. |
| 67 | Canonicalizing the nested equality gives true. |
| 69 | A self-referential deferred strategy can run in a recursive strategy. |
| 72 | A handle on an invalid test points at its original function. |
| 74 | An explicit skip beats a queued failure in the same run. |
| 86 | Disabling enum validation by the proposed keyword returns the raw value. |
| 94 | A supplied dictionary replaces a nested attrs instance as a value. |

One extra case illustrates a difference between failing and regression selectors. The two bounds for Hypothesis random and betavariate in row 38 share a branch in the original code. The new test preserving one for betavariate already passes before the fix. The strict nomination therefore remains compatible. Separately tabulate both named checks in both executions and in the historical controls. No reclassification, extra denominator, arm, or hypothesis test follows.

## Reference calibration after the plan

All 24 final programs separated the opening and accepted states twice. Three of the first versions needed a setup correction. For 18, importing the present-day module names failed for both trees. The old modules use a leading underscore. For 41 both states passed with the Hypothesis per-example deadline disabled. That setting bypasses the affected wrapper. Enabling a generous five-second per-example deadline activated it. For 56 the accepted implementation invoked the callback with None when no subcommand ran. The draft incorrectly expected the group function's return value. We corrected the expected argument. We checked the relevant code against the opening revisions and recomputed the probes before opening participant grades.

The first verifier compared the checkout against the earlier note's commit and rejected the mismatch. It now checks the opening revision in the replay table for all 25 tasks. The runner always used the opening checkout. To reproduce the table, run the reference phase listed in [the replay guide](../review/REPLAY.md), then use [the independent verifier](../review/decisions.py).
