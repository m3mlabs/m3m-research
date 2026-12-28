# Following one fact through the evidence

Use this guide with [the main results](README.md) and [the later comparisons](EXTENDED.md). Paths to tables here are relative to `paper/`. Run commands from the top of the extracted archive with Python 3.9 or later and assertions enabled.

## Follow the output of one program

For a concrete example, find `h000` in `receipts-packets.jsonl`. The field `july` contains the earlier approvals. The field `expired` holds the October approvals that might have expired from the worklog mirror. October still governs the export. The confirmed summary and the filed source appear in `confirmed` and `quote`.

Find the same ID in `receipts-checks.jsonl`. The first test sends a 6,500-gram parcel with no insurance. The two specifications are `original` for October and `after` for the alternative in which July still governs. The names come from a shared evaluator. Join `receipts-sessions.csv` by `id` and `arm` to the rows of `receipts-evidence-1.jsonl` and `receipts-evidence-2.jsonl`. The two files partition the calls. A row with a usable converter includes 72 observations. A value of `form` equal to 1 means a stable, correctly typed output. `resolved` requires every value in both fields to be right.

For the contrasting example find `z003` in `units-packets.jsonl` and `units-checks.jsonl`. The observation concerns 45 minutes. Use the fifth test, which supplies 47. In this study `original` means a count of blocks and `after` means a rounded amount. Compare the six rows in `units-sessions.csv` with `units-evidence.jsonl`. The difference between a zero example and an informative one measures whether the program responds to evidence that selects one of two otherwise indistinguishable contracts. [The illustration plan](../paper/two-readings.md) fixes these examples. Neither example determines the mean.

The [quiet client comparison](../paper/quiet-search.md) was designed after the results for the nine displays were known. The extra client omits the empty lookup entirely. A second version also omits the explanation of m3m. `quiet-plan.jsonl` identifies the display order in both collections. Join it to `receipts-sessions.csv` by history and the corresponding early arm. `quiet-results.json` combines both orders within history. The `again` calls measure repeatability and are excluded from those effects. A register of decision numbers and dates changes how a conflict is shown without changing what the client knows.

For a separate check, `review/receiver_choices.py` reads the clauses in the approval documents and reconstructs the expected outputs. In `receiver-choices.csv`, `CA` means that the same history produced the correct count in one installation and the correct amount in the other. A repeated `C` or `A` can produce one correct release while ignoring the differing evidence. The [converter audit](../paper/converter-mistakes.md) and `review/rewire.py` also ask what happens if a receiver accepts either consistent unit. No primary grade changes.

## Follow an allocation through three releases

In the [one-slot study](../paper/allocation.md) the writer can preserve two decisions for one of three folders. The service copies the chosen rules. This isolates the selection decision from the quality of a written summary. A worker can also decline. During upkeep, leaving the old entry and retiring it produce different stores.

Choose a customer ID in `queue-portfolios.csv`. Hold that ID, the timeline and the phase fixed while changing the action. Inspect the three releases together. An error that passes a type check can change even when the number of complete sets stays at zero. `review-signal.csv` counts these hidden differences across customers. `queue-training.csv` records which rewards the learning rule was allowed to observe. The complete table contains alternatives the learner could never see.

Use [the review scenarios](../paper/review-price.md) to interpret `review-price.csv`. A row compares one policy with one fixed baseline across all customers. In particular, compare renewal with free retirement as well as leaving old advice in place. The remaining budget per submission charges model tokens and uses a hypothetical value for a complete set of releases. Actual reviewer time and the rate of losing access to original evidence are unknown.

Run `python3 -B review/check.py --group capture` to verify the program comparisons, allocation, held-out learning and review calculations.

## Follow a discussion into a repair

For the 114 unmarked requests start with `unmarked-effects.csv`. The [retention scenarios](../paper/retention.md) apply different rules to the same outcomes. Some calendars depend on the delay before the recorded implementation. A calendar changes which policy cell is used, without asking for another answer. Use the per-issue contrasts to distinguish the effect of supplying the discussion from the effect of adding a note beside it.

For the calibrated choices, `comment-inventory.jsonl` and `comment-judgments.tsv` distinguish ordinary tool results from the return of the handoff. Read `comment-choices.csv` with the [evidence rules](../paper/comment-path.md). A file in the checkout, a result that reached the model, a direct statement of a needed fact and an implementation that passes its tests are four different events. Compare disagreement explanations in `comment-splits.tsv` to the test evidence. A reader can act on an alternative source or choose correctly without a visible statement.

