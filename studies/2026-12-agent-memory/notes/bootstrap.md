# What the historical bootstrap actually produced

The [historical review](transfer.md) starts each world with the same 96 earlier records. They occupy 46,484 characters or 11,464 Qwen tokens when the reasons are encoded separately without special tokens. The later snapshot contains 6,232,712 characters across 309 files, including searchable release excerpts. Every inherited assertion is proposed.

## How close is the background to the actual work?

The selections touch 45 distinct code and documentation files. One document accounts for 12 records. Two selections are in setup source or its design. None is in the particular doctor file shown in the later patch. A read of that file can surface the added reference without many nearby competitors. The historical check tests navigating a large searchable project with a busy store. It provides little evidence about ranking many competing reasons on the same lines.

I compared each selected block at the original line numbers to the text in each subsequent snapshot. If it differed, I looked for the original block anywhere else in the same file. This is a simple corpus check and says nothing about how m3m resolves the selection.

| Snapshot | Identical position | Identical text elsewhere in file | Changed or gone |
| --- | ---: | ---: | ---: |
| First review | 91 | 5 | 0 |
| Later review | 64 | 31 | 1 |

Real changes here mostly moved text. Selecting only historical examples where the lines survived in the original snapshot also biases the background toward stability. A study of upkeep should sample deletions, renamed files, disputed changes and superseded rules separately.

## An inspection of 12 records

I took every eighth item starting at position four in the newest-first list. I read the reason and original marked passages. The question was how much of the recorded change a future reader could check there. This is an exploratory inspection by one reviewer. The sample is small and the categories are judgment calls.

| Position | Historical change | Inspection |
| ---: | --- | --- |
| 4 | `baee4a8d33` | The usage description directly records the privacy rule. More evidence would be needed for its exceptions. |
| 12 | `f435be1267` | The hook comment describes the counting and suppression behavior. The selection starts and ends partway through an explanation. |
| 20 | `95d33f138a` | The stated one-block limit and why later results should wait are present together. |
| 28 | `b3aabe1c06` | The selected function is just one of many relocated definitions. The architectural constraint needs other files. |
| 36 | `83165f7bde` | The span supports the identifier source. It cannot substantiate the broader changes to synchronization. |
| 44 | `a2ea040fb8` | A response structure is relevant. It cannot verify the execution and locking policy. |
| 52 | `5d182fcf1f` | The selected comment names the write handle and a row. The claim about the sequence of operations needs the corresponding use. |
| 60 | `3d6a774bd8` | A field and its documentation explain what a write records and how that relates to the saved basis. |
| 68 | `3cdb36c9a0` | One helper moved. The broader layering and codec decisions are outside the selected lines. |
| 76 | `e9d9c47696` | The receiving logic explains what happens if a restore marker changes. |
| 84 | `3a59491174` | An upgrade error alone cannot establish the multi-step migration described in the message. |
| 92 | `9fcd27af7d` | The passage explains why another machine cannot identify the folder and what changes that. |

The best examples preserve both a constraint and a consequence. Others attach a multi-file decision to one symbol, or cut a comment mid-sentence. Use these records to supply background and candidate leads. For training targets, separate independent claims, anchor each affected path and its supporting decision, add a future check and have another reviewer validate the result using only evidence available at that date.

To inspect exactly those original records without touching a live store, run the following from the experiment directory.

```sh
.venv/bin/python - <<'PY'
from pathlib import Path
from memory_lab.archive import build
from memory_lab.replay import range_for

archive = build(Path("../m3m"))
for i in range(3, 96, 8):
    item = archive.background[i]
    path, start, end = range_for(item["spans"][0], archive.before)
    print(i + 1, item["spans"], item["reason"])
    print(*archive.before[path].splitlines()[start - 1:end], sep="\n")
PY
```
