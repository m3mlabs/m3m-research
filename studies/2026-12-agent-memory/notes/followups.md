# Can a coding agent leave a useful handoff?

**Qwen4 sometimes used a good memory to avoid a bug. It rarely wrote one on its own.** On six maintenance tasks sampled eight times each, 16 of 48 patches passed with an empty store, 15 with the agent’s ordinary handoff, 18 with a writer checklist and 22 with a hand-written memory. Giving the current rule directly in the prompt yielded 23. I would repeat this in the intended coding harness before paying for training. [Open the short report and token calculator](../results/overview.html).

## What I tested and why

The [original question](protocol.md) was whether an agent would save a non-obvious decision during a review and whether a fresh agent would use it later. I expected a reminder to increase writing, the greatest benefit when search could never recover the decision, and some risk from old decisions. If the model always failed or always succeeded, we would learn little from ranking its attempts.

I ran frozen four-bit Qwen4-35B-A3B locally through MLX. One conversation reviewed a fixed Python change without seeing the future request. A new conversation got the later repository, the task and the assigned memory store. Every condition kept ordinary search and m3m. I traced when a specific missing fact reached another model turn, then checked the saved code against hidden tests. A patch could pass even if the agent never sent a final answer. I counted those separately.

The result depends on three steps.

1. **Write.** With only tool descriptions, reviewers saved nothing in 56 opportunities. With the normal reminder, ten reviews saved something and two met all four quality checks. An exploratory checklist improved that to four good handoffs in 56 opportunities.
2. **Find and use.** On the five tasks with searchable evidence, a hand-written memory raised exposure to the current rule from 33/40 to 40/40. When both sides found it, the linked version reached it 195 generated tokens earlier on average. None of the seven newly exposed readers saved a passing edit. Knowing where a rule arrived helps explain a result, but exposure alone is a poor training reward.
3. **Maintain.** In one follow-up incident, 11 repairs succeeded. Nine still surfaced the stale explanation on the next read. Testing code alone misses that failure.

There was room to improve. Five of eight substantive tasks had both successes and failures with an empty store. With the rule in the prompt, all eight did. The two additional tasks deliberately require incompatible installation choices, so the main maintenance comparison excludes them. The task counts below are repeated samples from a few related histories.

## What did the agent actually have?

I used a [custom Python tool loop](../memory_lab/agent.py) with the [real m3m CLI in an isolated repository](../memory_lab/workspace.py). The wrapper sends Claude Code style events to m3m. Python runs the agent. The model had no host shell, Git history, `rg`, regex search, semantic index or network access.

| Tool | What the coding agent could do |
| --- | --- |
| `search(query)` | Match one case-insensitive literal in paths or lines. Return up to 50 numbered hits. Search itself never triggered recall. |
| `read(path)` | Open a listed file with line numbers or read the m3m skill. Every project path was listed up front. |
| `edit(path, old, new)` | Replace a unique exact string in a Python file. Only the implementer could edit. |
| `test()` | Run nine public smoke tests using a restricted interpreter. The hidden checks stayed outside the agent’s tools. |
| `m3m(command)` | Request lookup, show, status or drift, and link, update, retire or confirm within the wrapper’s limits. Startup, file reads and edits could supply context automatically. |

The model chose a batch of tools before it saw any of their results. A read and an edit in the same batch cannot demonstrate that the edit used the read. In the separate [historical review](transfer.md), the agent could read at most 32 lines at once, search by literal with an optional path prefix and receive up to 12 hits, or call m3m. It could neither edit nor run tests there.

## One concrete handoff

