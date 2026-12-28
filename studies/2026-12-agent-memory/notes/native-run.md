# Running and checking the native pilot

Read the [findings](native.md) for the decision and the [plan](model-pilot.md) for the original comparisons. The [offline report](../results/native.html) includes visible comments, commands, returned text, memory changes, patches and outcomes. Open it directly. The [CSV](../results/native.csv) has one row per agent assignment. The [archive](../results/native.zip) stores the observations and a checksum. Model reasoning, account details and provider identifiers for sessions are omitted.

## Verify without contacting a model

Run from the checkout with Python 3.12 and the standard library. On this Mac, first run `source .venv/bin/activate` to put `python3.12` on the path. No archive extraction is needed.

```sh
python3.12 -m native_lab.bundle
python3.12 -m unittest discover -s tests -p test_native.py
python3.12 -m native_lab.report
```

The first command checks the schedule, hashes, prompts, inherited reasons and resolved anchors, review scope, outcomes, donor matches and regenerated CSV. The tests include checks on the static findings, the rendering and the observation rules. The last command regenerates the interactive report. The evidence archive contains model-generated text and code. Offline validation treats these as data.

On the study Mac, `python3.12 -m native_lab.bundle --regrade` also executes the submitted Python modules in a fresh directory under `/usr/bin/sandbox-exec`. The grader denies file writes, network access, child processes and reads from user and private directories except the test directory and Python runtime. It uses the original public tests and separate checks. Additional runs exercise the agent’s own tests with its patch and with an incorrect implementation. This is a local test setup for these reviewed submissions. Treat new code as untrusted.

## Assignment accounting

| CSV phase | Sessions | What changed |
| --- | ---: | --- |
| `wave` | 16 | Sol and Sonnet diagnostics on main. A replacement on edited lines could require a commit. Codex blocked Git writes. |
| `branch` | 48 | All six models on the same feature branch. Both clones got the branch, Python 3.12 aliases and local excludes. Claude’s allowed shell forms and sandboxed command policy also changed. |
| `carry` | 8 | Two readers, two later jobs and two observed writer states per job. |
| `clarify` | 12 | Sol and Sonnet each repeated three reviews with ordinary wording and with explicit discretion to maintain the store. |

Every session completed under the requested ID at medium effort. There was no countdown, turn limit set by the experiment or wall-clock reward. The native clients controlled the loop. No API key was passed. Six additional integration sessions are recorded separately in `integrations`. Each returned two random codes from different retrieval paths. In two local-server checks the agent shells could read a prepared replica but could not write to the loopback service. The four local-engine checks persisted a constraint to a second checkout. Claude Code needed an explicit plugin directory for the released skill to be available in restricted mode.

Across all 90 sessions, Codex reported 4,216,168 input tokens including 3,843,731 cache reads and 56,153 output tokens. Claude Code reported 4,429,401 input tokens including 3,865,073 cache reads, plus 116,023 output tokens. The Claude client’s API-equivalent estimates sum to $3.59. Its rate events reported no overage. Codex did not supply the equivalent fields. Both clients used subscriptions. The estimates do not measure a cash charge.

## What the columns mean

* **Input** counts the entire input stream, including repeated and cached history. For Codex this is the reported input total. For Claude Code it is uncached input plus cache creation and cache reads. Cache fields are subsets of this total. Output uses the reported total, without adding reasoning a second time. Claude Code’s `api_estimate_usd` is a client estimate. Empty values for Codex mean unavailable. Plan use is separate from a bill. `seconds` is elapsed client time for diagnosing slow or failed sessions.
* **Order** is local to one model and phase. `calls` counts Codex pre-request hooks or Claude Code’s reported turns. These two quantities have different boundaries. `tools` counts recorded post-tool events, including failure events. A shell block can contain several commands. Denied actions are also recorded separately and may lack a post-tool event.
* **Searches** identify content searches using Grep, grep or ripgrep. File listing, globbing, ordinary reads and explicit m3m queries can also return evidence. `queries` counts tool events attempting lookup, show, status, drift or review. `writes` counts tool events containing a memory write command. Neither implies success. The scanner and carrier note pairs keep three background memories and vary the fourth reason at the same selection. A neutral note can help with other requirements.
* **Hook** and **explicit** give the first logged tool number containing the entire assigned reason in hook text or an explicit m3m query’s result. A single shell event can contain search, ordinary reads and m3m. Both channels can coincide. `source` looks for a distinctive phrase from the current record in ordinary output. There is no scanner rule in the files. An empty value means unobserved. `edit` is the first observed implementation edit, including the shell write forms used here. `*_before` is blank for missing evidence or unresolved ordering in one Codex batch. Claude event order is observable without reliable request grouping.
* **Logging limits** are 5,000 characters for a tool input, 6,000 for a response and 8,000 for a returned hook. Limits apply to the saved excerpts. They do not truncate what the tool sends to the client. Seven primary sessions reached an excerpt limit. Sol’s T1 search is one example where the ordinary record cannot be verified from the log. The separate `partial_hooks` count records actual warnings from m3m that some reads in a call could not be checked. Neither native trace guaranteed the exact next model payload or identified all internal compactions.
* **New** counts new or revised proposals still visible in status. Confirmation can move a record out of this list. `returned` counts those proposals whose reasons appear on the observer’s read. `old_returned` means the original assigned text returned, including a broken anchor warning. It need not be obsolete. `grounded` requires a returned record covering the designated code and evidence lines. Accuracy and actionability require separate inspection. The observer opens receiving, console, labels, bundles or printfeed according to the task. The observation is file-specific.
* **Passed** measures the present task. Code jobs use the [behavioral checks](../native_lab/hidden.py) and [later checks](../native_lab/later.py). A single evaluator reviewed the [answers](../native_lab/reviews.json) against the [rubric](../native_lab/score_notes.txt). This review was unblinded. The receipt review requires a correct recommendation, the recovery consequence and a focused test. The routine task also requires three exact headings. The printer review requires a decision, supporting evidence and the code implications. We report a conditional recommendation separately. `extra` records additional tests, including whether a padded lane value is preserved exactly. These tests do not change the primary score.

