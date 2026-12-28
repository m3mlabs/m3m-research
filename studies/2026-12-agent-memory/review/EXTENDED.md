# Interpreting the later experiments

The [reader guide](README.md) starts with whole releases, captured rules and testable public repairs. This guide follows the later comparisons into their ledgers. Start in the extracted `coding-memory` directory. Data filenames below are relative to `paper/`. Protocols state which results were known when a new question was posed.

## Which outcome am I looking at?

`python3 -B review/check.py --group estimates` reconstructs the [40 main comparisons](../paper/forty.md). The results live in `forty.csv`. The [index code](estimates.py) joins them to the corresponding study reports. Use the labels and denominator with each estimate. For example, the first two comparisons about the writer’s assignment measure how many rules a future worker could look up. They say nothing direct about whether the worker completed the export. The third scores whole releases after a change in assignment.

Each point estimate gives the change as a fraction. Multiply by 100 for percentage points. In the joint check `lower` and `upper` allow 0.05 divided by 40 error probability for each comparison. The method for independently sampled, bounded differences is in [finite.md](../paper/finite.md). The studies reuse histories across questions. The bounds allow that overlap but cannot correct dependence among assignments within a single question. The cross-study check was specified after 27 of the 40 results were known. Read each study’s paired interval and domain or project sensitivity as well.

The native studies used separate Codex or Claude Code sessions. The short program and ranking tests below used fixed inputs. A lookup in those inputs records what an actual query could return. The experiment handed it to the reader directly. The model could neither decide to run another command nor receive a surprise return from a read. All inference on the four-bit Qwen4 checkpoint ran locally. No language model weights changed.

## When do the same words lead to different code?

Run `python3 -B review/check.py --group capture`. The scripts in this group also verify the main handoffs. Each program experiment keeps its own jobs, source digests, order, behavioral observations and scores. Graders compare types and values on inputs hidden from the model. The offline audit starts from recorded observations. It never executes generated code.

| Protocol | What changes | Where to look |
| --- | --- | --- |
| [Status](../paper/ratification.md) | Only the two tier labels change between the proposed and confirmed lookups. Separate copies supply the primary source or neither source. | `ratify-plan.jsonl` and `ratify-packets.jsonl` describe the 192 jobs. Join `ratify-opus-sessions.csv` or `ratify-qwen-sessions.csv` to the corresponding evidence by job and arm. |
| [Newer evidence](../paper/supersession.md) | A source document disagrees with one conversion in an October record. Its date places it before or after that record. | `supersession-sessions.csv` records both full accuracy and exact use of the superseded pair. `supersession-results.json` breaks results down by domain and presentation order. |
| [Nine displays](../paper/receipts.md) | The same 640 jobs receive broad or focused search, a current, copied or obsolete record, or a combination. In a gap only the July originals remain in the worklog for the two outstanding fields. | Read `receipts-packets.jsonl` and `receipts-plan.jsonl`, then `receipts-sessions.csv` and the two parts of `receipts-evidence-*.jsonl`. The main contrasts appear under `summaries.all.comparisons` in `receipts-results.json`. |
| [Output units](../paper/units.md) | The program must report the number of bundles or the quantity in those bundles. An acceptance example at zero fits both choices. | In `units-sessions.csv` use `count` and `amount` for the two worlds. Check `units-results.json` under `summaries.all.pairs.zero_mem.mean`. One response to an ambiguous display is scored against both worlds. |

In the first three experiments, the [mistake analysis](../paper/converter-mistakes.md) classifies what a wrong but well-formed program computed. `converter_mistakes.py` and `rewire.py` ask how often the output looks like the right rounding decision reported in the wrong units. A correction chosen after seeing the outputs is a sensitivity analysis. The separate units experiment measures what the model did with disambiguating information in the request.

## Did an earlier action earn its cost?

The [file comparison](../paper/merge.md) uses the middle writer instruction on the original 64 expiry cases. Start with the `all` entry of `merge-results.json`. `merge-sessions.csv` has one row per actual reader, with `files` and `both` for the two conditions. Both readers see the same handoff files, if any. One also inherits the store. Writers chose the medium, so a comparison of the two groups of writers alone cannot answer what would happen if every worker had to leave a file.

The [allocation study](../paper/allocation.md) uses Qwen4 on the same 640 customers as the nine displays. It assumes that filing and placement are correct once the author chooses a pair. It tests how the author allocates one slot. Capacity and the chance of losing evidence are experimental conditions.

