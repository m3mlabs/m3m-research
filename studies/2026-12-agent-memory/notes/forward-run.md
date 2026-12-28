# Verify the handoff study

Start with the [findings](forward.md) or [interactive report](../results/forward.html). The report is self-contained. The controls work offline and the original file and commit links open GitHub. In a replay, select a tool number to jump to its bounded output. Use the reader selector to see a repeat. In Changes, choose Handoff request and expand the second reviewer to inspect the crossover.

## What is in the sample?

The unit of capture is a [change](../results/field-sample.json). The unit of utility is a distinct later task. Client, intervention and repetition are paired observations on that task. All 212 sessions used public checkouts with isolated stores. No training or provider calls are necessary to check the results.

| Collection | Native sessions | What is held fixed |
| --- | ---: | --- |
| Earlier release reviews | 72 | 36 revisions, two prompts per revision, same client within a pair |
| Invited crossover | 36 | Same invitation and starting store, other client |
| First later attempts | 62 | 54 on 11 matches and eight on two unrelated controls |
| Main repeats | 6 | Three states each for Sonnet on Black 08 and Flask 36 |
| Days 181–210 | 18 | Six Flask attempts, six Click attempts and six Click repeats |
| Wording comparison | 18 | One Click task, three states in three rotated blocks per client |

Independent comparison notes were authored separately. They add no native sessions. A no-write state shares the omission outcome, including all ordinary review assignments. Check [paired.csv](../results/forward-paired.csv) for the physical session behind each assignment. It includes controls and repeats. Filter to `control=False` and `repeat=0` to recover the main comparison.

## Order of decisions

1. The [sampling code](../field_lab/calendar.py) and [plan](forward-plan.md) precede the individual review outcomes. The researcher knew the commit titles and earlier aggregate follow-up rates. The [independent choices](../forward_lab/reference.py) were committed in `572c4b4`. The [review archive and seal](../results/forward-seal.json) followed in `98734a3`.
2. The [calendar](../results/forward-window.csv) includes 381 distinct mainline commits and 1,444 origin and commit pairs. The [decision map](../results/forward-map.json) in `a5aaf2f` precedes inspection of individual agent notes. It includes all 36 changes. Eight matches directly revisit a decision and three depend on a related interface. Four occurred within a day. Eight had intervening commits. Origins 05 and 23 were also later tasks for 04 and 19 respectively. We found no separately verified cross-project dependency.
3. The [masked review](../results/forward-ratings.csv) uses the [note rubric](forward-measures.md). The [requests](../results/forward-tasks.json) and [reader checks](forward-criteria.md) were fixed before the first reader results. One evaluator mapped relevance, authored the comparison notes, knew the historical solutions and graded masked packets. Answers sometimes revealed their condition. The requests reconstruct one part of a real change. They are not verbatim tickets.
4. The [crossover](../forward_lab/crossover.py) followed the first difference in saving. Only the initial stores entered later trials. Both [abstention categories](../results/forward-abstentions.csv) and [facts expressed in replies](../results/forward-articulated.csv) were judged retrospectively. An empty result on the latter can mean the reviewer expressed another useful point. [Ordinary source clues](../forward_lab/ordinary.py) were chosen after scoring and verified against the earlier checkouts.
5. We extended all 25 unmatched cases by 30 days after the original map was locked. The [additional calendar](../results/forward-later.csv) covers 152 commits in the extra windows, giving 317 pairs. These windows can overlap the original windows of other origins. Two decisions qualified. Seeing a difference on Click motivated the [single-note comparison](forward-wording.md) in `a74510f`. Neither comparison enters the main result. The general and precise texts were both written before the calendar review. Their lengths are 360 and 388 characters. The comparison tests the two texts as a whole.

## Clients and tool evidence

Codex CLI 0.179.0 ran `gpt-6-sol`. Claude Code ran `claude-sonnet-5-5`. Both used medium effort with their native tool loops. The [client setup](../native_lab/clients.py) and [reader prompts](../forward_lab/read.py) preserve ordinary file operations, shell search, Git, the plugin guidance, real post-tool hooks and direct m3m commands. Claude Code also had native file and search tools and received existing sandbox usage advice on coding tasks. Clients decided when to finish. The [usage table](../results/forward-usage.csv) counts actual sessions, including repeats. Reported input already includes cached reads. The client accounting differs. These are descriptive counts and cannot price the gain from memory.

Every trial used the local m3m 0.1.2 engine and plugin from `936837bca5d8fd777d70e27ebbf4fd8cfefc68ef`. [The launcher](../forward_lab/setup.py) sets `HOME`, `XDG_DATA_HOME` and `M3M_STORE` inside scratch space. Git contains only the starting revision and its ancestors. The 20 historical commit pointers provide background noise. They do not reproduce a large, actively maintained shared store. No team workspace, remote sync or research store entered the trials. The study designer uses `./research-m3m` in this checkout.

The [tool records](../forward_lab/metrics.py) count search actions by tool call. One shell call can contain a search, reads and other commands. A full normalized reason in an automatic return or explicit query counts as delivered. The agent quoting the reason later does not qualify. We exclude a shared batch from strict pre-edit evidence where batching is observable. Claude provides order without a reliable batch boundary. Archived action, result and hook excerpts are bounded at 5,000, 6,000 and 8,000 characters. A missing match remains unverified. The [separate trigger check](forward-reach.md) uses a deliberately empty search scoped to a known file and measures what can fire under those conditions.

