# Replaying the public-history study

Start with the [findings](field.md) or [interactive report](../results/field.html). The HTML is self-contained. Clicking a source link opens GitHub. Everything else in the replay, including switching sessions and looking at saved tool events, runs locally. The observations are bounded excerpts of public work, with local identifiers removed.

## Check the frozen observations

From the private experiment checkout, use the Python 3.12 standard library. The following verification reads data and Git history. It makes no model calls and runs no submitted code.

```sh
.venv/bin/python -BS -m field_lab.archive --history
.venv/bin/python -BS -m field_lab.report --check
.venv/bin/python -BS -m unittest discover -s tests -p 'test_field*.py'
```

The archive validator checks the payload checksum, expected assignments, paired starting states, masks, selections, evidence, patch hashes, behavioral labels and regenerated CSVs. The history option also matches the recorded collection source hashes to commits on this branch. Omit that option if you have only a source snapshot. The report check requires the saved HTML to match the template and archived results exactly. Rebuilding without `--check` overwrites only the generated report.

| File | Contents |
| --- | --- |
| [field.zip](../results/field.zip) | Redacted observations, submitted files, public project notices, review labels and execution results. The checksum detects accidental corruption. |
| [field.csv](../results/field.csv), [field-grades.csv](../results/field-grades.csv) | Later and earlier reviews, with final-answer judgments matched by an eight-character digest of the assignment and answer. |
| [field-build.csv](../results/field-build.csv), [field-checks.json](../results/field-checks.json) | Implementation, usage-hint and coverage sessions, with test results, unified diffs and historical controls. |
| [field-witness.json](../results/field-witness.json), [field-objections.json](../results/field-objections.json), [field-guard.json](../results/field-guard.json), [field-extended.json](../results/field-extended.json) | Historical checks, selected objections on other patches, the single-condition change in one submission and the larger test runs. |
| [field-calendar.csv](../results/field-calendar.csv), [field-sample.json](../results/field-sample.json) | Earlier changes and follow-up overlaps, then a separate list selected without using later outcomes. Keep the calendar out of writer sessions. |

### Reading the evidence

Each trial has its own process, conversation, checkout and scratch m3m store. Only the public source and staged work for that trial were placed in its checkout. No personal project or production memory store was used. Signed-in Codex CLI 0.179.0 and Claude Code 2.1.353 ran at medium effort with `gpt-6-sol` and `claude-sonnet-5-5`. These two client and model combinations cannot separate model scale from the harness. The models may have seen upstream work during pretraining.

