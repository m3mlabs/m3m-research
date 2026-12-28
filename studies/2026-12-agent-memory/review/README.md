# What should a coding agent remember?

Evidence and source edition, December 2026. Start in the extracted `coding-memory` directory. The illustrated guide introduces the questions and experiments. The editable article develops the argument. The offline explorer shows where two agents made different choices on the same job. The technical report covers the methods, additional analyses and limitations.

The [index of 40 comparisons](../paper/forty.md) identifies what each study measured. In the explorer, choose **Estimates** and set the smallest change that would matter to you. You can compare the original intervals with a conservative common calculation. In the archive, `paper/forty.csv` gives the corresponding changes and bounds as fractions. The [follow-up guide](EXTENDED.md) locates the source ledgers and explains the different denominators.

## Verify the measurements

Run the full check with Python 3.9 or later, using the standard library with assertions enabled. No login, service, model, notebook or network connection is needed.

```sh
python3 -B review/check.py
```

For a short first pass, run `python3 -B review/verify.py`. This checks the byte inventory, reconstructs the initial estimates and several secondary contrasts, and reconciles the sampling frames. It regrades the native exports from recorded outputs and a table of permitted conversions, checks the validator results, and calculates t quantiles, paired intervals and two-sided sign probabilities. Reported wins and losses count histories with positive and negative differences. A difference of one in the output headed Points means one percentage point.

To inspect a subset of the complete check, use `python3 -B review/check.py --group capture --verbose`. Substitute `estimates`, `receipts`, `release`, `archives`, `claims`, `shortlist`, `maintenance`, `earlier`, `repairs` or `prediction`. Each group prints the names of the underlying scripts. Run those files individually to work through a particular question. For example, `python3 -B review/example.py r032 approvals` prints the original and revised Granite rules, where each was filed and which ones survived.

The checks can detect accidental changes, arithmetic errors and inconsistencies between released files. They cannot recover original conversations, prove a participant saw particular words, independently authenticate a data collector or reexecute a public project from a hash. The public repair checks start with the recorded outcomes of the test runs. The execution code, pin files, repeated-test records and source references permit a deeper inspection. Reconstructing project history or rerunning models requires external inputs.

## Find the comparisons

The first table lists the panels checked by `verify.py --only`. An effects row represents one job in one comparison. We keep opportunities where nothing was written. Identical inputs sometimes share a response. For H, a known zero paired change for identical inherited states does not tell us how often either unrun reader would have succeeded. One job in several panels remains one job.

| Panel argument | Intervention and denominator | Files under paper/ |
| --- | --- | --- |
| `contracts` | 192 synthetic release histories, 480 fresh client launches. A1 compares current to archive over six fields for 128 retained histories. A2 scores two unavailable fields in 64 expiry histories. B compares current to old on three revised fields in 96 histories. | `schedule.json`, `sessions.csv`, `decisions.csv`, `delivery.jsonl`, `observations.jsonl`, `contracts-effects.csv` |
| `handoff` | Same 64 expiry histories. H1 measures carry versus bypass after a capture opportunity. H2 does so after an upkeep opportunity. Both have a separate November validation task. | `handoff-writers.csv`, `handoff-intake.jsonl`, `handoff-inventory.csv`, `handoff-pairs.csv` and `handoff-` session files |
| `joined` | S compares current summaries with automatic, account-aware archive retrieval in 64 retained histories. | `joined.jsonl` for deterministic coverage and `joined-` session files for the separate execution experiment |
| `inline` | C compares equivalent current handoffs in m3m and in code comments in 64 expiry histories. | `same-seals.jsonl` and `inline-` session files |
| `local` | P compares a linked summary with the base and the linked source in 167 real repairs. Two paired seeds per case. | `public.json`, `windows.csv`, `authors.csv`, `note-review.csv` and `local-repairs.csv` |
| `direct` | One local direct-response sample for the same three conditions. | `direct-repairs.csv` |
| `strong` | P+ uses one Opus sample with the same visible packets and task grammar. | `strong-repairs.csv` |
| `field` | F compares recording earlier releases with no such records over 59 public assignments with real file tools. | `field.jsonl`, `field-priors.csv`, `field-repairs.csv` and `protected.jsonl` |
| `triage` | J compares a new handoff, full pre-opening discussion and base for 114 of the 167 repairs. This is continuity within one issue. | `triage.jsonl`, `triage-writers.csv` and `triage-repairs.csv` |

Each panel above has a `-results.json` report and a `-effects.csv` ledger. `bounded.csv` gives the alternative interval for each named question, a joint check across 16 comparisons and group sensitivity. Its method and assumptions are in `finite.md`. Effects use treatment minus comparator. Cost margins reverse the order for expenditure so that a positive margin is favorable.

