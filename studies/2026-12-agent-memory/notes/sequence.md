# Did the agent actively retrieve the handoff?

In the [budget comparison](interactions.md), receiving a mem usually involved opening the relevant code. A reviewer who improves the choice of lines could influence many later sessions without those agents ever asking m3m a question. Rewarding a lookup each time a useful reason is delivered would credit the wrong decision.

## Count the first delivery once

Each cell below covers the same 48 maintenance tasks and seeds. All three conditions keep the usual code search, reads and m3m tools. Generic and curated have the same locations. The first contains a request to verify the behavior. The second contains an explanation specific to the case.

| Countdown | No record | Generic | Curated |
| --- | ---: | ---: | ---: |
| Attempted lookup or show | 21 | 32 | 28 |
| At least one such request succeeded | 15 | 24 | 23 |
| First complete text from a read hook alone | 0 | 37 | 37 |
| From hook and command in the same batch | 0 | 10 | 10 |
| From a command alone | 0 | 1 | 1 |
| Got the same text again through an explicit command before editing or stopping | 0 | 17 | 16 |

The single command-only delivery in both arms was a lookup of the export implementation after the inventory changed. The statement at that point describes the **old** limit. In the initial display each arm had 38 hook-only deliveries, nine ties and one command-only delivery. The [original report](findings.md) counts the first result in execution order. Here the first batch is a tie if both channels returned a full inherited reason. A batch of requests is generated together. Their order tells us nothing about which result the agent used.

The last row requires the same complete reason on a hook, then a successful lookup or show returning that text to a later generation. A command could also have furnished a handle, revision, evidence or another fact. The repeated text alone is insufficient to judge whether the request was wasteful.

## Follow the search

Limit the analysis to the five searchable cases. Require an exact current [source line](arrivals.md) from an ordinary read or search. Count visits separately from delivery of the mem. After a mem arrives, its old text on the upgraded receiver still counts as a delivery. Only the new inventory can supply the current rule there.

| Countdown, 40 assignments | No record | Generic | Curated |
| --- | ---: | ---: | ---: |
| Current rule in context by any route | 33 | 40 | 40 |
| Current source line delivered | 33 | 40 | 37 |
| Current source line before a saved edit | 17 | 25 | 15 |
| Inherited text, then a source result, then a passing edit | — | 24 | 15 |
| Passed | 17 | 25 | 15 |

The three events in the fourth row require separate generations. Observing them cannot establish an intent to verify. The source could have been found independently. A successful change might also have been possible from the code alone.

With the countdown, the generic note gained 12 passes and lost two against curated across the five searchable cases. Both readers received a current source line on 11 of the 12 gains and both losses. On the 12 gains the curated agent made no edit attempt in 11 cases and its edit was rejected once. Both conditions passed every patch they actually saved in this subset. The main difference is getting to the patch.

* [Settlement, seed 1](../results/contrast.html#countdown-reference/countdown-pointer/searchable/parallel/1) starts with the same five calls, including the incident on the second batch. The generic reader looked up the function, changed it and tested it. The detailed reader opened more records and reached the context limit.
* [Signup and import, seed 7](../results/contrast.html#countdown-reference/countdown-pointer/searchable/provision/7) goes the other way. Both saw the same decision in a read and later a search. The detailed reader updated both paths and ran the public checks. The generic reader ran out of generation tokens without editing.

Inspect the [session rows](../results/facts/sequences.csv) and [paired counts](../results/facts/sequences.json). Run `python3.12 -m memory_lab.sequence` after unpacking both archives. Each cell includes all assigned seeds, including any explicitly reused results. Treat the mixed four-seed fractions for actual handoffs as variation in the combined writer and reader. Use fixed inherited records to assess a reader policy alone.