Compare [two attempts to fix the same rate-limit error](../results/contrast.html#initial-empty/guided-actual/maintenance/quota/3). The browser needed to show a wait time. Only the earlier reviewer was told that old clients match the error message exactly. The files hinted at a separate `detail` field. With an empty store the implementer rewrote `message`, passed public tests and broke retries.

A reviewer given a short checklist linked the compatibility rule to `api/limits.py:5` and the retry handbook. The next agent got the rule on its first read, preserved `message`, added the wait time to `detail` and cited the memory in the patch. It passed the hidden checks. The same record also made an unsupported type claim. Rewarding every memory followed by a successful patch would teach that mistake too.

## Can the agent create useful memory?

The [original screen](findings.md) and [checklist trial](guidance.md) used the same frozen model and tools. Each writer reviewed the current work without knowing the later assignment. Seven substantive reviews at eight seeds gave 56 opportunities per condition. The evidence was present in the request or a result in all of them. Eight extra reviews of a greeting served as a routine control.

| Per 56 opportunities | Tools alone | Standard reminder | Reminder and checklist |
| --- | ---: | ---: | ---: |
| Tried to link | 0 | 11 | 11 |
| Saved at least one record | 0 | 10 | 9 |
| Covered every required file | 0 | 7 | 8 |
| Covered the designated lines | 0 | 4 | 7 |
| Passed the four quality checks | 0 | 2 | 4 |
| Passed all four checks and finished the review | 0 | 2 | 3 |

The two prompted arms each produced ten individual records. One guided reviewer saved two overlapping records. None of the review conditions saved a greeting record. The standard and guided reviews finished 16 and 15 times respectively, including reviews with no record.

The [audit](reason-audit.md) checks truth, a useful explanation, a concrete future action and grounding against the supplied material. Among nine guided bundles, seven passed truth, six usefulness, nine actionability and six grounding. Four passed all four. Of those four, two depended on a private conversation. The other two linked local evidence. Three of the four survived the additional test of excluding redundant assertions. One assistant made the judgments with outcomes and seeds hidden. The checklist condition was known. These are candidate labels for another reviewer.

## Did the actual handoffs help?

Each reader starts fresh, with ordinary search and m3m available. Empty discards review records. Standard and guided inherit only what a reviewer actually saved. If nothing is inherited, reuse the empty trajectory with its original grade. Curated uses a manually checked review-time reason. Inline gives the current rule immediately.

| Saved patches passing hidden checks | Empty | Standard | Guided | Curated | Inline |
| --- | ---: | ---: | ---: | ---: | ---: |
| All eight substantive scenarios, out of 64 | 17 | 16 | 20 | 28 | 27 |
| Also produced a final answer, out of 64 | 4 | 3 | 7 | 9 | 12 |
| Six maintenance scenarios, out of 48 | 16 | 15 | 18 | 22 | 23 |
| Five with searchable evidence, out of 40 | 12 | 11 | 13 | 16 | 17 |

Only 12 standard and 11 guided assignments inherited anything. Every such reader got a saved reason. Across all 64 assignments the [designated current rule](arrivals.md) reached the agent 33 times with empty, 35 with standard, 39 with guided and 64 with curated or inline. Two guided deliveries contained the former receiver restriction. Only the new inventory established the current rule.

The guided handoff gained three passes and lost none against empty. Besides the [rate-limit fix](../results/contrast.html#initial-empty/guided-actual/maintenance/quota/3), an [onsite reader](../results/contrast.html#initial-empty/guided-actual/all/onsite/2) kept push disabled and reduced the sweep interval. An [upgrade reader](../results/contrast.html#initial-empty/guided-actual/searchable/upgrade/8) got the obsolete limit, read the new inventory and correctly raised the limit. Those two readers stopped at a budget limit after the edit. The fourth gain over standard came from [omitting an unsupported note](../results/contrast.html#initial-actual/guided-actual/searchable/diagnostics/1) and replaying empty. Two of the three winning guided records failed the full quality audit. Rewarding the outcome alone could reinforce unsupported claims.

## Why add a countdown?

The original pilot had **no time limit in seconds**. I chose nine tool calls per review and twelve per implementation to bound local work and give each run the same opportunities. Those choices were arbitrary for longer jobs. Each call in a batch spent one slot. The model also had 3,500 generated tokens per session, at most 1,400 per generation and a practical input limit of 6,144 tokens per turn. In the first screen, 142 of 204 distinct implementations hit the call limit. Of those, 97 had made no edit.

I then asked whether agents were losing track of the limit. The original prompt stated it once. The [follow-up](../memory_lab/budget.py) appended the remaining count after each batch. At zero, it said “No calls remaining. Give your answer now.” No extra calls or generation allowance were added. This changed the instructions as well as the count. Its effects on final answers are especially hard to attribute to planning alone. The writer checklist was a separate experiment.

Each row covers 48 implementations on the same six maintenance tasks. All 144 matched opening actions agreed before the first reminder. [Compare individual runs](../results/contrast.html) or inspect the [288 decisions](../results/interactions/decisions.csv).

| Call limit shown | Inherited state | Passing patches | Pass plus reply | Output tokens per attempt | Output tokens per pass |
| --- | --- | ---: | ---: | ---: | ---: |
| At start | Empty | 16 | 4 | 1,277 | 3,832 |
| At start | Generic note | 17 | 5 | 1,409 | 3,978 |
| At start | Curated reason | 22 | 7 | 1,582 | 3,452 |
| After each batch | Empty | 23 | 22 | 1,818 | 3,795 |
| After each batch | Generic note | 32 | 29 | 1,914 | 2,871 |
| After each batch | Curated reason | 23 | 23 | 1,927 | 4,021 |

Even with an empty store, reminders led to seven more passes. Each attempt used 42% more generated tokens. Generated tokens per pass barely changed and processed input per pass fell from 49,830 to 32,759. A gain at the same maximum allowance can reflect a change in how much of it the agent actually spends.

The generic note asks for verification. It contains no task-specific rule. Like the curated reason it points to hand-picked passages and can expose earlier content. The comparison changes words, token length and subsequent sampling. It cannot separate the effect of locations from that of the reminder to verify.

* **Budget visibility changed completion.** Across the three conditions, tool-limit stops fell from 111 to eight. Generation-limit stops rose from seven to 40. Passing edits increased from 55 to 78 and passing edits accompanied by a final answer from 16 to 74. The answer itself can still be wrong.
* **Location and wording interacted with the budget.** With the countdown, the generic note gained 14 patches and lost five against empty. It gained 12 and lost three against curated. Curated gained seven and lost seven against empty. On the six blocks outside the earlier budget check, the counts were 16, 23 and 16 of 36 for empty, generic and curated. This extension followed inspection of the initial results.
* **Most of the difference came after finding the rule.** On the five searchable tasks both linked conditions delivered the current rule in 40/40. Both sides got a current source line on 11 of the 12 wins of generic over curated. The curated agent attempted no edit on 11 wins and had one edit rejected. The [sequence analysis](sequence.md) separates automatic delivery, active commands and subsequent source checks.
* **Variation remains.** In the countdown condition the greeting is excluded and the only 8/8 cells were setup with the generic note and rate limits with curated text. Empty still scored 0/8 on the legacy receiver. For the three conditions, 61%, 59% and 51% of four-seed subsets mixed passing and failing patches, averaging the six scenarios equally.

The [sensitivity check](../results/facts/sensitivity.json) resamples eight whole seed blocks with replacement and enumerates the distribution exactly. Its central 95% range for extra passing patches per 48 was −1 to +11 for curated versus empty under the initial display, −5 to +6 with the countdown and +2 to +15 for generic versus empty with the countdown. Dropping both receiver tasks leaves +6 in the last contrast. These ranges describe the observed seed variation conditional on these scenarios. They cannot represent uncertainty across repositories or correct for exploring several interventions.

## Does a successful patch leave a safe store?

[Follow the rate-limit incident](../results/incident.html#3/1) from review to implementation, repair and the next scripted read. The experiment reused three real failures on one synthetic task. After support disclosed the contract, agents fixed the code 11/12 times whether or not they inherited the earlier implementer's misleading note. Of the 11 successful repairs with an inherited note, **nine still surfaced the old reason**. Eight gave no drift or broken-link warning on startup or read. One returned conflicting explanations. The two updates corrected the text but missed the supporting incident line. The [separate release review](allowance.md) likewise found correct decisions without store changes.

The [historical experiment](transfer.md) used a real 309-file repository snapshot and 96 proposed records from earlier commits. Their texts alone were about 11,464 tokens against a 6,144-token input budget. Opening a file at its start surfaced 17 of the 96 reasons. Reading a surviving passage at its current location in a fresh session surfaced 95/95, including 31 moved passages. The [scripted probe](reach.md) knew the right location. It measures tool behavior.

On the real review task, the actual writer recorded a vague change description in only one of four runs of the same history. Its reason reached neither later review that inherited it. Yet one extra paired verdict was correct in the longer-turn run. The [first observation that differed](allowance.md#a-misleading-win) was the count of proposed records. A change in outcome alone would have misattributed that gain to the content. This was one relationship, and the earlier project history had little competition on that exact location.

## What did a passing patch cost?

Use **input and output tokens per attempt and per passing patch**. The table charges one review and one implementation per assignment. The baseline pays for the same standard review and discards its memory. Both receiver futures pay for their shared review. Per-pass figures divide all 48 attempts’ tokens, including failures, by the number of saved patches passing hidden checks. These runs used the original display throughout.

| Workflow | Passes | Input per attempt | Output per attempt | Input per pass | Output per pass |
| --- | ---: | ---: | ---: | ---: | ---: |
| Discard review records | 16 | 24,752 | 3,028 | 74,257 | 9,085 |
| Standard | 15 | 24,285 | 3,115 | 77,711 | 9,968 |
| Guided | 18 | 24,732 | 2,959 | 65,953 | 7,889 |

With the checklist, cost per attempt was close to the discard baseline. **Two more passes** made input per pass 11.2% lower and output per pass 13.2% lower. The estimate depends heavily on a few outcomes. Resampling the eight seed blocks on these same tasks put the central 95% of input changes between 35.1% less and 0.7% more per pass. For output the range was 1.5% to 36.4% less. This excludes 256 of 16,777,216 ordered draws with no passes in a comparison arm. It says nothing about variation across projects.

**Adding a review solely for memory changes the conclusion.** An empty reader alone cost 49,830 input and 3,832 output tokens per pass. A guided review plus one reader cost 65,953 and 7,889. One later use did not repay the extra review. We did not measure long-term reuse, human rework, training or ongoing upkeep costs.

For a token-priced service, multiply each token count by its own price per million, add them and divide by one million. [Try your prices](../results/overview.html#cost). The local runtime [reprocessed the full prompt](runtime.md) each turn, including previous turns. Output includes reasoning, tool requests and replies. Cached input would need separate accounting. Seconds measure the local model and tools inside the agent loop, excluding loading and grading. They help plan machine occupancy and latency. A spot GPU estimate needs its own measured throughput, utilization and hourly rate.

## What I would run next

1. Use the intended coding harness with its normal shell, search, editing, tests and m3m hooks. Measure several realistic token budgets with a loose emergency call limit. Keep the countdown as a separate diagnostic. Compare passing patches, completed submissions, input and output cost at each budget. Test the writer checklist with the same reader settings, including a control with equally many unrelated records.
2. Sample earlier reviews before knowing whether they will be revisited. Keep no-write cases. Test the same candidate handoffs across independent reader seeds and later tasks, including changed and disputed evidence. The [data plan](next-study.md) describes historical sampling and optional [Era](https://www.eon.io/era) tickets and conversations. We used local fixtures and Git history.
3. Start with independently reviewed demonstrations and preference pairs for evidence selection, abstention and upkeep. [Writer reward analysis](rewards.md) found variation in raw later success in 278 of 490 overlapping four-sample groups with the standard reminder. Only 35 varied against matched empty readers, all from one loss. Guided produced 105 varying differences, driven by three gains. Reserve group-relative policy updates for fresh states with repeatable variation and verified outcomes.

The [resource ledger](../results/resources.json) covers 827 physical sessions and 149 reused assignments across all studies, totaling about nine hours of measured session time on a 48 GB M5 Pro. Peak reported MLX allocation was 37.66 GB. The [runtime check](diagnostics.md) found identical token IDs on 14 probe inputs but different next-token probabilities across two local text implementations. Only 17/48 first actions matched on a separate replay across implementations. Before moving to spot instances, compare the serving runtime on saved multi-turn states. All measurements here use frozen four-bit Qwen4. There were no weight updates.