## Limitations and changes during collection

- Claude Code changed builds while collecting earlier reviews. Eleven ran on 2.1.353 and 25 on 2.1.354, including five and 13 invited reviews respectively. Later runs used 2.1.353. A Sol review on Black 03 reconnected at capacity before the first response. It completed on the intended model and was retained once. See the [build ledger](../results/forward-builds.csv).
- Client writes were restricted. Host reads were less restricted. Four reviewers searched for local dependency locations. No dependency source appeared in those results. In one Flask extension session a background search returned three paths after the answer, and a separate outside read was denied. We retained the first answer and redacted host details. Dropping that attempt leaves five passes out of five. Four main reader tool denials were recoverable. Use an isolated filesystem for further collection.
- The reader checkout was on main and the coding request prohibited commits. [Nineteen post-edit requests](../results/forward-branch.json) hit the engine’s rule for uncommitted selections. These were 14 link requests, including replacements, and five updates. The final lists of proposed IDs and reasons were unchanged in every reader session. One temporary link was retired. A separate replay reproduced each rejection and verified acceptance on a feature branch using the same checkout and store. We reconstructed three subsequent comment edits and mapped one generated record ID to its fresh counterpart. All 46 selections resolved initially. One drifted after a comment change. This diagnostic measures the tool constraint. A future upkeep trial should use writable topic branches.
- The Black 06 probe originally depended on a third promotion in the bundled release. We isolated that prerequisite after inspecting some masked results and retained both scores. The original probe gives 18/22 in all conditions. The corrected one gives 20/22. Dropping stricter cleanup and direct-argument checks on Click 13 and 17 gives 21/22. The [summary](../results/forward-summary.json) also separates code, advice, elapsed time, controls and the subjective Flask 36 decision.
- Later [merged examples](../results/forward-shipped.json), [supplementary checks](../results/forward-secondary.json), [single-branch changes](../results/forward-mechanism.json) and [test transfer](../results/forward-regressions.json) are diagnostics. Black 04 requires another unrelated promotion for the full fixture. We excluded the Click 17 real-terminal test and kept its simulated process checks. On Click 20, we ran each reader’s changed tests on six implementations. These were the old parent, the two historical fixes separately and together, the submitted patch and the patch with only the chained read reversed.

## Verify without executing submissions

Run at the experiment repository root. Python 3.12.14 and full private branch history are available here. The first command validates the archived releases, readers and crossover, rebuilds the tables and HTML in memory and compares the bytes. The second command exercises the study tests, including disposable Git and store checks when the engine is available.

```sh
.venv/bin/python -BS -m forward_lab.report --history --verify
.venv/bin/python -BS -m unittest discover -s tests -p 'test_forward*.py'
```

The five bounded observation archives are [writers](../results/forward-writers.zip), [crossover](../results/forward-crossover.zip), [readers](../results/forward-readers.zip), [extension](../results/forward-later-readers.zip) and [wording](../results/forward-wording.zip). They include public project material under the [source notices](../results/forward-notices.txt). Raw client logs and provider identifiers are excluded. Run `forward_lab.report` without `--verify` to rebuild the exports on this branch.

The next checks read local mirrors of Black, Click and Flask under `.cache/public`. The [earlier guide](field-run.md#re-execute-the-reviewed-patches) describes cloning the bare repositories. The fixed tips are in [calendar.py](../field_lab/calendar.py). The store and engine checks require the original local caches on this Mac. A fresh checkout can omit `--stores` and `--engine` from the provenance check and skip the two CLI replays. The report itself needs neither cache.

```sh
.venv/bin/python -BS -m forward_lab.mapping --source .cache/public --verify
.venv/bin/python -BS -m forward_lab.ordinary --source .cache/public
.venv/bin/python -BS -m forward_lab.provenance --source .cache/public \
  --stores .cache/forward-stores --engine .cache/native-0.1.2
engine=.cache/native-0.1.2
.venv/bin/python -BS -m forward_lab.branch --source .cache/public \
  --stores .cache/forward-stores --cli "$engine/target/debug/m3m" --verify
.venv/bin/python -BS -m forward_lab.reach --source .cache/public \
  --cache "$(mktemp -d)" --out .cache/forward-stores \
  --cli "$engine/target/debug/m3m" --plugin "$engine/plugins/m3m" --verify
```

## Re-execute the reviewed submissions

These commands execute code. They use the cached Python 3.12.14 environment, disposable checkouts and a macOS test sandbox with network denied. The [package list](../forward_lab/python-3.12.14.txt) records the evaluation environment. The agent sessions were separate. Review any new submissions before executing them. The commands below compare results to the saved checks.

```sh
py=.cache/forward-py/bin/python
"$py" -B -m forward_lab.checks --source .cache/public --verify
"$py" -B -m forward_lab.docstring --source .cache/public
"$py" -B -m forward_lab.assess --source .cache/public --verify
"$py" -B -m forward_lab.assess --source .cache/public --later --verify
"$py" -B -m forward_lab.wording_archive --source .cache/public --verify
"$py" -B -m forward_lab.shipped --source .cache/public --verify
"$py" -B -m forward_lab.secondary --source .cache/public --verify
"$py" -B -m forward_lab.mechanism --source .cache/public --verify
"$py" -B -m forward_lab.regressions --source .cache/public --verify
```
