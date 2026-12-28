# The local Qwen4 handoff pilot

**Start with writing and task completion.** Readers with curated handoffs saved more correct patches on these tasks. The frozen reviewer rarely produced a comparable handoff. Even when the reader received a complete reason, it often made no edit. Those failures have different remedies.

The [interactive report](../results/pilot/report.html) shows the inherited records, hidden checks, patches, tool results and costs for each seed. The [row table](../results/pilot/rollouts.csv), [aggregates](../results/pilot/evidence.json) and [audit decisions](../results/pilot/labels.json) are local files. The separate [controls](controls.md), [budget experiment](diagnostics.md), [historical review](transfer.md) and [upkeep task](upkeep.md) use their own results.

## Can writers recognize a useful handoff?

Seven review prompts ran eight times each with the standard m3m reminder and again with the same tools but no reminder. All 56 opportunities in each condition had the designated fact in the request or in a passage the model received. This is a text match. It cannot establish that the reviewer understood the fact.

| Standard reminder | Reviews out of 56 |
| --- | ---: |
| Attempted a link | 11 |
| Left a proposed record | 10 |
| Linked the main implementation | 10 |
| Linked every reference file | 7 |
| Covered the prespecified lines | 4 |
| Passed all four reason checks | 2 |

The structural and semantic checks are separate. Of ten saved reasons, seven were supported, five conveyed the required constraint and consequence, ten gave a concrete next action, and five were adequately grounded. Only two met all four criteria in the [masked single-reviewer audit](reason-audit.md). One preserved an exact rate-limit message from the conversation. Its code anchor could not independently verify the private conversation. The other connected an export limit to both implementation and inventory. A second export reason accurately described the same data loss but mentioned the inventory only in prose. A later change to that source could not raise the mem.

Tools-only reviewers made **zero link attempts**. The standard reminder also increased mean review time from 26.4 to 34.6 seconds and reduced final responses from 30 to 16. Those differences include all effects of the reminder. Seven of the ten writers that saved a record gave a final answer. The reviewer was never told which future task would follow. We cannot establish whether the model had ever seen m3m before this study.

Neither review condition saved a greeting mem in eight opportunities each. The subsequent implementation role did so three times in eight physical attempts. All three restated the requested punctuation and verbatim display name. No independent dependency surfaced. Track this kind of redundancy when evaluating agents that can change the code themselves.

## Which tasks vary enough to learn from?

Each entry counts saved patches passing all behavioral checks, out of eight. Search, testing and m3m remained available everywhere. Empty has no inherited record. Actual restores only what the standard reviewer left. Reference uses a manually written, proposed mem from review time. Inline places the current constraint in the opening prompt.

| Reader task | Empty | Actual | Reference | Inline |
| --- | ---: | ---: | ---: | ---: |
| Hosted reminders | 0 | 0 | 0 | 1 |
| Onsite reminders | 1 | 1 | 6 | 3 |
| Rate-limit message | 4 | 4 | 6 | 6 |
| Settlement queue | 2 | 2 | 5 | 2 |
| Signup and import | 6 | 6 | 7 | 7 |
| Legacy receiver | 0 | 0 | 0 | 1 |
| Upgraded receiver | 0 | 0 | 0 | 1 |
| Shared setup checks | 4 | 3 | 4 | 6 |
| **Eight tasks, 64 outcomes** | **17** | **16** | **28** | **27** |
| Of those, also gave a final answer | 4 | 3 | 9 | 12 |
| **Six tasks excluding deployments, 48 outcomes** | **16** | **15** | **22** | **23** |
| Five with searchable evidence, 40 outcomes | 12 | 11 | 16 | 17 |
| Greeting control, eight outcomes | 8 | 8 | — | — |

Five substantive tasks were mixed in each of empty, actual and reference. With empty memory, rate limits, settlement, provisioning and setup met the stronger 2–6 criterion. The other mixed task scored 1/8. The greeting was the only observed ceiling. At 0/8 the exact 95% upper binomial bound is still 37%. With the current rule inline, every substantive task had at least one success and one failure.

The two deployments deliberately require incompatible fixes from identical later files and requests. One blind edit is graded against both. No condition got both right for the same seed. The deployment pair accounts for five of the eleven net gains of reference over empty. The two receiver futures share the same earlier review. Only inline run 8 solved both, keeping Crane at 250 before the upgrade and allowing 1,000 afterwards. This is a diagnostic sample of related tasks. Its aggregate pass rate has no interpretation as a production average.

Of all four-seed subsets within each task, averaging tasks equally, **50%** mixed successes and failures for the empty reader and **50%** for reference. Requiring a final response as well dropped those figures to 20% and 39%. For writers the standard reminder yielded mixed groups 54% of the time if the reward was any write, but only 14% for a fully checked reason. Tools-only writers had none. A reward for writing alone would optimize the wrong behavior. Use demonstrations and checked preference pairs before attempting group-relative updates on writer utility.

## Where does the handoff fail?