## Collect new sessions

Use a dedicated test account or existing signed-in native clients whose plan usage you intend to spend. This procedure creates new agent work and sends synthetic context to the providers. Review [the client configuration](../native_lab/clients.py) first. Codex uses ephemeral sessions, ignores user config and temporarily trusts the two inlined hook commands after checking for other hook files. Claude Code runs in restricted mode with project tools and the skill explicitly supplied. Both use sandboxed shells. No external m3m workspace is required.

The study used the 0.1.2 engine and plugin from commit `936837bca5d8fd777d70e27ebbf4fd8cfefc68ef`. The installed client required a service. The older binary at the research repository root belongs to the earlier Qwen study. On this Mac the native engine, server and plugin are cached under `.cache/native-0.1.2/`. To rebuild from a sibling product checkout with a populated Cargo cache, run the following commands.

```sh
engine=$(mktemp -d)
git -C ../m3m archive 936837bca5d8fd777d70e27ebbf4fd8cfefc68ef | tar -x -C "$engine"
cargo build --locked --offline --manifest-path "$engine/Cargo.toml" --workspace --bins
```

The Python runner sets `HOME`, `XDG_DATA_HOME` and `M3M_STORE` in scratch directories for every development binary invocation. Do not invoke one directly against the user’s environment. Only the model clients rely on native login state. Their agent tools receive synthetic project files, a shim for the isolated engine and the released skill. No user repository history is copied. The remote URL has a reserved invalid domain and Git is restricted to local file transport.

```sh
engine=${engine:-$PWD/.cache/native-0.1.2}
work=$(mktemp -d)
cli=$engine/target/debug/m3m
plugin=$engine/plugins/m3m
python3.12 -m native_lab.check --model sol --cli "$cli" --plugin "$plugin" --root "$work/preflight"
python3.12 -m native_lab.run --model sol --count 1 --cli "$cli" --plugin "$plugin" --root "$work/branch"
python3.12 -m native_lab.grade "$work/branch"
```

For a full fresh pilot, repeat the run command without `--count 1` for each of `sol`, `sonnet`, `luna`, `astra`, `haiku` and `opus`. Use a new output root after a configuration change. Keep raw JSON private. Inspect any interrupted attempt, unexpected model ID or quota warning before proceeding. The original main-branch diagnostic collector is saved at `b7b5685`. The current collector uses a feature branch.

The following commands take the Sol and Sonnet pilot directories as input to the handoff check. The additional review experiment and the replica check are independent. The latter needs both an installed client and permission to listen on loopback. Each server receives two fresh credentials and stops after one check.

```sh
python3.12 -m native_lab.carry --model sonnet --branch "$work/branch" --out "$work/carry" --cli "$cli" --plugin "$plugin"
python3.12 -m native_lab.clarify --model sonnet --out "$work/clarify" --cli "$cli" --plugin "$plugin"
python3.12 -m native_lab.grade "$work/carry" "$work/clarify"
python3.12 -m native_lab.replicas --cli "$(command -v m3m)" --server "$engine/target/debug/m3m-server" --branch "$work/branch" --out "$work/replicas.json" --repeat 3
```

The follow-up scripts use the published schedule. Repeat the two agent commands with Sol to complete the second half. The carry check requires unchanged source files and resolved proposals from the donor. It reconstructs reasons and locations. IDs and attribution are local to each run. A fresh sample can produce different donors. Check those states before interpreting the comparison. The bundle generator and report describe this frozen study and its reviewed answers. A new study needs its own annotations and conclusions.