The [released m3m plugin and engine setup](native-run.md#collect-new-sessions) is the same as the native pilot. The engine and plugin came from revision `936837bca5d8fd777d70e27ebbf4fd8cfefc68ef`. Every development binary runs through a shim or launcher setting `HOME`, `XDG_DATA_HOME` and `M3M_STORE` to a disposable directory. Avoid running the binary on its own. Research notes use `./research-m3m` in a separate branch-local store. The agents never see these notes.

The [adapter](../native_lab/evidence.py) keeps final text and bounded tool activity. The capture limits are 5,000 characters for input, 6,000 for a result and 8,000 for the hook. A complete match requires the normalized text in an automatic return or an explicit m3m result. A shorter fragment cannot earn a full match. A record present in storage may never be observed. An unobserved return can also reflect clipping. The Django helper selection ended on line 1161 in the observed store, one closing parenthesis before the requested end. All four relevant stores resolved it identically.

- `hook` and `explicit` are first observed tool positions, counting from one. `together` includes separate tools issued in one Codex request. A return from the same batch as an edit cannot establish prior availability. Claude provides event order without a trusted batch boundary.
- `search` counts observed Grep, rg, grep or git grep actions. `history` covers selected Git history commands. A compound command counts as one tool event. `on_search` identifies an automatic return on the earliest matching event. Search can also lead indirectly to a memory through a subsequent file read.
- `writes` counts matching command strings. `new` counts final proposed records whose ID and reason pair was absent initially. Replacing a note can keep the total store size unchanged. Neither column certifies truth, completeness or utility.
- `input` includes repeated context and cached tokens. `output` uses client totals. Protocols differ. No time or token countdown was shown, and these trials estimate no cost savings.
- `functional` requires a submitted change and the fixed behavior checks. No patch counts against task completion. Missing component results stay blank. `detects_defect` requires the submitted test module to pass on the patch and a newly submitted test to fail on the broken version. We match failures to test definitions and inherited cases, excluding test programs embedded inside strings. Fixture transfer is a separate diagnostic.

## Re-execute the reviewed patches

The following commands **run code** from these reviewed public snapshots and submissions. They use fresh directories and macOS `sandbox-exec` with no network, scoped reads and writes, and only the verification interpreter allowed to execute. Child processes are enabled for pytester and the worker check. These constraints are specific to the current examples. Review any new submissions before running them.

The two extra Python environments and public Git mirrors are cached under the ignored `.cache` directory on the study Mac. The following commands use temporary output and compare it byte for byte.

```sh
check=$(mktemp -d)
python_eval=.cache/field-eval/bin/python
"$python_eval" -B -m field_lab.archive --regrade --source .cache/public
"$python_eval" -B -m field_lab.witness --source .cache/public --out "$check/witness.json"
"$python_eval" -B -m field_lab.objections --source .cache/public --out "$check/objections.json"
"$python_eval" -B -m field_lab.guard --source .cache/public --archive results/field.zip --out "$check/guard.json"
.cache/field-xml/bin/python -B -m field_lab.extended --source .cache/public --archive results/field.zip --out "$check/extended.json"
cmp "$check/witness.json" results/field-witness.json
cmp "$check/objections.json" results/field-objections.json
cmp "$check/guard.json" results/field-guard.json
cmp "$check/extended.json" results/field-extended.json
.venv/bin/python -BS -m field_lab.calendar --source .cache/public --out "$check"
cmp "$check/field-calendar.csv" results/field-calendar.csv
cmp "$check/field-sample.json" results/field-sample.json
```

For a fresh machine, prepare the same disposable environments and Git mirrors first. Use full history. The historical commits, companion versions and calendar cutoffs are pinned in [cases.py](../field_lab/cases.py) and [calendar.py](../field_lab/calendar.py). This study used Python 3.12.14, Git 2.54.0 and ripgrep 16.0.0.

```sh
mkdir -p .cache/public
for repo in pytest-dev/pytest pytest-dev/pytest-xdist python-attrs/attrs django/django psf/black pallets/click pallets/flask
do
  git clone --bare "https://github.com/$repo.git" ".cache/public/${repo##*/}.git"
done
uv venv --python 3.12.14 .cache/field-eval
uv venv --python 3.12.14 .cache/field-xml
uv pip install --python .cache/field-eval/bin/python --only-binary :all: pluggy==1.6.0 iniconfig==2.1.0 packaging==24.2 pygments==2.19.2 execnet==2.1.1 attrs==23.2.0
uv pip install --python .cache/field-xml/bin/python --only-binary :all: pluggy==1.6.0 iniconfig==2.1.0 packaging==24.2 pygments==2.17.2 execnet==2.1.1 attrs==23.2.0 xmlschema==3.4.5 elementpath==4.8.0
```

## Collect fresh sessions

These commands use model subscriptions, send public project context to the providers and run historical code in native clients. Review [the client settings](../native_lab/clients.py) first. Keep the raw captures private. The [review](field-plan.md), [implementation](field-build.md), [usage-hint](field-access.md) and [coverage](field-coverage.md) plans explain the ordering. The original collectors are preserved at `ddaf8e8`, `a0568fe`, `00c0eec` and `ed446ef` respectively. Use the current combined collector for new work with a fresh output directory.

```sh
work=$(mktemp -d)
engine=$PWD/.cache/native-0.1.2
eval_py=$PWD/.cache/field-eval/bin/python
.venv/bin/python -BS -m field_lab.history --source .cache/public --cache "$work/packs"
set -- --source .cache/public --cache "$work/packs" --out "$work/sessions" --cli "$engine/target/debug/m3m" --plugin "$engine/plugins/m3m"
.venv/bin/python -BS -m field_lab.run "$@" --model sol --phase reader --count 1
.venv/bin/python -BS -m field_lab.implement "$@" --python "$eval_py" --model sol --repeat 0 --count 1
```

Remove the count limit to run a full block. Use each model with phases `reader` and `writer`, then each with implementation repeats 0 and 1. Sonnet's diagnostic adds `--hint` for both repeats. The separate Sol content check uses `--coverage` with repeats 0, 1 and 2. The review excerpt in this diagnostic is frozen from the original Sonnet answer. A new writer study should identify eligible content in advance and preserve all actual decisions, including silence.

For fresh masked grading, export answers before inspecting condition labels. Create a new judgment CSV in the format of [the original judgments](../results/field-grades.csv). Match the new answer IDs. Never reuse the frozen grades on new attempts.

```sh
.venv/bin/python -BS -m field_lab.assess --root "$work/sessions" --out "$work/answers.json" reader-0 writer-0
.venv/bin/python -BS -m field_lab.assess --root "$work/sessions" --out "$work/reviews.csv" --grades "$work/judgments.csv" reader-0 writer-0
"$eval_py" -B -m field_lab.grade --source .cache/public --root "$work/sessions" --out "$work/checks.json" build-0 build-1 access-0 access-1 coverage-0 coverage-1 coverage-2
```

The archive validator, single-patch diagnostics and narrative describe the frozen study. New sessions need new validation of their design and their conclusions. The evaluator can use reachable Git history, but the runner never puts the reference solution, correction, grading script or later calendar into the implementation checkout.