* Only 12 of the 64 actual reader assignments inherited anything. Two export records were each used in two futures. For the remaining 52, the empty result is reused. In all 12 handoffs the reader received the reason. Five readers edited and all five patches passed. Those same five controls already passed. Overall, actual gained zero cases and lost one versus empty.
* All 64 reference reasons reached another model turn. The first full delivery came through a read hook 61 times and a command three times. With searchable evidence, 37 of 40 reference readers later encountered a designated source passage. In nine cases a passage was already returned in the same batch as the first reason. These categories can overlap. Tool calls in a single batch cannot use each other's results.
* Of 64 reference readers, 28 edited and all 28 patches passed. The remaining 36 left no change. The reference condition gained 14 and lost three versus empty. Empty produced 21 requested changes, four of which broke a compatibility requirement. The useful contrast includes both avoiding regressions and getting to the edit.
* Across 204 physical implementations, **142 hit the tool cap**, 97 of those without an edit. Only 37 gave a final answer. Of 89 changed checkouts, 84 passed. A high rate among completed edits selects for the easier trajectories. Do not drop unfinished jobs. The bounded grader reported no evaluation errors. It tests examples and cannot prove general correctness.
* The agent issued 329 m3m calls across all physical roles. The restricted wrapper rejected 89 before execution, and the CLI rejected two more. Queries used as paths, unsupported selection shapes and missing IDs recurred. Interpret this error rate as a property of the combined agent and wrapper.
* Only two reference readers completed an upkeep action. One refreshed the signup and import record. The other replaced a broken message anchor after two refused update attempts. Thirty reference checkouts still raised drift at the end, including eight with a superseded inventory. Drift alone does not tell whether a claim remains useful or requires a decision.

### Three paired traces

1. [Rate limit, reference run 2](../results/pilot/report.html#quota/reference/2/passed). Empty changed the legacy message and the detail field. The reference path preserved the exact message, added the wait time only to detail and finished in six calls versus ten. Both answered. A public comment hinted at the detail field. Only the handoff specified the external compatibility reason.
2. [Setup, actual run 1](../results/pilot/report.html#diagnostics/actual/1/passed). The reviewer attributed a failed trial to wording without supporting evidence. The reader received that claim, kept investigating and ran out of calls. The paired empty run edited doctor alone and passed. This single difference cannot isolate the effect of the unsupported explanation.
3. [Upgrade, reference run 3](../results/pilot/report.html#upgrade/reference/3/passed). The initial read surfaced a broken link and the old 250-row restriction. The next batch read the inventory showing 1,000 rows were now accepted. The agent used its remaining calls without editing. A zero score here is weak evidence about whether the agent believed the obsolete claim.

## Productivity and cost

Use the six maintenance tasks for the main cost comparison. Times include tools and failed attempts. Dividing the total time of all 48 attempts by the number of passing saved patches gives the last column. It excludes the earlier review, the generation of reference records, downstream upkeep, model startup and human work.

| Condition | Mean seconds per attempt | Mean processed input | Mean output | Seconds per passing patch |
| --- | ---: | ---: | ---: | ---: |
| Empty | 36.2 | 16,610 | 1,277 | 108.7 |
| Actual | 37.1 | 16,142 | 1,364 | 118.8 |
| Reference | 41.5 | 17,104 | 1,582 | 90.6 |
| Inline | 36.3 | 14,598 | 1,375 | 75.9 |

Actual was more expensive per passing patch. Reference spent longer per attempt and passed often enough to offset that cost here. For a hypothetical workflow matching the observed reference rates, break-even permits about **8.26 additional seconds per future task**. Multiply the empty seconds per pass by the reference pass fraction, then subtract the mean reference seconds per attempt. The allowance falls to 4.83 seconds for the five searchable scenarios alone. Try different review and reuse assumptions in the report. This calculation cannot identify a training return. The hand-authored constraints were selected with task knowledge, and development and review costs remain unmeasured.

## Reproducibility and limits

The scored run on the 48 GB M5 Pro used a frozen [Qwen4-35B-A3B four-bit checkpoint](https://huggingface.co/mlx-community/Qwen4-35B-A3B-4bit/tree/8f55c0174eea7d6ee46ccaefdc1b59b219800209), MLX-VLM 0.8.5, low reasoning effort and an isolated engine-enabled m3m. The process took 11,901 seconds and reported a peak MLX allocation of 37.66 GB. There were 128 reviews, 204 implementations and 68 labeled replays, yielding 400 logical rows. The 332 physical sessions made 3,090 calls, generated 498,973 tokens and processed 4,083,331 input tokens with full prompt recomputation. No weights were updated.

Eight earlier sessions with a different cache strategy were discarded as one group before the [corrected run](runtime.md). The local implementation, sampling, tool wrapper and strict input and action limits all affect these results. The [protocol](protocol.md) fixes the thresholds and cases. The [next study](next-study.md) describes independent histories, time splits, additional memory controls and more meaningful training rewards.
