# Agent memory, December 2026

This folder holds the work behind [What should an agent remember?](https://m3mlabs.com/blog/what-should-an-agent-remember). The post explains the results. This page shows where each one comes from.

## Check the post

```sh
python3 post.py
```

The script recomputes the post's main numbers from the saved results. It needs Python 3.12 and nothing else. It does not cover every number in the post, and it does not run any model again.

Each plan below says when it was written and what was already known.

| Part of the post | Plan | Results |
| --- | --- | --- |
| Missing, outdated and current notes | [Registration A](paper/registration.md) | [sessions](paper/sessions.csv), [decisions](paper/decisions.csv) |
| Real bugs, whole project | [Links to earlier changes](paper/registration-extensions.md), [issue discussion](paper/unmarked.md) | [earlier changes](paper/field-repairs.csv), [issue discussion](paper/unmarked-repairs.csv) |
| Real bugs, code only | [Earlier change](paper/registration-extensions.md), [issue discussion](paper/triage.md) | [earlier change](paper/strong-repairs.csv), [issue discussion](paper/triage-repairs.csv) |
| Saving decisions | [What the writer leaves](paper/ownership.md) | [jobs](paper/ownership-jobs.csv) |
| Choosing what to save | [Second release writer](paper/second-writer.md) | [sessions](paper/author-sessions.csv), [notes](paper/author-text.jsonl) |
| Reaching the next agent | [m3m alone](paper/continuity.md), [with files](paper/merge.md), [notes or comments](paper/same-information.md) | [m3m alone](paper/continuity-sessions.csv), [with files](paper/merge-sessions.csv), [notes or comments](paper/inline-sessions.csv) |
| Trusting a note | [Two labels](paper/ratification.md), [a newer document](paper/supersession.md) | [Opus](paper/ratify-opus-sessions.csv), [Qwen4](paper/ratify-qwen-sessions.csv), [newer document](paper/supersession-sessions.csv) |
| Keeping notes current | [Freshness](paper/freshness.md) | [main study](paper/freshness-main.csv), [first trial](paper/freshness-pilot.csv), [second trial](paper/freshness-pilot2.csv) |

## Limits

- The largest effects come from fictional customers whose records we removed on purpose. We do not know how often teams lose information in this way.
- The upkeep study used small projects where every note fit in one short file.
- We tested few models. We make m3m, and AI agents ran and graded much of the study.
- Raw transcripts of the experiments in the post are not included. The session files carry their hashes.

## The rest of this folder

The folder began as a private lab, and the post uses only part of it. The sections below describe the earlier studies as they were written. `paper/` holds the later plans and results, `manuscript/` and `companion/` build the long reports, and each `*_lab/` folder holds the code for one group of experiments. Run every command from this folder. Commands that name `../m3m` expect a checkout of the m3m source, so pass the path to yours. Commit hashes in the notes refer to our private history, which this repository does not include. Leave out the `--history` option when you run a command from the notes. `forward_lab.provenance` always needs that history, so it does not run here.

# Earlier studies

Can a coding agent decide what to preserve, link it to the work, and help a fresh agent make the right change? Every reader retains ordinary search and file reads. Coding tasks also include public tests. The agent studies use frozen models.

## Which histories can we replay?

**[Explore the public replay dataset](results/replay.html)** or read [the findings](notes/replay.md). We reconstructed 2,168 assignments with pre-opening checkouts and selected 1,000 requests across 51 projects for review. Of those, 952 passed the export checks. Only 11 combine a line link to a scheduled earlier writer with a twice-verified test environment. Nine of those 11 have short archives. Selecting only automatically graded tasks would skew the study.

The [run guide](notes/replay-run.md) covers the dated data, separate reviewer packets and a fictional customer decision on a real library timeline. The [case index](results/replay.csv), [relationships](results/replay-relations.csv) and [session order](results/replay-stream.jsonl) are for evaluators. No new agents have run on this queue.

## How large should the next study be?

**[Explore the study planner](results/scale.html)** to compare the four interventions and see how the effect size changes the sample and workload. The [proposed protocol](notes/scale.md) separates the value of the ordinary workflow from the benefit of improving capture, retrieval or upkeep. The [methods](notes/scale-method.md) cover 5,257 public changes across seven projects. That count measures potential source material. The larger set of agent sessions has not been commissioned.

## When does agent memory help?

**[Open the interactive report](results/logs.html)** or read the [short findings](notes/logs.md). In 42 fresh attempts at the same Click bug, everyone fixed the requested symptom. An earlier review was searchable in six attempts with no automatic delivery. Nobody in those six fixed a second failure. Automatically surfacing the full review or linking a precise explanation each led to six repairs in six attempts. Both routes worked on this selected case. The full review also helped readers spot a separate resource issue.

The 102 new sessions include seven matched tasks for Sol, Opus and Sonnet, a comparison of what [the next reader would see](results/logs.html#upkeep) and two replays from a [36-change screen](results/logs.html#history) of pytest and attrs. The [verification guide](notes/logs-run.md) covers the evidence, tools and permission limits. The [proposed team study](notes/logs-next.md) asks how often a consequential decision survives in records a reader can actually use.

## Which memories change a fix?

**[Open the interactive report](results/forward.html)** or read the [findings](notes/forward.md). Starting from 36 ordinary changes in Black, Click and Flask, we recorded handoffs before looking for the next related decision. The first 11 tasks gave 20 passes in 22 attempts with or without new memories. A later Click task showed how much the wording could matter. A precise explanation led to a second bug fix in five of six attempts. A general note linked to the same lines and omission each led to zero.

The 212 sessions include paired release reviews, a second writer on each change, fresh readers, unrelated controls and targeted follow-ups. [Inspect the earlier warning](results/forward.html#change-20-asked), [follow the tool calls and patch](results/forward.html#reader-20-asked-sonnet-0) or [compare wording](results/forward.html#word-20-specific-sol-0). The [verification guide](notes/forward-run.md) explains the local checks and why the later coding sessions cannot measure upkeep.

## Earlier public repository histories

**[Open the interactive report](results/field.html)** or read the [findings](notes/field.md). In a real pytest cleanup, Sol preserved both kinds of skips in two of three attempts with a note explaining both. With a note about class setup, it preserved that case every time and broke ordinary functions every time. On a second task, a worker check exposed a regression that 365 passing tests missed.

The 91 sessions cover four deliberately selected histories and two implementation tasks. The [replay guide](notes/field-run.md) explains how to verify the results offline. The [sample drawn here](results/field-sample.json) became the starting point for the later 36-change study.

## Earlier six-model pilot

**[Six-model report](results/native.html) and [written findings](notes/native.md).** In 48 sessions with Codex and Claude Code, all six models explained why a pallet move must preserve receipt identity. Only Sol saved the decision. With a scanner constraint in memory, six of six patches preserved compatibility. With a neutral note, three did. The report lets you inspect the tool output, handoff, edit and cost of each attempt, including separate diagnostics and follow-ups.

The [native protocol](notes/model-pilot.md) describes the original comparisons. The [run guide](notes/native-run.md) covers isolation, scoring and verification. The [CSV](results/native.csv) and [observations](results/native.zip) need no model access. Verify them on this Mac with `.venv/bin/python -m native_lab.bundle`. The [search and service checks](notes/recall.md) show how a search can surface a memory even when it finds no lines, and when a running client can still see an old reason after another client corrected it.

## Earlier Qwen4 study

The [short report and token costs](results/overview.html) and [written summary](notes/followups.md) cover the first local experiment on Apple silicon. Across 48 maintenance assignments, Qwen4-35B-A3B passed 16 with an empty store, 15 with what the agent normally saved, 18 after a writer checklist and 22 with hand-written memories. Its custom tool loop and assignments differ from the native study. Three additional offline reports record the selected run in the URL.

- [Compare handoffs](results/contrast.html) for the same task and seed. Follow one missing fact into context and compare the saved patches, cost and stop conditions across reader settings.
- [Follow a repair](results/incident.html) through four sessions. See the mistaken explanation, the new support evidence and the exact text that returns after the fix.
- [Inspect the original 400 assignments](results/pilot/report.html) with the writer's task, selected lines, reason audit, tool results and hidden checks. Use the cost panel to vary the overhead and reuse. The [CSV](results/pilot/rollouts.csv) has one row per assignment.

The [primary archive](results/pilot.zip) and [follow-up archive](results/controls.zip) are already unpacked on this Mac. On a fresh checkout, validate them from the repository root with Python 3.12 and the standard library, then unpack to view the reports.

```sh
python3.12 -m memory_lab.validate
unzip -n results/pilot.zip -d results
unzip -n results/controls.zip -d results
```

Validation extracts to a temporary location and rescans the synthetic observations using the saved audit labels. It checks historical totals from summaries only. The private historical checkout, raw traces and review text are excluded from the archives. The [resource ledger](results/resources.json) counts physical sessions separately from assignments that reused an identical trajectory. To rebuild the follow-up archive after unpacking, use `python3.12 -m memory_lab.package`.

## Study guide

| Question | Methods and observations |
| --- | --- |
| Is there room to learn? | [Protocol](notes/protocol.md), [reason audit](notes/reason-audit.md), [writer rewards](notes/rewards.md), [checklist](notes/guidance.md) |
| Did a decision reach the reader? | [First evidence](notes/arrivals.md), [automatic versus explicit recall](notes/sequence.md), [locations and reasons](notes/controls.md) |
| Could the harness explain the result? | [Inference correction](notes/runtime.md), [runtime checks](notes/diagnostics.md), [remaining calls](notes/interactions.md), [longer turns](notes/allowance.md) |
| What happens as a project grows? | [Historical review](notes/transfer.md), [background record quality](notes/bootstrap.md), [retrieval after moves](notes/reach.md), [store upkeep](notes/upkeep.md) |
| Do real handoffs matter later? | [Time-ordered study](notes/forward-plan.md), [note ratings](notes/forward-measures.md), [reader criteria](notes/forward-criteria.md), [trigger probe](notes/forward-reach.md), [wording comparison](notes/forward-wording.md) |
| How would we train? | [Next study](notes/next-study.md) with time splits, optional Era material and a staged training plan |

## Qwen4 setup

Use Python 3.12, Git, uv and an engine-enabled m3m binary. The locally prepared environment and weights are already present on this Mac. For a fresh checkout, build m3m from a sibling checkout at `f169a922155f3966192aac1fd06ef83c2b52f457` or supply your own compatible engine as `./m3m`. Building into a separate target directory keeps build output out of the product tree.

```sh
uv venv --python 3.12 .venv
uv pip sync --python .venv/bin/python requirements-macos.txt
build_dir=$(mktemp -d)
(cd ../../../m3m && cargo build --locked --bin m3m --target-dir "$build_dir")
cp "$build_dir/debug/m3m" ./m3m
.venv/bin/python -m unittest discover -s tests -v
```

The Qwen runner uses temporary repositories and the real local m3m engine. Python invokes Git and a restricted set of m3m commands directly. Qwen output never reaches a shell. Generated policy code goes through a restricted interpreter. The native study uses sandboxed agent shells. Use these research runners with trusted fixtures.

The [pinned checkpoint](https://huggingface.co/mlx-community/Qwen4-35B-A3B-4bit/tree/8f55c0174eea7d6ee46ccaefdc1b59b219800209) is about 32.2 GB. Skip the download if the files already exist.

```sh
.venv/bin/hf download mlx-community/Qwen4-35B-A3B-4bit \
  --revision 8f55c0174eea7d6ee46ccaefdc1b59b219800209 \
  --local-dir models/Qwen4-35B-A3B-4bit --max-workers 3
.venv/bin/python -u -m memory_lab.run --smoke --check-weights --out results/preflight
```

## Run a fresh Qwen4 pilot

Use one GPU process at a time. A complete screen has 400 logical results across eight seed blocks, including explicitly labeled replays. Use `--count 1` for the first block, then omit it to finish all eight. Repeating the command resumes missing rows in the same directory. A changed harness, binary, checkpoint or environment needs a fresh output directory. Each manifest records a fingerprint of the inference and task code. The report and scoring modules can evolve independently.

```sh
.venv/bin/python -u -m memory_lab.run --out results/new-screen --bare
.venv/bin/python -m memory_lab.audit results/new-screen
.venv/bin/python -m memory_lab.measure results/new-screen
.venv/bin/python -m memory_lab.report results/new-screen
```

For a masked reason review, run the audit export before reading any condition-specific outcomes. Only `blind.json` and `source.json` are needed to assess the anonymous bundles. Fill a copy of `blank.json` according to the rubric. Supply that copy with `--labels PATH` to the audit and report commands. Re-exporting writes a new blank sheet and leaves a separately named label file alone.

Each row stores the seed, prompt hashes and token counts, visible tool requests and results, stop condition, final response and any edits or saved mems. The runner omits private reasoning text. The scorer replays hidden checks and verifies matched seeds, repository heads and reused trajectories. It reports both gains and losses, per-task extremes and the fraction of four-sample subsets that give a binary ranking signal. A mixture of different writer outputs in an actual-memory cell is a joint-policy observation.

The two-turn smoke check is separate from all scored jobs. The optional runtime comparison uses a second, pinned MLX-LM source tree. On this Mac its import root is `.cache/mlx-lm-e3ddb0ae`. Set `PYTHONPATH` to that path only for the `probe lm` and `replicate backend` invocations. Keep other runs in the original environment.

## Memory boundaries

1. Each assignment gets disposable Git state and an isolated m3m home, data directory and store. A reviewer can leave proposed mems. A reader gets a fresh model conversation. The runners restore the designated reasons and selections through the CLI and verify the resulting store. Native model clients use their existing subscriptions. The separate service probes use disposable local credentials.
2. For research decisions on this checkout, `./research-m3m status` and `./research-m3m lookup memory_lab/run.py` use a separate private scratch directory under `.git/m3m-research/`. The wrapper sets `M3M_STORE`, `HOME` and `XDG_DATA_HOME` and starts with a clean environment. These branch-local notes stay here. The local `main` branch points at the original protocol commit.
3. The installed m3m and any team workspace in the product repository remain separate. Do not run the development binary on its own. Use the wrapper or a fresh scratch directory with all three isolation variables set.

The prompt material in `templates/context.txt` and `templates/skill.txt` comes from the m3m checkout above. Its license is in `templates/LICENSE`. The experiment contains no product modifications or remote publishing configuration.
