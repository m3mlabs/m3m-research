# Can a useful handoff change the next fix?

**Keep Qwen4 for the local rollouts.** Give it real work, full search and an empty store. Separately, let the same model inherit a good record. The first experiment tells us what happens in use today. The second tells us whether better capture could help that reader.

[Explore the JuliaSyntax timeline](../results/replay-julia.html) · [Inspect the Python cases](../results/replay-challenges.csv) · [Reproduce the checks](challenges-run.md)

## The kind of history worth looking for

In JuliaSyntax, one team fixed a parser problem in stages. A reviewer could reasonably believe the first repair covered more than the tests showed. We can measure exactly how far it went.

| Historical change | Single statement | Whole input used by the interactive prompt |
| --- | --- | --- |
| Before [#397](https://github.com/JuliaLang/JuliaSyntax.jl/pull/397) | 5/5 | 5/5 |
| #397 improves a missing-delimiter message | 0/5 | 0/5 |
| [#518](https://github.com/JuliaLang/JuliaSyntax.jl/pull/518) restores detection of unfinished calls | 5/5 | 0/5 |
| [#538](https://github.com/JuliaLang/JuliaSyntax.jl/pull/538) tests both paths | 5/5 | 5/5 |

Those are five examples of **one regression**. A comment after a `let` binding failed before #397 and needed a [separate fix](https://github.com/JuliaLang/JuliaSyntax.jl/pull/566). A blanket claim about comments would still have been wrong after #538.

At #518 the code already exposed both paths. The new examples exercised single statements. A useful handoff could point to the test and caution that whole-input behavior needed checking. That is a retrospective illustration. An independent writer must see only the evidence available then. A reviewer who actually tries both paths could make a stronger claim.

I took [12 consecutive assignments](../results/replay-julia-window.csv) in this project from the existing 1,000-request queue, including eight other jobs. Other commits occurred between them. Each focused request check failed on its parent and passed at integration twice. These diagnostic checks have narrower coverage than the Python benchmark. We have yet to measure how an agent responds to this history.

## Does linking the right lines actually matter?

I wrote an example note after #518, then revised it at #538. I linked the revision to the caller and the tests. In a second copy I kept the same wording and added one link to the helper that finds the last significant byte. By the opening of #566, that helper had moved from `src/parse_stream.jl` to `src/core/parse_stream.jl`.

| First action at #566 | Caller and tests | Also linked the helper |
| --- | --- | --- |
| Search the source tree for the helper name | No full note | No full note |
| Search the new file for the same name | No full note | Revised note |
| Read 20 lines around the helper | No full note | Revised note |
| Read the test file | Revised note | Revised note |

Both searches returned the definition. A subsequent explicit lookup at that line found the note only with the extra link. The untouched version still surfaced the original note on a test-file read. [Two runs](../results/replay-julia-delivery.json) used m3m 0.1.2, a local service and a fresh client per action. I scripted Codex hook events. These results establish that grounding and search scope can change what reaches a reader. How often Qwen takes those paths and whether the note improves its patch remain open.

## How to select more cases

Start from a real regression report, a change that narrows an earlier promise, or a second consumer that uses a different path. Trace the dependency back to a decision an earlier worker actually faced. Keep the intervening work. Classify whether the later issue already points to the answer, ordinary search finds it, or it takes an experiment to discover it. Freeze these labels before sampling Qwen4.

I also screened [614 possible handoffs](../results/replay-challenges.json) among 59 Python jobs. With selected branches disabled, six later jobs passed their new checks while an earlier test failed. For two jobs all published regression checks passed too. These are deliberately introduced faults. A missed test can also reflect an incidental dependency.

The strongest example involved [preserving a missing value before enum conversion](https://github.com/s-knibbs/dataclasses-jsonschema/pull/88). Five other assignments later, [the property work](https://github.com/s-knibbs/dataclasses-jsonschema/pull/105) touched that code. Seven omissions broke the older test. Only one passed its pre-#88 version and failed the strengthened version. That was the missing-value guard. The earlier discussion ranked 16th of 18 by issue-text search. In [a Hypothesis case](https://github.com/HypothesisWorks/hypothesis/pull/3237) the earlier discussion ranked first of 39. Keep both. The agent can also search code, Git, tests and logs.

Use these cases to find mechanisms. Retain the [random audit](episodes.md) to estimate how often opportunities arise in the eligible pool. A company estimate needs consecutive work from a consenting team. For an external check, [VibeMemBench](https://arxiv.org/abs/2609.23570) selected tasks where experience improved a reference solver. [Twenty overlap](../results/replay-transfer.csv) with our 952 exportable requests. Only one has repeated local grades. Its own solution trajectory must stay hidden.

## What to do if Qwen rarely writes

The [pilot](followups.md) used a short custom loop. With tool descriptions alone, 0/56 reviews saved anything. A normal reminder yielded 10/56 saves and two fully grounded handoffs. On six maintenance tasks sampled eight times each, 16/48 patches passed after a reset, 15/48 after the ordinary handoff and 22/48 with a curated record. This motivates a better test. It gives no reliable estimate of expected gains.

1. Use the same frozen Qwen4-35B-A3B checkpoint locally. Try OpenCode with the shell, file reads, edits, tests, search and m3m. Validate multi-turn inference, tool calls and hook delivery before scoring it. Keep the standard m3m reminder fixed. Measure tools-only behavior separately. Use fresh chats, no visible countdown and no reward for tool use.
2. Run whole histories with empty starts. At selected later tasks hold checkout, logs, task, harness and sampling settings fixed. Compare reset, the actual store and a record written from earlier evidence alone. Reuse identical empty states. If the record never arrives, supply the same text directly as a diagnostic. Where evidence changes, replay an untouched and a corrected record. Trace the first useful evidence from search, read hooks or explicit recall and the subsequent action.
3. Score completed fixes without regressions. Track wrong advice, tokens and effects on unrelated jobs. If a record in the prompt helps but a linked one does not arrive, investigate retrieval. If it arrives and the agent misapplies it, work on interpretation. If a good link helps but self-written stores do not, inspect capture. If repairing the same link reverses harm, prioritize upkeep.

An empty store throughout gives no examples of a beneficial write for outcome-only RL. If curated links help and spontaneous writes stay rare, bootstrap a separate training split with a few audited saves, revisions and justified abstentions. Remove the extra guidance and retest from empty on unseen histories. Start RL only when alternative histories lead to repeatable downstream differences. Check the [persistence gain and absolute task score](episodes.md) together.

If the natural rollouts provide enough variation, keep the training objective simple. Give one shared policy credit for later successful tasks that its earlier actions could have affected. Compare forks from the same point. This leaves room for the model to discover when to write, retrieve or update. An improvement that survives a full memory reset may come from better coding alone.