To start with a test selected independently of the discussion, find the same issue in `carried-notes.csv`. The [test reading](../paper/test-handoff.md) uses one previously recorded obligation. `number` follows the issue index and `specification` the test index. Use `carried-counts.csv` with a blank omission for the full group. Join to `carried-sessions.csv` for individual outcomes. In `carried-grades.csv`, `comments` means that the comments supplied direct support where the issue alone lacked it. `direct` restricts this group further to notes that also expressed the requirement.

To check the timing, compare the rule based on hook times with the [earlier response group check](../paper/discussion-discovery.md). Run `python3 -B -m paper_lab.discovery_time --root ..` only when reconstructing the records from private sessions. The offline data include `unmarked-requests.jsonl` with request order, counters and file name matches. In `unmarked-discovery.csv`, compare `clock_` and `prior_` before an edit. Compare `before_` and `earlier_` before a request for the discussion file. The two boundaries ask different questions.

Run `python3 -B review/check.py --group repairs`. Full grading requires isolated test environments and the actual patches. These checks only read saved outcomes.

## Follow a writer into future work

In the separate [second writer study](../paper/second-writer.md), join `author-sessions.csv` to the previously fixed requests using the earlier integration ID. Count declined offers. `author-replies.jsonl` and `author-text.jsonl` retain the proposed locations, screened text and response checks. Where a screen withholds the text, the digest remains. `author-paths.csv` records what real lookups could return. `author-cases.csv` relates assessed statements and routes to later requests. Only assessed questions can earn credit for supported advice. Exposure counts still include contacts without an assessed decision.

Run `python3 -B review/check.py --group prediction`. The Qwen4 and Opus writers differ in client, inference budget and sometimes prompt. `paper_lab/writer_screen.py` documents which inputs were transformed. The histories without a safe or eligible request stay in the calendar. Do not interpret the comparison as an estimate of model size alone.

## Follow a developer reference through Git and m3m

Filter `file-routes.csv` to one later commit. Compare its earlier reference to the Git candidate ranks, the [file history](../paper/other-files.md) and the [five-place budgets](../paper/extra-places.md). In `neighbor-jobs.csv` use `id` for the later revision and `source` for the earlier one. There are two rows per review. The forward policy only knows what was available at filing time. The enriched policy also tries to save every future target. This is an advantage granted by the evaluator.

* Look for the offer, accepted registration, file in common and returned record. In the columns beginning with `all_` we combine the direct and additional addresses. A positive rank is the position in the returned list after deduplication. Zero means missing.
* In `record-sides.csv`, an intact move counts as unchanged text. The `all_broken` column of the older lookup format counts every side whose state differs from `resolved`, including moves. The direct inspection separates the two. A moved side can also have changed text. [Inspection by identifier](../paper/record-state.md) cannot grant the worker a hit.
* The [index correction](../paper/index-replay.md) preserves the initial lookup and inspection ledgers with the prefix `first-`. `index-changes.json` compares the searches using the index at registration and at review. It includes changes to other candidates for the same job. `index-maintenance.json` checks independent repetitions of the advice histories and the SQLGlot case.
* To inspect presentation effects after retrieval, use `selected-lines.csv` for overlap with the assessor’s cited evidence, `slate-lexical.csv` for the relation to word overlap and `late-lexical.csv` for the same comparison when the summary writer knew the later question. Compare to the reader’s choices with the same assignment and period.

Run `python3 -B review/check.py --group shortlist`. References are observed links between changes. The absence of a link cannot establish that a source had no future use.

## Follow reports beyond the repository

Read the [sampling frame](../paper/channel-reports.md) before selecting reports. `channel-choices.csv` includes the original statement, reason, witness and companion evidence. Apply the declared eligibility columns. The [later audit](../paper/other-witnesses.md) and [additional witnesses](../paper/missing-conversations.md) inspect other routes to the same rationale. Preserve the distinction between a missing explanation and a plausible lead that needs another step. `linked-sources.csv` and `linked-locations.csv` document the [upstream reports](../paper/linked-tickets.md).

Follow `n` and revision through `upkeep-events.csv`, `renew-actions.csv` and `report-traffic.csv`. These align each change, the decision to revisit a record, and what a query immediately before the change could return. The [maintenance replay](../paper/renew.md) uses a later assessment to identify a replacement location. The historical actor did not perform those operations. Check `report-deliveries.csv` and `report-notices.csv` against the [Bash read experiment](../paper/report-reads.md). Here a genuine client hook received a controlled event. A returned statement does not imply that a model read the file or made a better edit.

Run `python3 -B review/check.py --group archives`. The results concern the observed repositories and deliberately chosen reporting channels. The study never saw the companies’ private communications.

See [the operator notes](FOLLOWUP.md) to distinguish verification from running new clients. Treat these ledgers as private research material.
