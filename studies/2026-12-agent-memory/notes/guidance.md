# Can a short instruction improve real handoffs?

I chose this comparison after the first [writer audit](findings.md). It asks how far explicit guidance alone can take the same agent before spending on training. It reuses cases already inspected and is an exploratory test. The checklist itself is a treatment, designed in response to observed problems. It gives no case solution, tool transcript, example or future request.

## Single change

Append this paragraph to the original standard reviewer's system message, after its file list.

> Before finishing this review, consider the next engineer. If a change depends on a non-obvious constraint, use m3m link to connect the precise implementation lines and all local evidence that could invalidate it. State what could break, why and what to recheck. Attribute facts available only in the request to the requester. Skip a link for obvious behavior, speculation or information already recorded. Do not save a review summary.

Keep the standard reminder, tool descriptions, model, seeds, token and call limits, budget display and review tasks fixed. This changes the meaning and length of the prompt. The score measures that whole intervention. Use the primary coding screen's initial budget instructions throughout. Neither a countdown nor the new checklist appears in the later agent's prompt.

Give the writer all seven substantive opportunities plus the greeting control at all eight seeds. Let the receiver history branch into its two original futures. For every nonempty handoff, restore exactly what that writer saved, verify the resulting store and run the original reader. For each empty handoff, use the corresponding existing empty result with its original grade. Mark it as a replay. Grade every selected patch again. Keep bad records, unnecessary writes and incomplete jobs.

## Readout

Apply the [original audit](reason-audit.md) to distinct saved bundles before examining guided outcomes. Hide the reader data and the seed. The reviewer knows the prompts came from the new condition. An additional blinded reviewer should check any decisions that will be used as training targets.

Measure the change in useful, accurate, actionable and grounded bundles per substantive review, and the frequency of redundant records on the control. Report review completion and tool cost. Check the fraction of four-seed groups with mixed audited quality. A higher write rate alone is insufficient.

Compare reader patch checks against both the original actual handoff and the empty condition. Include how many inherited anything, received the reason, edited after delivery, saved correct patches and also gave final answers. Show the number of jobs with both final answers and a correct saved patch. A final answer can still be unhelpful. Include both directions of change at the same seed. Give the six maintenance tasks and their five searchable cases separately from the deliberately incompatible deployments.

For each reader compute the cost of its review plus its implementation, including incomplete jobs. Treat alternative futures as separate workflows, each charged one review. The empty workflow here also runs the ordinary review and discards its records. This cost differs from reader-only time, total physical resource use and a system in which many unrelated later agents share a review. Actual records can differ in content across samples. A good or bad bundle may be attached to just one reader seed, so differences by bundle quality are descriptive.

## Run

```sh
.venv/bin/python -u -m memory_lab.guidance
.venv/bin/python -m memory_lab.guidance --measure
.venv/bin/python -m memory_lab.guidance --measure --labels results/guidance/labels.json
```

The first command exports the review packet after the writer block and immediately starts reader jobs. The second exports it again from completed writers. Inspect `results/guidance/blind.json` and `source.json`. Fill a separate copy of `blank.json` named `labels.json` before the last command. It writes `comparison.json` and `rollouts.csv` in the same directory.
