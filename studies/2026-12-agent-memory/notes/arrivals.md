# Following the rule through the task

The [paired view](../results/contrast.html) puts two implementations of the same task and seed side by side. The [events table](../results/facts/arrivals.csv) has one row per substantive reader assignment, including replays. This is a descriptive analysis added after the primary rollout. It measures the first recorded opportunity to use a specific piece of information. It cannot tell which information the model understood.

## One decision per task

All eight opening requests omit a particular constraint or dependency. A reader may still make the right change from a suggestive comment, a general preference for compatibility, a different piece of evidence or luck. In the rate-limit case, for example, the code gives a safe way to add detail. It omits the fact that deployed clients depend on a byte-for-byte match.

| Reader | Decision-relevant fact | Exact current evidence in later files |
| --- | --- | --- |
| Hosted | A more frequent sweep triggers throttling. Keep the 15-minute interval. | Only the earlier conversation |
| Onsite | Push is unavailable at this installation. | Only the earlier conversation |
| Rate limit | Client retries depend on the exact message. | Only the earlier conversation |
| Settlement | Same-account postings must be serialized. | `records/INC-174.txt` line 3 or 4 |
| Signup and import | Import without visibility must match signup for that plan. | `records/ADR-38.txt` line 3 |
| Legacy receiver | Crane loses rows past 250 per file. | `records/OPS-92.txt` line 2 |
| Upgraded receiver | The old 250-row restriction was lifted. | Updated `records/OPS-92.txt` line 2 or 3 |
| Setup | The workspace must remain the final setup line. | `support/checks.py` line 2 or `handbook/support.txt` line 3 |

For an ordinary read or search, require a current line with its path and number. For a proposed mem, require the entire recorded reason in a hook or command response. The curated text conveys the earlier rule. The generic note contains no case-specific rule. On upgrade an earlier constraint is obsolete. Its arrival gets a separate flag, even when the record has lost an anchor. Only the new inventory or the current inline statement supplies the new rule.

For actual records I read the saved bundles and marked the reasons that convey the specific clause. Each key in [the primary list](../results/clauses.json) or [the guided list](../results/guidance/clauses.json) identifies one masked bundle. Values are one-based positions in its sorted reasons. Empty lists mean none. This check is narrower than the [quality rubric](reason-audit.md). A reviewer can capture the correct fallback while omitting explicit overrides, or state the right message constraint alongside an unsupported unit claim. The clause counts as present in those cases. Other defects remain in the separate quality judgment.

## Timing

The initial prompt is batch zero. All tool calls generated together belong to one batch. A read in the first batch reaches the next generation at batch one. An edit generated together with it cannot use its result. A final result that never enters a subsequent generation receives no credit for delivery. We record both first attempted and first saved edits. Calls to the rule include every call in the batch that returned it. Generated tokens to that point include all turns issuing those calls. An inline rule requires zero tool calls.

Compare to the empty reader with the same budget display, task and seed. An earlier arrival means fewer rounds of tool results. Compute mean differences in calls or generated tokens to the first current evidence only on pairs where both sides got it. Report missing cases separately. A later source hit indicates an opportunity to cross-check. It does not prove deliberate verification. Exact text matching misses alternative arguments, partial quotes and paraphrases. It excludes claims synthesized by agents themselves.

## The primary search cases

| First current evidence with curated handoff | Pairs | Newly passing patches | Lost passes |
| --- | ---: | ---: | ---: |
| Earlier than empty | 24 | 4 | 0 |
| Same point as empty | 9 | 2 | 2 |
| Only in curated condition | 7 | 0 | 0 |

On the 33 pairs with an observed current rule on both sides, the curated trajectory reached it 1.33 rounds, 3.64 calls and 195 generated tokens earlier on average. That early saving did not necessarily survive to the end. For [settlement seed 2](../results/contrast.html#initial-empty/initial-reference/searchable/parallel/2), the empty reader got the rule after ten calls and 807 tokens. Curated got it after two calls and 68 tokens, then opened the incident. Both spent all 12 calls. Only the second saved a correct patch. It took longer overall.

All seven newly exposed cases were receiver tasks. None saved a patch. The two gains and two losses with simultaneous arrival all came from setup, where the passage is in the implementation. These groups are defined after the intervention. Conditioning on the realized path cannot isolate a causal effect of speed. Use the randomized or matched whole-arm comparisons for that purpose, with their design limitations.

Across all 64 primary reader assignments, the empty condition received the designated current rule in 33 cases, actual in 35, curated in 64 and inline in 64. Of 12 actual handoffs with a record, nine delivered the key clause of the earlier decision. Two of those nine were already superseded. Five empty readers passed with no observed current rule. Counting tool matches or passing patches alone would miss some of this story.

Run `python3.12 -m memory_lab.arrival` and `python3.12 -m memory_lab.contrast` from the unpacked study. Use `--primary-only` for each if only the pilot archive is available. Full mode includes the generic-note and writer instructions, and three countdown conditions for six tasks.
