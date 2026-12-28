# Verify the searchable history study

Read the [findings](logs.md) or open the [offline report](../results/logs.html). Select an attempt to see its evidence. The [six upkeep replays](../results/logs.html#upkeep) also show the next read after merging the patch.

## Three levels of verification

From the private experiment checkout, choose one command. Each includes the preceding checks. None invokes a model or fetches data.

```sh
.venv/bin/python -B -m log_lab.verify
.venv/bin/python -B -m log_lab.verify --cache
.venv/bin/python -B -m log_lab.verify --execute
```

1. **Committed evidence.** Python 3.12 with the standard library suffices. Check the frozen observations, schedule, recorded client and engine versions, joins, outcomes, earlier comparisons and exact HTML. Run 37 study tests. This recomputes summaries from the recorded tests and judgments. To rebuild the interactive page separately, run `.venv/bin/python -B -m log_lab.report`.
2. **Source and store checks.** The local ignored cache includes the Git mirrors in `.cache/public` and `.cache/history-20261222` with the public discussion snapshot in `raw`, the dated corpus in `dated.json` and saved local m3m stores under `native`, `ordinary`, `field` and `relay`. Check cutoffs, reconstruct assignments and ranking, materialize submitted patches, and compare store hashes and event histories on all 102 sessions. A later live GitHub fetch could contain different text.
3. **Behavioral replay on this Mac.** Run the saved submissions in disposable copies through the macOS grading sandbox. Repeat the reversals, comparisons with upstream, branch promotion and hook probes. Use `.cache/forward-py` for Click and Black, `.cache/history-20261222/validation` for pytest and attrs, `.cache/forward-stores` for the earlier background and the isolated 0.1.2 build and plugin under `.cache/native-0.1.2`. The validation environment uses Python 3.12.14 and [these packages](../log_lab/validation.txt). These local artifacts are excluded from Git. The executable checks require trusted fixtures and `sandbox-exec`.

To recreate just the validation environment if missing, use the following commands. Package installation can use the network.

```sh
uv venv --python 3.12.14 .cache/history-20261222/validation
uv pip install --python .cache/history-20261222/validation/bin/python -r log_lab/validation.txt
```

## Evidence map

Each CSV has one row per actual session. The corresponding ZIP holds the reduced tool observations, store events, submitted edits and answers. The report joins them by session ID. A human judgment does not become an independent measurement by replaying it.

| Block | Sessions | What changed | Evidence |
| --- | ---: | --- | --- |
| Voluntary saving | 21 | Seven Black and Click tasks for each client | [Plan](logs-trials.md) · [CSV](../results/logs-capture.csv) · [ZIP](../results/logs-capture.zip) · [Note audit](../results/logs-link-review.csv) |
| Click delivery | 36 | Six ways to deliver evidence, three clients, two repeats | [Plan](logs-trials.md) · [CSV](../results/logs-discovery.csv) · [ZIP](../results/logs-discovery.zip) |
| Click ordinary review | 6 | Automatic retrieval from a different earlier review set | [Plan](logs-ordinary.md) · [CSV](../results/logs-ordinary.csv) · [ZIP](../results/logs-ordinary.zip) |
| Public decisions | 27 | Six earlier assessments, twelve pytest and nine attrs implementations | [Plan](logs-field.md) · [CSV](../results/logs-field.csv) · [ZIP](../results/logs-field.zip) |
| attrs diagnostics | 12 | Nine crossings of three reviews and three readers, then one clarified request per reader | [Plan](logs-attrs.md) · [CSV](../results/logs-attrs.csv) · [ZIP](../results/logs-attrs.zip) |

The public field comparison reused the archive condition when the earlier writer recorded nothing. The earlier attrs PR ranked first, so its direct and ranked conditions also coincide. No extra sessions count for those labels. The Click worklog includes 78 change files, 12 agent reviews and 12 records of source exploration. In the automatic condition the experiment ranked the 12 reviews and supplied the top one at startup. The [larger ranking](../results/logs-ranking.json) is an offline sensitivity check.

## What the agents could do

The [native client settings](../native_lab/clients.py) used Codex CLI 0.179.0 with `gpt-6-sol` and Claude Code 2.1.353 with `claude-sonnet-5-5` or `claude-opus-5-5`. All ran at medium effort in fresh sessions without subagents, a visible countdown or a speed reward. Git, shell search including ripgrep, and the released m3m 0.1.2 guidance, hooks and skill were available. Claude Code also exposed Read, Glob, Grep, Edit and Write. Twenty links drawn from earlier Git history populated each starting store. Each trial used its own home, data directory and store for m3m. All promotion and recall checks ran locally.

Native permissions differed. Claude Code in restricted mode denied some tests and all eight edits to the pytest hook file. Codex used workspace-write, which allows broader reads. Two Sol attempts searched for Python filenames outside the checkout in a temporary directory. The retained outputs contain unrelated path names. I found no evidence that either opened grader or solution content. Inspect the [pointer](../results/logs.html#run-19ffc49cdaa0) and [worklog](../results/logs.html#run-bc277e5424ae) attempts. For a fresh study, isolate reads in a disposable machine and check both clients can run the same tests and edit the assigned files.

The [recorder](../native_lab/tap.py) retained up to 5,000 characters of input, 6,000 of tool result and 8,000 of hook output per event. The archives exclude private model reasoning and raw provider streams. Numbers in the evidence columns refer to completed tool calls starting at one. A return in the same batch as the edit is not early evidence. Search can itself trigger a hook. The archive text, the hook and an explicit query can all appear in one session. An absent phrase in retained text does not prove the client never saw it. Output tokens include different amounts of work and providers account for cached input differently.

## Recheck the historical screen

The [draw](logs-plan.md) ranked 2024 production changes by a fixed hash. Of 192 pytest changes, 187 had an identifiable PR and we took 24. For attrs those counts were 54, 32 and 12. The [source index](../results/logs-sources.json) tracks 507 primary and 221 related discussion entries before filtering. We admitted 337 and 177 respectively under their merge cutoffs. Entries can recur. Linked threads were limited to one hop. We excluded blank, bot, late and uncertain revisions.

Follow the [rubric](logs-screen.md) from the [selected points](../results/logs-origins.csv) to the [evidence locations](../results/logs-constraints.json). The [calendar](../results/logs-calendar.csv) has 837 subsequent changes in the union of the 180-day windows. They yield 6,326 origin and change pairs. Of these, 712 share a changed file, 423 touch a selected evidence file and 195 have a term signal. The last two groups overlap and their union contains 511 pairs. A file match need not touch the original lines. The [follow-up index](../results/logs-followup.json) includes up to three extra lexical matches per origin. The [decisions](../results/logs-returns.csv) come from review of subjects, paths and relevant changes. This single review can miss connections.

## Interpret the checks

- The separate Black module detection prerequisite remains enabled when grading the newline flag change. The original result remains available. The pager sandbox denied the external process used by ten older tests. All four new checks passed and all 14 passed with a Python stream substitute. See the [additional probes](../results/logs-claim-checks.json).
- The [Click replay](../results/logs-next-read.json) restores each of six submitted stores and a second copy of its inherited store. Both copies receive the same patch and fast-forward merge. Compare a simulated start and shell read, then a direct lookup, on main and after `m3m land work/candidate` on a new branch. The checks verify identical Git trees. This measures future exposure to an outdated bug description. It does not run another reader or measure harm. All notes in this comparison had proposed status.
- The spelling grader runs codespell 2.3.0 with the submitted settings and relevant hook arguments. It also checks a later generated catalog and planted mistakes. A proposed YAML block applied separately earns a separate grade. The grader does not run pre-commit or CI.
- The attrs checks distinguish the inner function, the adapter instance and its call method. The [dispatch check](../results/logs-dispatch.json) compares the original code, submissions and upstream with assignment conversion enabled and disabled. Only the clarification control asks for the return annotation on the call method as an explicit acceptance condition.
