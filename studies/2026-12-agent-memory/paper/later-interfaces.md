# What changed when the check stopped working?

This diagnosis follows the [later check protocol](after-integration.md). Keeping the old program gives a reproducible account of what a team could have run unchanged. An old program can fail even though the decision it was meant to protect still holds.

## Interface changes observed during historical replay

We examined the first three affected cases during the historical runs, then searched for a known SymPy move because the probe imports two private modules. We inspected adjacent revisions, committed four additional programs in 2fcf3e2 and tested them. This is an explanation after seeing changes to public interfaces. We have the original scores from the earlier studies. No checks on actual submissions in this follow-up had started when we examined the historical diagnostics.

* For [SymPy](https://github.com/sympy/sympy/pull/25511), try the new module name for the pathway first. Do the same for [the actuator](https://github.com/sympy/sympy/pull/25518). Retain the same sign check on both ends.
* For [xarray](https://github.com/pydata/xarray/pull/5580), inspect the rendered dataset. The formatting helper now takes an explicit row limit from its caller. Require two rendered variable names with a limit of two and all six with a limit of six.
* For [Click](https://github.com/pallets/click/pull/2217), require the callback to run once under the new spelling. Accept either the original null argument or the return value of the group. The later argument genuinely changed. The earlier issue concerned registration under the new spelling.
* For [Hypothesis](https://github.com/HypothesisWorks/hypothesis/pull/4034), supply the new keyword when required. In ordinary evaluation a dataclass's custom serializer must still take precedence. The program makes no claim about symbolic evaluation.

On both sides of all five transitions we used the earlier assignment’s interpreter. We required ancestry on the same first-parent chain. The first SymPy move, the xarray change, the Click change and the Hypothesis change each broke the original program. It was already broken by the second SymPy move. The new programs still separated the opening of the original assignment from its accepted repair. All passed twice on both sides of the five changes, on all four integrations and on 45 later openings and their maintainer repairs under their allocated interpreters. There are 34 SymPy, four xarray, two Click and five Hypothesis pairs here. Only one of the 45 has a path in common between the historical Python changes.

## Apply those four checks as a sensitivity

To avoid dropping every affected opportunity, retain all four adapted programs without further changes. Run each twice on every later submission linked to those four choices, including ones where the original check still works. There are 252 distinct test inputs beyond the 45 maintainer controls. Reuse the maintainer result for an identical change. Report the distinct inputs and all assignment counts separately. Compare the two possible policies of running only original checks or using these four manual updates. Preserve the earlier test history, choice scores, line observations and reversal analysis as originally specified. No automatic detector chose the four updates. No later worker saw them. This calculation cannot tell us whether a worker would have made such a correction or how long a human review would take.

For replication, run `python -B -m paper_lab.after_diagnosis --root .. --submitted` after the [historical checks](../review/REPLAY.md#following-a-decision-through-later-work). Use `review/after_extra.py` to verify the historical and submission digests together.
