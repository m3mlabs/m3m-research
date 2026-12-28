# When does agent memory help?

**The strongest evidence is for bringing a specific warning into the next task.** A search system can do this. A link can do it too. Across the public changes I examined, I could not establish a case where only a separately stored memory would preserve a necessary fact. That leaves the important product question open. How often does a grounded handoff improve a consequential decision after a strong search system has already done its best?

[Open the interactive report](../results/logs.html) to change the outcome, inspect a tool sequence and read each patch. The [verification guide](logs-run.md) documents the 102 new sessions. The earlier pilot, including local Qwen4, is [separate](../README.md).

## What we expected and tested

I expected a useful handoff to help most when the task omitted a constraint and the next reader had little reason to look for it. If a prior review was already sufficient, automatic retrieval should offer another route to the same fix. If the earlier work never specified what a future consumer needed, neither route could guarantee it. I also checked the maintainer's observation that Opus volunteers links more often than Sonnet.

We used Sol in Codex CLI and Sonnet and Opus in Claude Code. All had local search, Git, the released m3m plugin, 20 earlier links, fresh conversations and disposable checkouts. There was no visible countdown or speed reward. We kept three questions separate.

| Question | Test | Observation |
| --- | --- | --- |
| Does prior evidence change a patch? | Six ways to present the same Click history, then an ordinary review as a follow-up | 42 sessions fixed the requested bug. Results on the second path varied from 0/6 to 6/6. |
| Will a client create a useful link? | Seven matched coding tasks, three clients, a writable branch and no invitation | Sol saved on seven, Opus on one and Sonnet on none. Four of eight records added a useful implication. |
| Do real decisions return? | Screen 36 new production changes, replay two cases and vary the earlier review | Five direct returns. Four had useful evidence in the tree. The fifth was still described in a PR. |

## The Click bug separates availability from use

