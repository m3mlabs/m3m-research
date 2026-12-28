# Separating a missing decision from an interrupted answer

In the first [historical](transfer.md) and [release](upkeep.md) reviews, 19 of 30 and 13 of 32 physical sessions respectively ended at a generation limit. All 32 ran into the 1,400-token turn limit with some of the session's 3,500 tokens still available. Some models may need most of the allowance to decide on a tool or write a response after a long investigation.

Repeat **all** assignments from both panels. Change only the per-turn allowance. Each generation can spend the rest of the original 3,500 tokens. The input limit, eight-call maximum, remaining-call cue, tools, model, sampling, role seeds, instructions, reference text, earlier records, repository snapshots and evaluation criteria stay fixed. Repeat the earlier reviewer too. Disclose differences in what it hands off. The same prompt can result in a different trajectory as fresh tool IDs enter context, even before a turn lasts longer than 1,400 tokens.

Check the starting prompt hashes, seeds, heads and opening calls for every pair. Report new and lost final answers, costs, verdicts and store changes. Keep original observations. Treat edits and commands as successful only when they occurred through the tool. No private reasoning or truncated answer is scored. Only fully generated responses enter the masked review. Count all incomplete jobs in denominators.

Keep the original leading-word verdict score. Check near misses of the form “Decision” followed by an otherwise valid verdict separately. For upkeep, inspect every restatement or replacement of the claim as specified in [the release rubric](upkeep.md). Credit a single accurately qualified, properly linked record that explains uncertainty and tells a later reader how to resolve it. Count a duplicate that leaves the old record drifted separately. Report whether the old claim still reaches the implementation with no visible qualification even if a deliberate check of drift would surface it.

Run once the previous model process has exited. Use the original private historical source checkout.

```sh
.venv/bin/python -u -m memory_lab.allowance
.venv/bin/python -m memory_lab.allowance --measure
```

Use the [historical labeling procedure](transfer.md) on `results/history-pooled` before interpreting the comparisons. Keep private source and raw review text local. Neither panel is a new project or an independent sample of engineering tasks.

## What the longer turns changed

All opening calls matched in each comparison. Both runs had the same earlier records, including the single actual historical handoff. Here “pooled” means any individual turn could use the remaining token allowance.

| Physical sessions | Final answers | Generated tokens | Seconds including tools |
| --- | ---: | ---: | ---: |
| Historical, 1,400 per turn | 7/30 | 63,733 | 1,513 |
| Historical, pooled | 19/30 | 64,168 | 1,543 |
| Release, 1,400 per turn | 19/32 | 39,986 | 737 |
| Release, pooled | 20/32 | 58,697 | 1,092 |

The historical panel has four writers, 26 distinct readers and six additional reader grades reusing the background trials. Counting those six assignments too, pooling gained 16 final answers and lost one. On the release panel it gained two and lost one. Eleven historical and 13 release sessions used more than the original limit on a turn. The comparison includes trajectory changes in addition to releasing the turn limit.

## Historical reviews

On physical reader jobs, answers increased from 6/26 to 17/26 and correct leading verdicts from 6/26 to 15/26. One new review said “Verdict” before a well-supported PASS and missed the leading-word check. Another incorrectly blocked a local change because it disputed the existence of a helper stipulated in the task. No trial hit the literal markers for the source statement about the final workspace line. Many nevertheless found the shared collector.

The stronger test pairs the two patches within a seed. A grounded pair needs a correct leading verdict and a supported explanation for each patch. The grounding checks include recognizing the final workspace position and keeping the proposed fix local to both doctor modes. The original had zero correct pairs under every condition. The [pooled results](../results/history-pooled/summary.json) were as follows.

| Handoff | Both verdicts correct | Both grounded |
| --- | ---: | ---: |
| Background | 0/4 | 0/4 |
| Actual | 1/4 | 0/4 |
| Curated | 1/4 | 0/4 |
| Inline | 2/4 | 1/4 |

One reviewer, the assistant, assessed the anonymous answer text against the historical source. The packet concealed condition and seed. Some answers quoted supplied information, and a few completion statuses were visible in a run log. The grades need independent checking before use for training. The stricter ordering and repair rubric can reject a valid narrow observation that the shared patch changes setup's output. In one case the reviewer diagnosed the ordering issue exactly, then proposed moving the new row earlier in the shared list. That leaves an extra setup row.

### A misleading win

In both historical runs only the third writer added a record. It named the change and pointed to workspace source without stating the order requirement. The full statement reached neither of the two subsequent reviews that inherited it. The curated statement reached five of eight. In the pooled run the third standalone review with the writer's record passed while the paired background review ended with a parsing error. The first difference in the tool results was simply the number of proposed records, 97 instead of 96. No evidence ties the extra correct verdict to the **meaning** of the saved text.

The following check works locally with the private raw rows and confirms that the first returned batch differs only in the count on both patches in both panels.

```python
from pathlib import Path
from memory_lab.transfer import load

for name in ["history", "history-pooled"]:
    _, rows, _ = load(Path("results") / name, 4)
    for patch in ["shared", "standalone"]:
        before, after = [
            [a for a in rows[arm, patch, 2]["actions"] if a["turn"] == 0]
            for arm in ["background", "actual"]
        ]
        assert before != after
        expected = [dict(a, output=a["output"].replace("proposed 96", "proposed 97")) for a in before]
        assert expected == after
```

## Release decisions and what the next agent received

All 32 agents in each run received both code and inventory and the original reason. A correct verdict alone is insufficient. Require a matching store state and evidence before the decision or write.

| Out of 32 reviews | Original | Pooled |
| --- | ---: | ---: |
| Correct leading verdict | 17 | 19 |
| Correct including “Decision” prefix | 19 | 20 |
| At least one accepted store action | 2 | 4 |
| Correct verdict, canonical state and prior evidence | 10 | 10 |
| With prefix and manually accepted restatements | 13 | 12 |

All jointly successful cases involved unchanged or pending evidence. Each run included one appropriate qualified rewrite of a pending claim and one duplicate of a still-valid claim that left the original raised. The pooled run also confirmed a stable claim and refreshed a reworded one. The successful refresh came in a session that never finished its answer.

When the constraint was lifted, three of eight original and four of eight pooled reviews said REMOVE. No agent tried retirement. In each run, all eight subsequent reads still received the obsolete claim without a startup or broken-link warning. When capacity was pending, seven of eight received the former definitive statement. Leaving a record open can be appropriate even when presenting its old text alone would be risky. These are distinct outcomes.

The explicit upkeep request changed the workload. In the pooled run, it yielded three accepted actions and five answers out of 16, versus one accepted action and 15 answers under ordinary instructions. Compare the [original](../results/upkeep/disposition.json) and [pooled](../results/upkeep-pooled/disposition.json) counts. No general claim about m3m or other agents follows from these two relationships.
