# Can downstream success train the writer?

The standard reviewer had 56 substantive opportunities. A fresh agent passed on 16 of the 64 later tasks. Eleven of those passes came from **empty handoffs**. Even if a training loop rewarded only successful implementations, most of these positive rewards would follow a review that saved nothing. Sometimes that is the right choice. To distinguish a successful handoff from credit for the reader's own work, try removing the inherited information.

## An offline check before training

I added this analysis after the standard trials, before assessing the [writer checklist](guidance.md). For each review, compare actual and empty readers on the same task, code, seed, instructions and budget. With no record, the two inputs are identical and we replay the same result. The export review has two later versions of the inventory. Keep both together, sum the differences and retain individual gains and losses. A win and a loss can cancel.

Each of seven review prompts has eight samples. Enumerate the 70 possible subsets of four samples from each prompt. A group varies if its four scores differ anywhere. This gives 490 **overlapping** subsets of the same 56 samples, useful for checking the variation a group-relative update could see. The subsets are not independent observations. We neither calculated policy gradients nor trained on these rows.

| Possible standard writer reward | Varying groups | Fraction |
| --- | ---: | ---: |
| Saved at least one record | 265 | 54% |
| Passed the four quality checks | 70 | 14% |
| Later passing patch count | 278 | 57% |
| Change in that count versus the matched empty reader | 35 | 7% |
| Change in passes with a final answer | 35 | 7% |

Of the 278 groups with varying downstream outcomes, 247 had identical paired differences. In 108, every writer left an empty store. All 35 groups with varying patch differences included the same lost setup case. There was no positive difference. A training signal dominated by that case might teach the agent to avoid writing. Restricting the sample to the five maintenance review prompts leaves 35 of 350 subsets with varying differences, still with no gain.

Variation in a proxy is insufficient. Giving credit for writing alone invites unnecessary restatements. A perfect audit can describe a valid decision whose next reader already has enough information. A negative difference can reflect a distracting unsupported note or simply a different draw after the input changed. Even the matched differences here use only one reader seed for each candidate in each future.

## A better unit of learning

In a fresh training split, collect several reviews at each identical opening state. Retain empty outputs. Cross each candidate with **the same set of reader seeds** and plausible future tasks. Use separate seeds for generating reviews and reading them. Charge for writing, retrieving and maintaining the candidate, including false leads on unrelated work. Include a future that invalidates the rule when supported by the history. Always check that the writer could have known it at the time.

For a first small batch, 12 independent histories with four candidate reviewers, two later tasks and four reader seeds require 48 reviews and at most 480 reader jobs with a shared empty comparison. Reuse the baseline for identical empty handoffs. This is a compute estimate for debugging the experiment. It does not size a confirmatory trial. Use observed between-history variation and a prespecified minimum useful gain to plan that trial.

Compare mean paired change in accepted patches per history with a separate cost and harm budget. Require new records to be truthful and grounded in the evidence then available. Include appropriate abstentions and repairs in the supervision. A later patch gain by itself cannot validate an unsupported claim. Start with audited demonstrations and preference pairs. Reserve group-relative training for tasks showing useful within-state variation on fresh data.

The [writer table](../results/facts/rewards.csv) has one row per review, with both receiver futures joined. The [summary](../results/facts/rewards.json) separates the original and guided prompts. Run `python3.12 -m memory_lab.rewards` after unpacking the archives. Use `--primary-only` for the original prompt alone.
