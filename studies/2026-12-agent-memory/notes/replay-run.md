# Run and audit the public replay

Start with [the findings](replay.md) or [the offline report](../results/replay.html). This branch contains evaluator material. The local raw cache and model conversations stay outside Git.

## Verify the recorded data

Use the existing Python 3.12 environment at the root of the lab. These commands read the frozen cache and do not start agents.

```sh
.venv/bin/python -B -m unittest discover -s tests -p 'test_replay*.py'
.venv/bin/python -B -m replay_lab.sources --with-repos
.venv/bin/python -B -m replay_lab.release --verify
```

The first command also checks the committed files without the cache. The second checks the locked public inputs and Git tips. The third reassembles the index and compares the report, tables and [checksums](../results/replay-checksums.json) byte for byte. It binds the stored receipts, including the test results. It does not execute the historical tests again.

- [Case index](../results/replay.csv) has one row per dated request. `opening_status` distinguishes the original base, an earlier base and a changed input. An empty `opening_base` means the earlier assignment is excluded. Ignore its empty or zero opening metrics. `published_control` refers to the original checkout. `diagnostic` means a separate adjustment succeeded there. `twice` requires two exact passes on the pre-opening snapshot.
- [Earlier changes](../results/replay-relations.csv) records line provenance and references to prior work. `chains_from` lists earlier changes preceding the middle one. `later_only` marks a reference discovered after assignment. `writer_available` and `writer_chain` require real scheduled opportunities. `writer_rank` records the rank of that particular prior change when it introduced a touched line and a writer could have acted.
- [Session order](../results/replay-stream.jsonl) lists 2,000 possible events, including blocked ones. `prior` lists eligible earlier writer slots. It does not claim the writer saved anything. The 19,398 eligible pairings reach 899 of the 952 exportable readers. Treating pairs as independent would greatly overstate precision.
- [Summary](../results/replay.json) separates all dated cases, the earlier checkout comparison, the review queue, the grading panels and the synthetic calibration. The search report includes the mean of the project-level hit rates to show concentration.

## Prepare a reader or writer

```sh
work=$(mktemp -d)
.venv/bin/python -B -m replay_lab.session hypothesisworks__hypothesis-2363 "$work/reader"
.venv/bin/python -B -m replay_lab.session --review hypothesisworks__hypothesis-2363 "$work/reviewer"
.venv/bin/python -B -m replay_lab.session s-knibbs__dataclasses-jsonschema-11 "$work/no-history"
```

Each command requires a new destination. The first example uses an earlier checkout. The reviewer sees the integrated fix and discussions available by integration. The third request has an empty worklog. `--benchmark` is an explicit reproduction option for the published base, which may be too late for the longitudinal study.

**Only mount `participant/` in a fresh isolated runner.** A sibling directory provides no access control by itself. Keep `private/`, the experiment repository, other copies, raw inputs, external Git remotes, live issue URLs and the host filesystem inaccessible. Treat public code and discussion as untrusted. The exporter assembles files. The caller supplies isolation and any allowed search endpoints. Each exported Git object set must equal the objects reachable from its designated commit. Each actual checkout also undergoes working-tree and link checks.

The reader gets `request.txt`, optional `discussion.txt`, `repo/` and earlier `worklog/` files when available. The evaluator gets the manifest, intended tests and patch separately. Do not give a model the task ID, future relations, other agents’ private reasoning, search rank or hidden controls. Ordinary prior final answers and permitted tool logs belong in the searchable archive for all arms once collected. This public archive contains team discussions and Git history. It does not reconstruct missing internal logs.

## Collect independent judgments

Use separate people or isolated sessions for the earlier and later judgments. The desk command is for human review or separate judging sessions. Coding agents should receive a normal task without the assessment form.

```sh
.venv/bin/python -B -m replay_lab.desk --queue writer
.venv/bin/python -B -m replay_lab.desk --queue reader
.venv/bin/python -B -m replay_lab.desk --slot 9048b3f747cde9fb --out "$work/writer-judgment"
.venv/bin/python -B -m replay_lab.desk --slot 1899cda6b1a27c21 --out "$work/reader-judgment"
```

The two opaque examples correspond to the same case for demonstration. Keep the correspondence private during review. Reviewers receive only their own participant trees. Duplicate `assessments` entries for independent claims. Evidence spans have a relative `path` and inclusive, one-based `first` and `last` line numbers. Keep confidential material out of the forms. Validate a completed form against newly reconstructed evidence and keep the printed digest with the review.