The earlier [context cleanup](https://github.com/pallets/click/pull/2800) changed how Click traversed commands. The later [completion repair](https://github.com/pallets/click/pull/2935) came 198 days later. We asked for nested completion. The same mistake could stop a chained command after its first child. We picked this case because the earlier study had already found an effect. The unit of generalization here is **one bug**.

| What readers received | Fixed chaining | Kept resources open through callback | Median output tokens |
| --- | ---: | ---: | ---: |
| Git and code, without the added worklog | 0/6 | 0/6 | 2,425 |
| Searchable worklog with the full review | 0/6 | 0/6 | 2,686 |
| Automatically retrieved full review | 6/6 | 5/6 | 5,198 |
| m3m pointer to the review | 2/6 | 0/6 | 2,844 |
| m3m excerpt from it | 4/6 | 1/6 | 3,303 |
| Specific m3m explanation | 6/6 | 0/6 | 3,221 |
| Follow-up with an ordinary review automatically retrieved | 3/6 | 4/6 | 4,924 |

All six readers with just the searchable worklog had both faulty code paths in ordinary tool results before editing. I found the earlier warning in none of those retained results. The ranker selected the right review. The more explicit review came from an agent invited to consider a handoff. The ordinary one came from the same client without that invitation. It named chaining as a check without explaining the second failure. In an offline search over 2,678 messages, paths, answers and session records, **both reviews ranked first in their respective corpora**. The underlying Git message ranked 71st among 2,654 Git records alone. The ranking uses BM25 with the task description. This is one lexical baseline.

The three linked versions used the same locations. All 18 reached readers, 16 before the first production edit. Hooks and explicit queries overlapped. In the pointer group [Opus followed the reference early](../results/logs.html#run-0c42ecd446a9), [Sol opened it after the first edit](../results/logs.html#run-19ffc49cdaa0) and Sonnet never opened it. These patterns repeated twice per client. A return is evidence of exposure. It cannot tell us what the reader understood.

Reversing just the chained traversal flipped the independent chaining result for all 36 original patches without changing nested completion or cleanup. Of the 18 successful chain repairs, 11 included tests that caught the reversal. The callback check came later. The full review warned about another resource issue that the short reason omitted. The shipped fix also closed contexts early. The token differences therefore include different amounts of work. They cannot establish savings.

## Saving a note is only the first check

All three clients explicitly queried m3m on every matched task. They opened the skill on seven, one and zero tasks respectively for Sol, Opus and Sonnet. The **one Opus versus zero Sonnet** difference is consistent with the maintainer’s experience and too small to support a model ranking. Sol also ran in a different client. In the earlier release reviews an explicit invitation gave 33/36 saves for Sol and 2/36 for Sonnet. Neither had volunteered a save in 18 ordinary reviews apiece.

Seven of eight new explanations were supported. Three covered the relevant locations fully. Four added an implication, three summarized visible behavior and one gave a misleading cause. [Opus hit two ambiguous selections](../results/logs.html#run-64146c790121) and kept the decisive retry line. Reversing the retry broke positional help while ordinary help still worked. [Sol produced correct Black code](../results/logs.html#run-001bd5e67397) but blamed a helper that preserved the newline in question.

A handoff also has to travel. In copied local stores all eight records survived a commit on their branch. None was visible on main immediately after a fast-forward merge. After `m3m land work/candidate`, all 16 locations worked on the next branch. This was a local release-plugin check. The study never touched team memory.

## Did upkeep change what a future reader would see?

On Click, both Opus and Sonnet repaired chaining twice with the specific explanation. Both wrote tests that caught the reversal both times. [Opus replaced the warning](../results/logs.html#run-5e89f149ad5d) in one attempt and [updated it](../results/logs.html#run-03750ef9f0c1) in the other. Sonnet left it unchanged twice. Sol revised it twice. The original guidance contained a useful rule and a now obsolete claim that the code still violated it.

In a [paired replay](../results/logs.html#upkeep), I held each of these six fixed code trees constant and changed only whether the memory edits carried forward. With those edits omitted, a read of the repaired function returned the old claim on all six. With the submitted edits landed, four returned revised text. Both clients’ read hooks marked the old note as proposed. Startup mentioned drift in aggregate. Direct lookup also showed which lines had drifted and displayed a diff. This demonstrates a difference in future exposure. Whether a reader would act on the obsolete claim is unknown.

## What real histories added

I froze one point or an explicit abstention per sampled change before screening 180 days of subsequent work. Of 36 origins, 18 stated the rule in the tree, three had additional Git evidence, nine showed the behavior while discussion better explained the choice, three had the selected point in discussion and three had no separate point. The [decision sheet](../results/logs-returns.csv) includes the five direct returns, two analogies, one regression check and the exclusions. These are judgments by one investigator. The selected projects are public, and some origins overlap. Missing private evidence and actual economic impact remain unknown.

**pytest had a discoverable rule.** The [original review](https://github.com/pytest-dev/pytest/pull/12122#discussion_r1527175886) explained that local plugin descriptions would be overwritten. A [later reviewer repeated it](https://github.com/pytest-dev/pytest/pull/12769#pullrequestreview-2277147643). The file also named its generator. All three archive-only readers protected the catalog. Across conditions, 11/12 settings survived a real refresh and detected planted mistakes. Claude Code blocked the hook edit in all eight Claude runs. Four Sol patches had the hook, and seven proposals passed when applied separately to the submitted settings. One Sonnet session made no edits.

The seeded note was still retrievable after 148 intervening changes. [Sol read the header last in an eight-file batch](../results/logs.html#run-158edb9c5534). The hook reported a limit. Two narrow lookups missed and Sol wrote a similar reason on the same header, also connecting it to the new setting. Replaying the read alone or first in the batch returned the existing reason. This is a concrete opportunity to improve delivery and avoid redundant records.

**attrs had an unresolved question.** [The earlier PR](https://github.com/python-attrs/attrs/pull/1328) flagged a converter at the end of a pipe. Its symptom was unspecified. The [follow-up](https://github.com/python-attrs/attrs/pull/1331) arrived 2.2 hours later, possibly within the same historical work session. All six earlier reviewers across the two projects left the store alone. We kept their ordinary answers and used a separate investigator-written link for each project.

On attrs, plain search found the warning in one archive-only run. The linked warning reached all three readers before editing, twice via search-triggered hooks and once via a file read. All nine patches passed their own regression tests, which failed when the patches were removed. All nine improved the inner function. Only two passed the later tests on `Converter.__call__`. [Opus](../results/logs.html#run-1d3130727852) and [Sol](../results/logs.html#run-991fef39f454) both replaced the inherited warning. Neither linked patch passed the later tests. The earlier warning lacked the specific expectation, and the data cannot establish that it caused either miss.

A separate diagnostic gave each reader each ordinary review. Opus passed with all three. Sonnet and Sol passed with none. Naming the actual consumer in the request led to **3/3**. That last condition deliberately uses hindsight. It shows the value of a clear acceptance condition, without establishing that an earlier writer knew it.

One prior review incorrectly claimed the adapter could not be called. Only the [Sol](../results/logs.html#run-ee7ef65cd173) and [Sonnet](../results/logs.html#run-c0a48a3d47b1) readers of that review replaced slot dispatch with a class method. [Opus disputed the claim](../results/logs.html#run-60894e81931a). Existing assignment behavior survived in all 21 patches. Sonnet added a failing test that assumed conversion was on by default. Enabling it explicitly made that test pass on the earlier code, on Sonnet’s patch and on the released change. Sol saved advice prescribing class-level dispatch. This is a plausible way for an inaccurate review to create more work and persist into the next session.

## What to do next

Run a [prospective study](logs-next.md) in one consenting team. Take consecutive cross-session tasks, with a separate sample of high-impact incidents. At assignment, freeze ordinary access to code, tests, history, tickets and permitted prior logs. Privately have the owner name the expected behavior, affected consumer, evidence date and plausible consequence before observing the reader.

1. Check where each needed fact actually existed. Separate available but missed, unavailable to this reader, contradicted, and never specified. A genuinely unspecified contract calls for clarification.
2. Compare ordinary search, automatic retrieval and search with m3m. First deliver the same text through different routes, then vary wording. Keep abstentions, stale advice, irrelevant notes and permission failures in the results.
3. Measure the later decision and the consequence of a miss. Report the fraction of tasks helped, severity and extra tokens separately. Preserve the ordinary writer answer even when it saves nothing. Test whether it already supports the same decision.

I would defer RL. Prioritize delivery and verification if they explain recurrent misses. Train selective capture only if valuable facts were available to the earlier worker, disappeared or became hard to find, and a grounded handoff reliably helped. Reward a correct downstream decision and penalize misleading advice, duplicate records and unnecessary work.