The next table adds five comparisons, including two in K. The complete check runs these scripts. The [cross-study analysis](../paper/final-checks.md) preserves the original estimates and gives simultaneous bounds across these 21 contrasts in `joint.csv`. Follow-ups often reuse histories or earlier handoffs. Read each denominator and the order of decisions before pooling any rows.

| Script in review/ | Question | Records under paper/ |
| --- | --- | --- |
| `writers.py` | K assigns routine work, handoff responsibility or responsibility with a named tool to three new writers for each of 64 histories. Does the share of recoverable target rules change at each step? | `ownership.json`, `ownership-jobs.csv`, `ownership-fields.csv`, `ownership-delivery.csv` |
| `continuity.py` | K+ compares releases made by two new workers per history, inheriting the routine or named-tool store. Does the whole program work? | `continuity-effects.csv`, `continuity-sessions.csv`, `continuity-decisions.csv`, `continuity-paths.json` |
| `replication.py` | Do two previously observed categories of notes still differ in their effects over three fresh rounds on 107 of the same jobs? | `replication-repairs.csv`, `replication-pairs.csv`, `replication-results.json` |
| `tickets.py` | M lets readers search the source in all arms on the 114 issues in J. Does linking the handoff to the request improve the repair? | `tickets.jsonl`, `ticket-returns.jsonl`, `tickets-sessions.csv`, `ticket-repairs.csv`, `ticket-results.json` |

The later [file comparison](../paper/merge.md) has a separate error budget. Its two new workers both see the files left by the same K writer. One also has that writer’s store. Run `python3 -B review/merge.py` for the paired releases, including the groups with and without files. The reader decisions are in `merge-fields.csv`. The independent checks start with the verified file hashes in `filing-recovery.csv` and the test responses in `merge-observations.jsonl`.

For a different test of the reader, `python3 -B review/ratification.py` compares proposed and confirmed records on a fixed display. It uses 192 new histories and a separate error budget for two readers. The [guide to the additional evidence](EVIDENCE.md) traces both the records and the actual grading inputs.

For the order of calls and the distinction between a session and a reused answer, inspect `conduct-plans.csv`, `conduct-receipts.csv` and `usage.csv`. The [collection log](../paper/collection-interruptions.md) and [clock amendment](../paper/clock-extension.md) document the interruptions and time limits.

## Trace a decision

1. Choose `id` in `schedule.json`. The assignment fixes the domain, randomized order, client allocation, channel for each choice, indices of changed fields, latest bits and retention status. A bit has no meaning without its field and domain.
2. In `behavior-key.json`, `fields[domain][order]` describes that input, its legal choices and the two alternative result tables. `records[id]` gives the evaluator inputs. In `observations.jsonl` the wire object contains the actual answers in that same row order. A field gets credit only when all values and types match. Whole-job resolution adds the required output shape and preservation of input. A non-answer has no matching policy. November validator inputs and labels are under `validators`.
3. Join `decisions.csv` by `id`, `arm` and zero-based `order`. `observed` is blank when neither candidate behavior matches. `correct` always uses the latest acceptance. `revised` describes a changed approval. `expired` describes source availability. `first`, `recent` and `prior` describe observed delivery routes. Inspect the corresponding list in `delivery.jsonl` for ordering, evidence version and timing. Several routes can return one assertion. A receipt is not proof of comprehension.
4. In `sessions.csv`, `form` and `resolved` are the interface and whole-job outcomes. `input` excludes cached units. `read` and `write` are cache token counts. `output` is provider-reported generation. Tool failures, permission denials and attempts remain visible. Wall time is operational metadata. The `-answers.csv` files contain one assessor's coded disclosures, with the rubric in `answers.md`. The `claims/` and `-fields.csv` records separate the accuracy and location of new claims from proof of later receipt.
5. For public repairs join by `id`, `arm` and `copy`. `archive` is the base, `source` supplies the linked extract or discussion and `summary` the handoff. `reuse` identifies identical inputs. `patch` identifies identical submitted edits within task. `resolved` uses the first assessment, `double` requires repeated success and `unclear` marks uncertainty for extreme-case bounds. Parse failures and model refusals stay in the denominator. F uses `reset` and `inherited`.

## Trace a handoff across branches

Start with the Handoffs tab in the explorer or follow the records for Selby’s venue work, `r181`. For the writer instructed to use m3m, choose `named` in `arm`. The access and catering approvals will disappear. The writer left both rules attached to a sign-off sheet on a different branch.

