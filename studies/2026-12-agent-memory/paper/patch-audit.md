# What actually differed in the 21 Opus repairs?

This descriptive check follows the first Opus scores at 91591c4 and the [repeat allocation](replication.md). So far we have inspected the grades and the earlier [point assessments](source-opportunity.md). We know which arms won and lost. No repeat answer has been produced. Keep this audit separate from the repeat comparison.

## Coverage

Look at every one of the 167 three-arm trials in which at least one answer passed and one failed. Keep all 21, in the original P order. For each of the three pairings, include it only if its verdicts differ. Name a plausible specific distinction in behavior using the submitted edits, test results and historical patch. Record malformed or inapplicable responses. Never infer a model's intention from its code. Provide a digest of each competing edit and enough detail about the failure to check the interpretation against the public change.

## Interpretation

Compare the difference in each pair to the particular earlier point already named with participant verdicts hidden. Preserve that point even if other observations look more relevant in hindsight. Classify as follows.

* **Different** means the edits diverge on the recorded constraint itself and the observed failing check concerns it.
* **Shared** means both edits retain it, or both depart from it, while the observed failure concerns another behavior.
* **Separate** means the failing check concerns another behavior, whether or not both implementations clearly agree on the point.
* **None** means the earlier audit found no specific point.
* **Open** means there is a point and the available evidence cannot tell whether the failure concerns it.

Use **Format** first where the grader could not apply an edit. Explain if the successful answer was also the one that agreed with the earlier point. For all comparisons including a summary, show whether the summary had conveyed that point according to the earlier audit. Keep raw and summary evidence distinct. If a new possibility arises outside the frozen point, describe it as post hoc. No code differences, even those that track a specific recommendation, identify why the model made its choice. In particular, ordinary sampling can account for a difference even on identical evidence.

Where the different behavior appears to decide a result, try to isolate it with a minimal change to a submitted repair. Freeze those changes before execution. Preserve the original grader and repeat targeted checks in separate restricted directories. Report all such attempts and any technical exclusions.
