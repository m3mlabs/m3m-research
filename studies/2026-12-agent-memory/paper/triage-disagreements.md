# Where two readers of an issue disagree

This specifies the disagreement inspection in [J](triage.md). The first pass of test execution is underway. We have seen progress counts, earlier P+ results, the frozen [thread labels](triage-content.md) and the [reference controls](triage-decisions.md). We have yet to inspect J grades, participant edits or results from the decision probes. These explanatory categories cannot change any score or primary comparison.

Use the same ideas as the [earlier repair audit](patch-audit.md). Examine every J assignment with both a success and a failure among the fresh base, thread and handoff. Compare each pair with conflicting grades. Show the old P+ base side by side throughout, including its grade and whether its submitted edit matches the new base. Check the earlier failing tests, historical change and actual attempts. Trace specific failed tests on the applicable losing edits in a fresh restricted run. Report any inconsistency. Keep unparseable edits, withdrawals and failures to collect tests visible.

For each split pair, report the distinction that separates the submissions. A single explanation can cover two contrasts if it explains both. Use the first applicable rule below.

* **Format** if the grader could not apply the edit.
* **None** if there was no concrete nominated point.
* **Different** if the edit differs on the nominated point and the failed test exercises that difference. A calibrated decision probe that separates these submissions strengthens this interpretation. Record when the passing version disagrees with the suggestion.
* **Shared** if both edits implement the same choice concerning the point and the failure is elsewhere.
* **Separate** if the failure concerns a different behavior but agreement on the point is unclear or absent.
* **Open** if the evidence does not distinguish these possibilities.

Report any other plausible clue as an observation made after seeing the result. A comment proposing a specific patch is a strong form of help and the participant may also have seen the project in training. No causal claims about using a particular sentence follow from observing code that agrees with it. The paired estimates use all jobs regardless of these labels.