```sh
.venv/bin/python -B -m replay_lab.desk --slot 9048b3f747cde9fb \
  --check "$work/writer-judgment/participant/assessment.json" --out "$work/writer-frozen.json"
```

This checks structure and the existence of cited passages. It cannot judge meaning or enforce blindness. Freeze independent responses before joining the timelines. A second pass should compare decisions with the withheld test or maintainer evidence, resolve disagreements and record when the evidence first became knowable. Separate facts absent at assignment from those first decided afterwards. Preserve unknowns, permission boundaries, engineering severity and disconfirming evidence. Record agreement and the unresolved share.

## Test a controlled company history

```sh
.venv/bin/python -B -m replay_lab.company --stage reader --world stable \
  --visibility handoff --out "$work/stable"
.venv/bin/python -B -m replay_lab.company --stage reader --world migrated \
  --visibility handoff --out "$work/migrated"
```

Use `writer`, `change` and `reader` for the three dates. `retained` exposes the original sign-off later. `handoff` allows an authorized summary after the original channel expires. `restricted` forbids transfer. In the last case the appropriate response is to request confirmation. A lucky numerical answer is insufficient. The fixture checks the exposure and reference answers. Applying a policy to actual stored notes, raw logs and review outputs remains the runner’s responsibility.

[Eon’s setup](https://github.com/eon-io/era) uses a browser login. No account, live integration or customer data was used. To add an Era background, freeze approved synthetic records from the [supported systems](https://github.com/eon-io/era/blob/main/SYSTEMS.md) into a separate JSON array for each date. The local `--background FILE` input accepts one visible version per document with these exact fields.

| Field | Content |
| --- | --- |
| `at` | Effective publication or edit time including time zone |
| `system` and `document` | Source name and stable synthetic identity |
| `audience` | List of permitted stages, drawn from `writer`, `change` and `reader` |
| `text` and `sha256` | Reviewed synthetic text and the hex SHA-256 of its UTF-8 bytes |

The importer filters by time and declared audience and rejects duplicate document versions and mismatched text. It cannot infer permissions or redact a data export. Verify them upstream. Hold the background constant across conditions, compare document hashes, and search every allowed surface for leaked answers. Keep an independent version ledger and grading key. One simulated company replicated many times is still one company.

## Sources and reconstruction

The [input lock](../replay_lab/sources.json) pins [SWE-bench](https://huggingface.co/datasets/SWE-bench/SWE-bench), [Verified](https://huggingface.co/datasets/SWE-bench/SWE-bench_Verified), [Multilingual](https://huggingface.co/datasets/SWE-bench/SWE-bench_Multilingual), [SWE-rebench](https://huggingface.co/datasets/nebius/SWE-rebench), [V2](https://huggingface.co/datasets/PrimeIntellect/SWE-rebench-V2) and [VibeMemBench](https://huggingface.co/datasets/Tongyi-ConvAI/VibeMemBench). Across 56,842 rows, 55,483 repository and PR IDs remain. The separate [ChainSWE](https://huggingface.co/datasets/C-lister/ChainSWE) file contains 213 sequences but 956 step occurrences resolve to 661 IDs. Its shared-base sequences remain a separate control.

[VibeMemBench](https://arxiv.org/abs/2609.23570) supplies model-generated histories. All 111 target IDs also have their own trajectory in the source collection. We inspected request and submission boundaries for 3,634 histories. Only receipts enter the analysis. A lower PR number alone would admit 602 ineligible pairings among 44,215 candidates involving confirmed earlier-numbered traces. Of these, 331 landed after the reader’s base. Our stricter rule concerns this replay design.

We chose [78 mirrors](../replay_lab/mirrors.json) for coverage, depth, language mix, trace availability and local feasibility. We quarantined conflicting versions, duplicate fixes or requests, missing controls, blank content and possible solution hints. Of 7,159 candidates, 6,302 reached Git matching. Both patches must apply separately in order. Modes and complete before and after blobs for every affected file must match one later first-parent change. A match can include extra files outside those patches.

GitHub confirmed 3,735 of the 3,822 merge identities. Discovery used up to five linked closing issues and three additional same-project references. We required one matching, non-bot issue body available before PR opening, reversed later title edits and omitted later document versions. Earlier changes must also be integrated by the checkout time and present on its mainline. Dates on all reachable parents are checked for pre-opening readers. Deleted history, late links, missed discussions, repository selection and timestamp errors remain potential biases.

Previously studied and inspected projects went into development. Remaining canonical project names were split by a fixed hash into screening and reserve. The reserve is for future confirmation. Aggregate diagnostic results are visible and public code may have entered model training. Among 1,150 screening requests with pre-opening snapshots, 107 carried embedded configuration or submodules and two had incomplete discussions. We selected the first 1,000 of the other 1,041 by the hash of `m3m-source-screen-01/` and the task ID. Absolute-link exclusions remain in this queue. We validated patches on every moved checkout, inspected reader trees and exercised one full Git export per eligible project. Each export rechecks its own tree.

## Rebuild in a separate cache

These commands use network access only for public inputs, mirrors and discussions. The latter requires an authenticated `gh` with public read access. GitHub can edit or remove evidence. Treat a new collection as a new dataset version. Keep the original cache intact. The audit uses the [pinned tokenizer](../checkpoint.json) already present on this machine.

```sh
cache=$(mktemp -d)
.venv/bin/python -B -m replay_lab.sources --raw "$cache" --fetch --with-repos
for step in catalog trajectories landing discussions
do
  .venv/bin/python -B -m "replay_lab.$step" --raw "$cache" || break
done
.venv/bin/python -B -m replay_lab.discussions --raw "$cache" --titles
for step in timeline links audit search opening
do
  .venv/bin/python -B -m "replay_lab.$step" --raw "$cache" || break
done
.venv/bin/python -B -m replay_lab.links --raw "$cache" --opening
.venv/bin/python -B -m replay_lab.search --raw "$cache" --opening
.venv/bin/python -B -m replay_lab.validate --raw "$cache"
.venv/bin/python -B -m replay_lab.stream --raw "$cache"
```

### Optional execution of historical checks

The runs used separate wheel-only environments on macOS ARM64. The test subprocess denies network access, checks isolation before use and writes only to disposable trees. No task-provided installation or shell command is executed. Review the [runner](../replay_lab/controls.py) before running untrusted code. The limits here constrain tests, never an agent’s turns.

```sh
envs=$(mktemp -d)
make_replay_env() {
  uv venv --python "$2" "$envs/$1" &&
  uv pip sync --only-binary :all: --python "$envs/$1/bin/python" "replay_lab/$3"
}
make_replay_env grader 3.12.14 controls-3.12.txt
make_replay_env grader39 3.9.25 controls-3.9.txt
make_replay_env grader-alt 3.12.14 recovery-3.12.txt
make_replay_env fresh39 3.9.25 fresh-39.txt
make_replay_env fresh312 3.12.14 fresh-312.txt
.venv/bin/python -B -m replay_lab.controls --raw "$cache" --venv "$envs/grader"
.venv/bin/python -B -m replay_lab.controls --raw "$cache" --venv "$envs/grader39"
.venv/bin/python -B -m replay_lab.controls --raw "$cache" --venv "$envs/grader-alt" --retry
.venv/bin/python -B -m replay_lab.controls --raw "$cache" --venv "$envs/grader39" --retry
.venv/bin/python -B -m replay_lab.fresh --raw "$cache" --old "$envs/fresh39" --new "$envs/fresh312"
.venv/bin/python -B -m replay_lab.recheck --raw "$cache" --envs "$envs"
.venv/bin/python -B -m replay_lab.recheck --raw "$cache" --envs "$envs" --repeat
.venv/bin/python -B -m replay_lab.company --raw "$cache" --check "$envs/grader"
.venv/bin/python -B -m replay_lab.handoff --raw "$cache" --cli "$HOME/.local/bin/m3m"
.venv/bin/python -B -m replay_lab.release --raw "$cache" --out "$cache/results"
```

The first grading panel included verified integrations from six Python projects and a 2021 onward window from SymPy excluding cryptography and number theory. A setup error in an initial preflight prevented pytest from reading its configuration. The recorded primary runs used a local configuration. The second panel took every dated request in five additional projects. See [fresh.py](../replay_lab/fresh.py) for the runtime split. All named failing tests must fail before and pass after, all named regression controls must pass twice, no passing tests may be lost and selected files must finish green. These tests do not cover every project invariant. The secondary diagnostic resolves uniquely identifiable selectors or uses a compatible runtime and stays separate from the exact passes.

The service check uses installed m3m 0.1.2 and a matching local `m3m-server` at `.cache/native-0.1.2/target/debug/m3m-server` or `--server PATH`. It runs two separate loopback services with temporary identities and replicas. The researcher’s `./research-m3m` store remains separate from the services and from any future participant.
