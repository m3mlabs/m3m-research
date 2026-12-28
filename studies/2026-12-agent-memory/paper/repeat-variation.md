# How often would the answer have changed anyway?

The [repeat](replication.md) checks a gap in average improvement between two kinds of notes. There is another reason to repeat the same work. Equal average scores can conceal dependable changes in opposite directions on different jobs. Alternatively, a large number of individual changes can occur even when a note does nothing. This diagnostic asks how much variation is specific to the offered note.

We added this analysis after all 642 new calls and the first round of evaluation, while the second evaluation was running. We had seen the original discovery results, the number of completed jobs, the growing counts and some names and fingerprints of distinct edits in the test cache. We had yet to open the repeat grades or compute the new arm summaries. The diagnostic adds no model calls and leaves the original analysis and its error allocation unchanged. Use all three fresh rounds on the 107 enrolled assignments. Keep the discovery calls out. Treat the estimates as exploratory.

## Compare like with like

For each job and pair of **different** rounds, take the two base results and the two results with a summary. Compare base with base and summary with summary across these rounds. Compare each base with the other round's summary too. That makes two comparisons within policy and two across policies. Score one for a difference and zero for a match. Subtract the mean rate of differences within policy from the mean rate across policies. Average over the three pairs of rounds, then over jobs. Report the two rates separately. Also give the ordinary count of changes within a round when the two policies differ. That count alone has no same-input control.

Use three separate outcomes. Lead with the original binary test verdict, repeat with the requirement that both test runs pass, then use exact equality of the applied edit fingerprint. Give all submissions without an applicable edit one common fingerprint. Many ways of writing the same solution can make exact matches rare and this statistic uninformative. Report the rate of applicable edits. Retain technically uncertain grades with their scheduled verdicts, count them, and bound the contribution of any affected job by the full possible range.

## Why this contrast is useful

With binary grades let d be the summary grade minus the base grade in one round on one job. The difference between the two mismatch rates for rounds r and s equals d(r) times d(s). Verify this identity for every pair. A gain in both rounds or a loss in both contributes one. Opposite signs contribute minus one. A tie in either contributes zero. Count jobs with no split, one split, two agreeing or opposing splits, and three unanimous or mixed splits. Use the full 107 as the denominator.

Under independent rounds with stable success probabilities the expected product for a job is its squared difference in success probabilities. Under the same conditions the edit contrast is half the sum over all edit categories of the squared differences in their probabilities. These are differences in repeatability. They do not indicate which policy is better. For finite samples an estimate can be negative. Keep its sign. Do not take its square root, select tasks with split verdicts or count reused copies as new jobs. Common service effects, model changes and time trends can defeat the interpretation in terms of stable probabilities.

## Uncertainty and checks

Use the sample standard deviation of the 107 job contributions and a two-sided 95% t interval as a descriptive summary. Give the three round-pair estimates, the two original groups, equal project weighting, and estimates after omitting each project. Report mean directional changes in success alongside the stability estimate. Treat projects as fixed here. A few common issues or shared tests can drive the result.

Check a sharp null of no effect of the assigned prompt with a randomization reference calculation. Within each job independently exchange the base and summary labels in each round or leave them in place. Hold job order and the two observed answers at their positions. Enumerate the eight assignments per job and convolve their integer counts over jobs. Double the pair scores before summing so the edit analysis also uses exact integers. Report the fraction of assignments at least as far from zero in either direction as observed. This treats each seeded within-pair shuffle as a fair independent choice. It assumes no interference through client state, caches, or the timing of later calls. It is an exploratory reference, without multiplicity control or a claim of independent replication.

Verify the implementation on all 64 binary patterns and all length-six patterns over a small categorical alphabet. Check the integer convolution against direct enumeration over a few jobs. Publish job-level scores and fingerprints sufficient to reconstruct the analysis separately from the repeat's main summary.
