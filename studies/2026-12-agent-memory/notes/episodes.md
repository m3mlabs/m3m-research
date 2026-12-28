# What the model would do, and what we would score

**An example is a sequence of jobs in one project.** Start with an empty m3m store. Each job gets a fresh chat, a normal coding request and the tools. The model can write a record, update one, consult one or do nothing. We supply work and evidence. The model supplies the memories.

## Which data do we have?

We reconstructed the [same 1,000 requests](../results/replay-qualification.json) from SWE-rebench V2 (896), SWE-rebench (52), SWE-bench (41) and SWE-bench Verified (11). We matched each instance to an original GitHub issue, dated discussion, pre-PR checkout and integrated fix. The pool spans 51 projects. File checks blocked 48. We use the remaining 952 in three ways. The groups can overlap.

| Purpose | What we selected | What remains |
| --- | --- | --- |
| Rehearse the full sequence | [59 jobs](../results/replay-episodes.csv) with tests that reproduced twice from 170 attempts. Hypothesis has 29, xarray 15 and dataclasses-jsonschema 15. | Run agents and check whether task success and useful memory behavior vary. Three projects cannot establish broad effects. |
| Find meaningful decisions | [127 assignments](../results/replay-review-sample.csv) for review. All 27 [cross-file leads](../results/replay-cross-file.csv) and 100 of the 925 others in the original randomized order. Nine of the 100 also appear in the 59. | Establish what the earlier worker knew, what later depended on it, what search reveals and what could break. None of the 27 qualified for the original automatic benchmark grade. |
| Follow a real partial repair | A [12-job JuliaSyntax timeline](../results/replay-julia.html) with narrower checks that reproduced twice. It includes two of the 27 cross-file leads. | Test how a reviewer records the scope of a fix and whether a later agent revises it. Report this selected history separately. |

Qualification means identifying the earlier decision, the affected consumer, the consequence of a mistake and a way to judge the fix. Use a behavior check or independent masked review. Keep unknowns visible. To describe the 952, weight the two group means by 27 and 925. Estimating frequency inside companies requires consecutive work from consenting teams.

## What a rollout looks like

Take the last three jobs in dataclasses-jsonschema. [Job 13](https://github.com/s-knibbs/dataclasses-jsonschema/issues/109) asks for unknown enum values to survive permissive decoding. [Job 14](https://github.com/s-knibbs/dataclasses-jsonschema/issues/115) fixes a different field encoder. Ten months later [job 15](https://github.com/s-knibbs/dataclasses-jsonschema/issues/134) reports an optional enum throwing an error. Its example already gives a clue. Search alone may suffice.

At each opening, expose the dated request, checkout, Git history, earlier discussions and permitted agent logs and answers. Keep future tests and patches private. Grade the proposed patch, then advance along the historical code so every run encounters the same later bugs. Only earlier work integrated on that branch can contribute a handoff.

Two jobs opened while the previous one was still in progress. Two others already contained the earlier code, but GitHub recorded its merge one second after the Git timestamp. The rollout uses [discussion updates](../results/replay-availability.csv) available before the new job opened. That restores both handoffs and leaves the original search study reproducible.

## What we would generate for RL

Keep the public queue out of training. Build many independent 8–12 job histories in separate codebases, mixing ordinary work with decisions that recur, change scope or become obsolete. Specify business rules and hidden consumer tests first. Generate dated tickets, code revisions, searchable discussions and stale documents around them. Randomize delays, keep cases without useful history and hold out whole rule families. Era could supply background activity. We have one [paired calibration](replay.md#where-i-would-use-era) so far.

For example, V1 reports percentage points. A later release either retains the rule or switches V2 to fractions. After unrelated jobs a new dashboard must format `0.5`. The right label is `0.5%` or `50.0%`. Check V1 too. Keep signed decisions searchable where allowed. This tests capture, selective revision and reuse without naming any of them in the ticket.

## One score and one check on its meaning

Use the fraction of jobs resolved without regressions, averaged equally across projects. Give no points for memory actions. Track costs, stale claims and information paths separately. Compare Astra and Opus on [matched work](scale.md#sampling-and-execution).

Use the [same four-bit Qwen4-35B-A3B](runtime.md) for sequential local rollouts. The earlier 4B suggestion concerned the cost of updating weights. We have measured frozen inference on this Mac. Whether a particular training setup fits remains open. A smaller training model would need its own baseline.

Run the [handoff comparisons](challenges.md) with search available throughout. Check for near-zero or perfect task scores, and measure whether different stores actually change later outcomes. If the model makes no useful writes, test its ability to use a verified record independently. Our [earlier pilot](rewards.md) saw 11 of 16 downstream successes after empty handoffs.

With useful variation, train one policy with PPO using each job’s result plus later results it could affect. Sample different stores from the same point and replay matched futures to reduce noise. [Coding Agent Memory Post-training](https://arxiv.org/abs/2609.34422) reports learning with persistent files and downstream rewards. Transfer to m3m remains open.

On unseen projects, compare persistent and reset stores both before and after training. Keep the same search access throughout. A growing advantage for persistence is evidence of learned memory value. Check absolute success too, since a worse reset result can inflate the gap. Replay selected later tasks with identical logs and one record removed or repaired to explain changes.

## Inspect an actual assignment

From the experiment checkout, run these commands with the [local cache](replay-run.md). Only expose `participant/` to an isolated agent. Its private sibling holds tests and the historical fix.

```sh
.venv/bin/python -B -m replay_lab.qualification --verify
.venv/bin/python -B -m replay_lab.availability --verify
.venv/bin/python -B -m replay_lab.episodes --verify
work=$(mktemp -d)
.venv/bin/python -B -m replay_lab.episodes --export s-knibbs__dataclasses-jsonschema-135 "$work/case"
```

The [scorer](../replay_lab/episodes.py) accepts complete Boolean grades. `--score` takes one job-to-grade JSON object. `--compare` takes four such objects keyed by `base_reset`, `base_persist`, `trained_reset` and `trained_persist`. This is a schedule, exporter and scorer. Running models and training remain future work.
