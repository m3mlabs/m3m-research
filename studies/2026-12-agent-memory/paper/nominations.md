# What changes when we look for a second earlier decision?

This is a retrospective comparison after reading both sets of judgments. We did it to check how much choosing an earlier release affects the apparent frequency of decisions. It changes no grades, prompts, model assignments or planned tests. We knew the overlap when we wrote this account.

## Align the populations

Start with the 952 reviewable requests in the [screening queue](../results/replay.csv). In [D](content-audit.md), an assessor examined at most one earlier candidate for each of 127 requests. Five had no available candidate. The candidate could come from outside the scheduled release calendar.

In the [inspection study](inspection.md), the same assessor considered all pairs returned through the calendar’s path index or the specified memory probes. Retain only `calendar=1` in [the ledger](inspection-pairs.csv). The 457 other rows came from a different eligibility test on selected Python projects. This leaves 1,924 pairs. Every selected pair entered review. Only 496 of the 952 requests contributed any pairs. The others can still have consequential history. The assessment reuses earlier judgments when the same pair occurs again.

Count a decision when an earlier change distinguishes plausible responses or the later work has to revisit a prior choice. Count each ordered pair once. Count each later request with any such pair once. For the 127 requests in both studies, distinguish a match to the same earlier release from a match to a different one. Check whether an earlier release that appeared through D alone qualified for the calendar in the first place.

The pooled sample of 127 was enriched for cross-file leads. Its 46 requests with a decision cannot estimate a population rate by simple division. Report the 258 distinct requests we actually identified across both reviews in the fixed queue. Leave every unassessed candidate unknown. One uncertain calendar pair would add one more request if counted. The code and the [per-request ledger](nomination-jobs.csv) make the incomplete coverage visible.

## How to read a zero

Reconstruct the original hash order and sample membership from the stored screen ranks. Recalculate D’s intervals by counting samples with integer binomial coefficients. The 27 leads are a census. Assume the first 100 ordinary requests in hash order act as a simple random sample from 925. For each possible number of positives in those 925, retain it when each inclusive hypergeometric tail for the observed count has probability at least 0.025. Add the observed lead positives and divide by 952. This reproduces the original two-sided calculation.

Zero D nominations had history as the first source supporting the point under the assessment rubric. The 95% confidence set runs from zero to 31 of 952. This is a statement about the single nomination rule and fixed labels under that sampling model. It puts no ceiling on lost information. As a sensitivity check, vary how many ordinary nominations would have been labeled history, holding the leads at zero. The alternatives in [the counts](nomination-counts.json) illustrate label sensitivity. They are hypothetical, with no claim about the true error rate.

A clue may let a specialist infer a rule without telling a new agent where to look or why the rule matters. Neither a zero nor a positive nomination proves that a reader had enough evidence. To measure the benefit of delivering a decision, the later assignment and its grading rule must stay fixed while access to that decision changes.