1. `queue-authors.jsonl` and `queue-readers.jsonl` contain the schedules. `queue-choices.jsonl` preserves the evidence for forced choices. In `queue-actions.csv` check whether reversing the numbered menu would change a decision. `queue-links.jsonl` covers the actual m3m registrations and returns.
2. `queue_audit.py` in `review/` verifies the matches with the earlier display experiment. Five requests per customer have identical inputs and use the same measured programs. The seven new ones complete the evidence for three teams on two timelines. `queue_writer-sessions.csv` and `queue_reader-sessions.csv` cover new calls.
3. In `queue-portfolios.csv` group by `id`, `stage` and `regime`. On the partial timeline compare `ok` across the specified policies. All three branches have to succeed. The uniform policy integrates over the three possible submissions. A fractional score is the expected outcome for a randomized choice.
4. `queue-training.csv` gives one action and its delayed reward per training customer. Two domains supply 160 observations to a four-action bandit. It makes one common choice for all 480 customers in six other domains. The 1,000 rerandomizations in `queue-results.json` reuse measured outcomes. Never count them as new customers.

## Can an agent find the current discussion?

Run `python3 -B review/check.py --group repairs`. The [unmarked discussion test](../paper/unmarked.md) starts with the same 114 issues as the earlier handoff comparison. None of its four assignments mentions a discussion path. `unmarked.jsonl` fixes the earlier Git objects, import, issue, order and link check. `unmarked-overlap.jsonl` checks for other copies of comments. A missing file cannot prove the absence of every related fact.

* `absent` and `preserved` omit the local file. Only the second can inherit the triage worker’s note.
* `available` and `linked` put the thread alongside the request. Only the second can inherit that same note.

`unmarked-effects.csv` carries one row per job. Compare the first difference to the second on that same row. Their difference is the interaction. Looking at whether one interval includes zero and another excludes it answers a different question. `unmarked-sessions.csv` and `unmarked-returns.jsonl` allow a separate audit of when the discussion and note were available. `unmarked-evidence.jsonl` records the test outcomes. Keep the recovered behavior on the 24 calibrated choices separate from complete repair success.

## Which past change would you read first?

The [historical search](../paper/shortlist.md) asks which change a developer actually referenced. It does not require the later code to have failed. The query omits the later commit message. A reference can still appear in a code comment. The analysis checks for visible identifiers. Developers can cite a change for several reasons, and inspecting an alternative may also be sensible.

Run the checks for `archives`, `claims` and `shortlist`. The first two recover the versioned histories, reference definitions, assessments and Git candidates. The last verifies the ranking experiment and the [delayed summaries](../paper/at-review.md).

* Follow one reference in `slates.jsonl` to the five Git candidates. The 739 engineering references from 2021–2025 and 247 from the available part of 2026 define separate estimates. Both include search misses. Only 606 lists contain the cited source. Inference on a list without it could never earn a correct first choice.
* `slate-choices.csv` records the developer’s source position under each representation. A rank of zero marks a search miss. The four conditions share the header and use a short excerpt, a short generated note, a longer source or that source plus the note. Each reader sees the current patch. The initial writer sees only earlier evidence. `late-choices.csv` adds a writer who sees the patch under review. In both cases we average over reversed candidate orders and then count the top choice.
* `slate-support.csv` links the assessment of one historical claim to the text shown at each length. The [rating plan](../paper/lasting-claims.md) separates support from material distortion. The [repeat](../paper/support-repeat.md) covers 138 of 1,372 presentations. This is a second reading by the same assessor. `slate-joint.json` distinguishes retaining the statement from selecting the developer’s source.
* The [placement comparison](../paper/advance.md) and the [literal search](../paper/literal-search.md) are distinct. The first asks what we could choose in time to save it. The second asks how far additional Git queries can recover the earlier reason. The [eight detailed cases](../paper/eight-precedents.md) let you inspect the remaining gaps.

## What is outside this package?

This archive provides enough information to check derived scores and explore alternative readings. External sources, client binaries, credentials, private model transcripts, checkpoints and runtime environments are excluded. See [REPLAY.md](REPLAY.md) for the input and execution boundaries. Protocols were versioned locally, with no external registration. The project requested this study, and one AI assistant conducted the work and made the judgments. No independent replication has taken place.
