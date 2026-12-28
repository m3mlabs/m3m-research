# How sensitive is the writer comparison to the assessor?

We added this diagnostic during [K](ownership.md), before extracting its explanations or grading its outcomes. Other writer panels were already open. The primary ratings and tests of K stay unchanged. A single assessor applies the [rubric](claims.md). This check asks how much a different reading could change the paired estimate. It cannot estimate an error rate or take the place of an independent assessment.

## What can change

Use the same two paired comparisons as K, first for the combined sample and then by starting state. Keep assignment, lookup results, record identities, retirements, targets, field weights and original July claims fixed. Only the grades on active explanations supplied by the workers may change. A given explanation and selection in one history has one key, even if two workers produced the same record. Its label for each field must agree across arms.

Calculate three possibilities.

* Count all partial descriptions as complete. This gives operational credit even to warnings previously judged insufficient. Keep the requirement for lookup and the veto for contradictions.
* Allow arbitrary exchanges between partial and complete. Find how far either direction can go and the smallest number of individual changes that can bring the observed difference to zero or past it.
* Allow any new label to be wrong. For this endpoint there are three distinct effects. A complete description contributes evidence when returned. An obsolete or incorrect rule vetoes the field even when the reader would miss it. A partial or absent description does neither. Allow any of the three effects for each mutable label, including implausible choices.

## Counting errors

One change affects one explanation on one field. Track both arms at once. For each field, enumerate the attainable combinations of supporting evidence and vetoes in each arm as explanations are added. Keep only the lowest cost to reach each state. Sum the paired scores over fields, weighting the two capture targets by three and the three upkeep targets by two so each history is worth six units. At each sum keep the minimum number of changes needed to reach it. A tie in the observed estimate costs zero to erase. If erasure is impossible, report that.

A single ambiguous note can cover several fields. Repeat the calculation allowing all the ratings for one history to change together for a cost of one, regardless of how many explanations it contains. Report both minima. These bounds concern the sign of the point estimate. They do not account for sampling uncertainty or imply that different assessors would choose the worst possible combination. The later release tests use executable behavior and are unchanged by every recoding.
