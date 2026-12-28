# Verify the delayed regression checks

Use the private lab checkout with the [pinned replay cache](replay-run.md). The new reports are separate from the frozen release. Both use the same assignment dates. No model or network access is required to verify the reports from the saved receipts.

```sh
.venv/bin/python -B -m replay_lab.challenges --verify
.venv/bin/python -B -m replay_lab.julia_window --verify
.venv/bin/python -B -m unittest discover -s tests -p 'test_replay*.py'
```

The Python receipts live in `.cache/replay-exercise-v1/`. The Julia report uses [24 revision rows](../results/replay-julia.csv) and the original assignment ledger. Verification rebuilds the summaries. To rerun the code, use the commands below.

## What the participant receives

Pick a key from the [Julia window](../results/replay-julia-window.csv). Every checkout, document count and archive hash in the window was checked by exporting it. Run this example for a reader, or add `--review` before the key for the separate post-merge assignment.

```sh
work=$(mktemp -d)
.venv/bin/python -B -m replay_lab.session julialang__juliasyntax.jl-518 "$work/case"
```

Only mount `participant/`. The private controls, schedule, future tests, timing analysis and suggested handoffs stay with the evaluator. Each of the 12 checkouts is the exact first parent of its integration. Every preceding job in this window had integrated before the next opened. The original 59-job schedule has different timing and needs its [own exporter](episodes.md#inspect-an-actual-assignment).

## Reproduce the Julia history

Use a temporary unpacked [Julia 1.11.7 macOS ARM64 archive](https://julialang.org/downloads/oldreleases/) with SHA-256 `74df9d4755a7740d141b04524a631e2485da9d65065d934e024232f7ba0790b6`. Set `runtime` to the directory containing `bin/julia`.

```sh
work=$(mktemp -d)
.venv/bin/python -B -m replay_lab.julia --runtime "$runtime" --out "$work/observed.csv"
cmp "$work/observed.csv" results/replay-julia.csv
```

[The runner](../replay_lab/julia.py) uses a fresh source tree per run and checks that access outside the working area and network listening are denied. [The checks](../replay_lab/parse.jl) call the parser directly in statement and whole-input modes. There is one request check per change, plus a continuing diagnostic and nine parser examples. The first version checked a bare plus sign and assumed a macro node name. Those checks did not distinguish the revisions. The final version follows the project’s infix expression and qualified macro tree examples. All checks ran twice after correction.

## Reproduce the m3m delivery check

Use the installed m3m 0.1.2 CLI, ripgrep and the [local server setup](replay-run.md). The [script](../replay_lab/julia_handoff.py) creates temporary Git checkouts, isolated identities, fresh replicas and a loopback service. No user workspace or hosted credentials are involved.

```sh
work=$(mktemp -d)
.venv/bin/python -B -m replay_lab.julia_handoff --cli "$HOME/.local/bin/m3m" --out "$work/delivery.json"
cmp "$work/delivery.json" results/replay-julia-delivery.json
```

The simulated Codex events use real shell output. Compare `rg -n last_non_whitespace_byte src` with the same query restricted to `src/core/parse_stream.jl`. The script requires the directory search to include the helper definition. Score delivery only when the full original or revised reason occurs in the hook output. A manual lookup comes last because it can refresh the replica. No score here implies that an agent read or acted on the text.

## Reproduce the Python screen

Use the `fresh39` and `fresh312` environments from the [historical checks](replay-run.md#optional-execution-of-historical-checks). The macOS sandbox runs historical tests in disposable folders. Use a new output directory. Each command writes fresh receipts.

```sh
work=$(mktemp -d)
.venv/bin/python -B -m replay_lab.exercise --envs "$envs" --out "$work/impact"
.venv/bin/python -B -m replay_lab.consequences --envs "$envs" --traces "$work/impact" --out "$work/losses.jsonl"
.venv/bin/python -B -m replay_lab.consequences --envs "$envs" --traces "$work/impact" --branch --out "$work/branch.jsonl"
.venv/bin/python -B -m replay_lab.replicate --envs "$envs" --traces "$work/impact" --probes "$work/branch.jsonl" --out "$work/verified.jsonl"
.venv/bin/python -B -m replay_lab.isolate --envs "$envs" --receipts "$work" --out "$work/isolate.jsonl"
.venv/bin/python -B -m replay_lab.challenges --receipts "$work" --verify
```

- Run earlier tests by their published names at the later checkout. Run the new request tests separately with the published test patch. Require the earlier tests to pass on both sides of the fix. Require the new tests to flip. One of 54 later requests, Hypothesis #3920, also passed before its fix under tracing. The screen excludes its 25 pairs. Keep the original grade and investigate instability before scoring agents on it.
- Find added production lines reached by an earlier test and missed by all new request tests. [The table](../results/replay-challenges.csv) contains 48 such pairs and two further cases where a later request extended a test under the same name. Issue rank uses one BM25 query over earlier discussions available at assignment.
- Omitting a block often leaves undefined names. A second check skips a conditional arm and retests the new request. Repeat each detected loss twice with the full published selector list plus the affected earlier checks. [The 20 reproduced omissions](../results/replay-variants.csv) span six jobs. Different omissions may break the same test. A shared or changed test name cannot by itself identify the responsible decision.
- Where an earlier request strengthened a pre-existing top-level test and its body remained unchanged, [restore the previous test](../results/replay-expectations.csv) in a separate trial. Compare each version against the same partial fix twice and verify the previous test on the intact fix. Count only failures unique to the strengthened version as evidence for the added expectation. This still cannot prove that a handoff would prevent the failure.
