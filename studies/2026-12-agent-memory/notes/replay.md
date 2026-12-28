# What survives a handoff?

**Start with [the data and a worked example](episodes.md).** We reconstructed 1,000 requests across 51 public projects and 14 languages. From this same pool we scheduled 59 jobs with stable tests and selected 127 requests for independent review. Nine requests are in both groups. The proposed training histories will be separate.

[Open the interactive report](../results/replay.html) to change the search depth, inspect a real timeline or filter the cases. [The run guide](replay-run.md) describes the private cache and checks.

## What we tested and why

A good memory can only help if an earlier worker had something worth preserving, a later worker needed it and ordinary tools left room for improvement. We expected many repeated files, fewer genuine dependencies and some prior decisions within easy reach of search. We tested whether we can reconstruct enough such histories without handing a worker the answer.

Each reader assignment uses a snapshot from before its pull request opened. It includes the dated issue, available discussion, a Git checkout with only reachable objects and a searchable archive of qualifying earlier changes. A separate writer assignment covers the change after integration. We recorded who could have handed work to whom. **This phase used no new agent inference or training.**

## What we found

| Question | Observation | What it changes |
| --- | --- | --- |
| Can we reconstruct the past? | Of 2,902 requests with an identifiable original issue, 1,123 published checkouts were newer than the PR opening. Moving back preserved all file changes in 389. The other 734 stayed out of the earlier replay. | Keep the original benchmark for comparison. Use the earlier version for the study. |
| Is there enough history? | In the 1,000 selected cases, 766 had an earlier request at least six months old. Prior discussions alone exceeded 131,072 Qwen4 tokens in 190. In 41 there was no earlier dated request in the collection. | Keep both long and short histories, including chances to abstain. |
| Do related changes recur? | 594 revisited a source file, 110 edited a line introduced by an earlier change and 14 followed two changes through the same block. | Treat each as a lead for review. A line can be incidental. A decision may span unrelated files. |
| Can search reach a known predecessor? | Across all project groups, for 187 pre-opening requests with a line link and at least 20 earlier documents, issue-only BM25 found a linked change in the first five for 104. Recency found 51. The random expectation was 18.9. Both found 31. | Give every agent strong search. Check the content it actually sees before its decision. A missed document can be irrelevant or recoverable another way. |
| Can we score a patch? | Across 412 pre-opening assignments checked, 167 reproduced the exact tests twice, all Python. In the queue, 59 of 170 checked did. | Add independent outcome review and broaden runtime support before inferring how often memory helps. |

Our [original search comparison](replay-search.md) on published checkouts found 165 of 301 by issue search and 71 by recency. We discovered the timing issue afterwards. In the stricter comparison above, the screening projects alone yielded 32 of 69 versus 26. Development projects yielded 55 of 78 versus 14. The search estimate changes with project mix. This single lexical query does not approximate everything a coding harness can do.

### Why even a large pool can produce a misleading study

Of the 1,000 queued requests, 952 passed the file checks. The other 48 contained absolute symlinks in Helm test fixtures. Of the 952, 899 have at least one possible earlier writer from the queue. Fifty-four writers have no eligible later reader inside the observation window. We cannot judge those records as wasted.

My earlier statement about short histories applied only to a subset. Across all 59 with reproducible tests the median archive has **33 documents**, compared with **18** across the 952. We attempted grading in just five Python projects. Of the 952, 782 have yet to be tried.

Within the 78 requests that edit a line from an eligible earlier writer, **11** have reproducible tests. Ten of those 11 come from one project. Nine have fewer than 20 earlier documents. A five-result search reaches a linked writer for ten. That search includes short archives and is separate from the 187-case comparison.

We also looked for earlier changes in different files. We combined explicit references with possible links between definitions and calls. The [27 candidates](../results/replay-cross-file.csv) span 12 projects. None are in the 59. A filter based on tests would miss all of them. Some will be incidental. The [review sample](../results/replay-review-sample.csv) also includes 100 unflagged requests to check what the screen missed. Neither comparison identifies the direction of bias in an estimate of memory value.

The 11 complete three-change histories with eligible writers span four projects. Only four also have a twice-tested reader, all from one project. A thousand repeated model runs on these cases would tell us little about maintenance across teams.

### A real m3m check

We linked a scripted explanation about percent scaling after [mpmath #847](https://github.com/mpmath/mpmath/pull/847). After [#859](https://github.com/mpmath/mpmath/pull/859), the anchor broke and m3m suggested line 1634. We kept the original in one isolated service and replaced the text and anchor in another. On the checkout for [#881](https://github.com/mpmath/mpmath/pull/881), both lookups returned one site at the queried location. One record was broken and the other resolved. Both were proposed.

The later request concerned significant digits. It might not need the earlier percent-formatting reason at all. The exercise establishes why we need separate measures of retrieval, link state, current truth and effect on the fix.

## Where I would use Era

[Eon describes time travel and enrichment](https://www.eon.io/blog/introducing-the-new-era-living-enterprise-simulations-for-ai-agents) across synthetic company systems. I would use it to surround a known decision with realistic support tickets, old documentation, chats, ownership changes and unrelated work. Freeze one company at each stage and reuse those exact snapshots for every model. Verify timestamps, record versions, permissions and paired differences before comparing agents. Keep generated truth and grading keys outside the agent environment.

The [local example](../replay_lab/company.py) runs without an Era account. At three real mpmath revisions we added a fictional customer contract. The earlier guide always says percentage points. In one history the customer keeps those units. In the other, the customer switches to fractions. The later code and ticket are identical. We checked the real formatter. An input of `0.5` must produce `0.5%` in one history and `50.0%` in the other.

Keep a searchable sign-off in the first condition. In a second, the original channel expires and an approved summary may survive. Keep all permitted ordinary logs and final answers in both arms. A third condition disallows transfer and calls for clarification. When the decision is withheld, the reader documents match exactly across histories before any authorized handoff. This measures the consequences of changing one fact. The prevalence of such facts needs consecutive intake from consenting teams.

## What to fund next

1. **Screen the frozen queue before buying repeated inference.** Separate reviewers assess earlier claims and later requirements under their respective dates. Retain abstentions, conflicts, negative cases and the 48 blocked assignments. Independently adjudicate whether an old fact changes an acceptance condition, where it survives and what a failure would cost. Review cross-file and unflagged examples too.
2. **Run the [paired study](scale.md) on independently judgeable work.** Keep the same search tools, approved logs and historical code. Measure ordinary search with and without m3m. Separately improve only the writer’s record, delivery of the same existing text, or maintenance after a relevant change. Compare repair with removal as well as leaving it alone. Track explicit lookup, search-triggered recall, other search, verification, first edit, regressions and token use.
3. **Spend more where the evidence supports it.** Compare Astra and Opus on identical work, with Sol and Sonnet providing comparisons within each harness. Analyze wins and harms by project and decision, including high-impact exceptions. If careful search closes the gap, count that as a useful outcome. Consider training only for a repeatable downstream gap that survives simpler improvements.

Public merged fixes omit failed work, many internal decisions and unlogged conversations. The sources are selected and may be familiar to the models. These results estimate neither team-wide prevalence nor a productivity or cost benefit from m3m.