1. Inspect `writer-attempts.jsonl` for commands proposed by the worker, denials reported by the client and the order of subsequent calls. The [attempts check](../paper/attempts.md) separates help and operational requests. A normal tool return does not guarantee a durable record.
2. Join `ownership-claims.jsonl` to `ownership-labels.csv` by the record key. The six-character mask uses the schema order in `ownership-cards.jsonl`. A change marked removed cannot supply a current rule. The initial July text has a known score from the calendar.
3. Find the surviving and returned keys in `ownership-fields.csv` and `ownership-probes.jsonl`. The explicit probe tests the schema and exporter, independently of any later worker. Run `python3 -B review/read_width.py` to compare the whole-file return with narrower reads and lookups in a [scripted replay](../paper/read-width.md).
4. Check `continuity-delivery.jsonl` and `continuity-fields.csv` for the actual reader. A matched return before the first attempted edit offers an opportunity to act. `continuity-decisions.csv` and `continuity-observations.jsonl` show what the code actually did.
5. For the middle instruction select `responsible`. That writer left no additional file on `r181`. For a case with a file, use `r080` and find its hash in `filing-recovery.csv` and its text in `filing-cards.jsonl`. The `file`, `lookup` and `union` indicators in `filing-coverage.csv` track which choices each medium preserves. `merge.jsonl` ties the writer’s output to a new pair. The `files` and `both` sessions use the same Git revision. In `merge-delivery.jsonl`, an approval number, a complete file and a returned memory are three separate observations.

## Check the effect of a different reading

Writer grades in K affect the comparison of recoverable decisions. The [rating sensitivity analysis](../paper/ratings.md) gives the smallest number of judgment changes that could erase each observed difference. Run `python3 -B review/ratings.py` for the combined estimates and see `paper/rating-sensitivity.json` for each starting state. The grades of later programs in K+ come from their behavior.

For a new assessment of K, the following commands create a masked packet and an empty answer sheet outside the evidence directory.

```sh
python3 -B review/reread.py --cards > ../writer-records.txt
python3 -B review/reread.py --form > ../ratings.tsv
```

An assessor can work from those two files alone. The first starts with the rules for grading. The text can hint at the author's assignment. The packet omits the explicit assignment, original grades, later retrieval and test results. For each record replace the six underscores with six grades in field order, then replace the prompt in the last column with a short reason on one line. Preserve the tabs and save as UTF-8.

Run `python3 -B review/reread.py --compare ../ratings.tsv` to check the completed sheet and print the disagreement table, both paired comparisons and their 97.5% intervals. The program leaves the evidence unchanged. Without arguments it tests the calculation using the original grades on both sides. That test supplies no evidence about agreement between assessors.

## Follow real project history

The [citation audit](EVIDENCE.md#which-historical-change-is-relevant) starts with 93,737 mainline changes across five calendar years. It traces choices that later developers actually mentioned, including assumptions they eventually had to revise. It uses the public mirrors independently of the issue and test filters below. Use `paper/citation-readings.csv` for the original 768 sampled references and `paper/citation-routes.csv` for all 2,420 eligible pairs. The [later investigation](EXTENDED.md#which-past-change-would-you-read-first) covers one reference per eligible later change from 2021 to the available part of 2026.

`results/replay.csv` spans 2,902 dated assignments, including 734 with no acceptable pre-opening snapshot. `opening_base`, `in_queue`, `reviewable` and `twice` identify different stages. The 1,000-job screening queue and the 167 executable jobs intersect in 59. `results/replay-relations.csv` and `results/replay-stream.jsonl` describe possible relationships and exposure, including unexecuted work. `paper/population.json` and `paper/public-sources.csv` tie the paper to that frame.

Under `paper/`, `content-review.csv` and `content-evidence.jsonl` document the earlier decision audit. `search.jsonl`, `hook-data.csv` and `reach.json` cover ranking and linked returns. `survival.csv` and `python-survival.csv` follow 159 earlier fixes into later checkouts. The `solver-`, `interface-`, `term-` and `convention-` files document specific mechanism and screening checks. `omissions.csv` and `fibonacci.jsonl` test exact historical changes. `click-` files follow a single defect. The `results/forward-` files come from an older pilot, included only to trace the selected Click case and its original denominators.

`paper/registration*.md` and the additional protocols state the order of decisions, assumptions and exclusions. These were local commitments and supplements at different times, without a public preregistration. The project commissioned the study. The research assistant designed and conducted the analysis and made the qualitative judgments. There is no independent human coding reliability estimate. An independent reader may reclassify a supplied decision and recompute results in a separate copy.

## Scope of the archive

The [replay guide](REPLAY.md) covers input provenance, execution boundaries and rebuilding the analyses. The [supplement](SUPPLEMENT.md) maps the detailed checks for exposure, placement, delayed effects and repair tests to their files. Sources include public repositories and third-party datasets subject to their own terms. No model weights, client binaries, credentials, full Git mirrors, external issue dumps, private tool transcripts or internal reasoning are supplied. The evidence includes selected generated handoffs, judgments, test programs and derived receipts. Do not mount the research directory in a participant session. It contains future answers.
