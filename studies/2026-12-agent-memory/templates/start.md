# What should a coding agent remember?

This evidence package accompanies the December 2026 working paper for m3m. We compared fresh coding sessions on the same assignments with and without an extra record, varying which original sources survived. We also followed decisions from a writer’s session to a later reader’s code.

From this directory, run the complete offline check with Python 3.9 or later. No credentials or packages are needed.

```sh
python3 -B review/check.py
```

* The [reader guide](review/README.md) maps the comparisons to their evidence. [All 40 estimates](paper/forty.md) have a common [uncertainty table](paper/forty.csv).
* The [follow-up studies](review/EXTENDED.md) cover changing evidence, a capacity limit on the writer, searchable discussions and the timing of summaries.
* The [case guide](review/TRACE.md) traces a fact through the input, tool return, implementation and grade. It also identifies the original and corrected historical replays.
* The [reproduction guide](review/REPLAY.md) starts with a working example you can inspect locally, including every record the agent could search.
* The [supplement](review/SUPPLEMENT.md) follows individual facts into tool returns, edits and tests.
* The [references](review/references.bib) and the [source ledger](paper/public-sources.csv) identify the literature and public assignments.

The research assistant conducted this study for the product team. The protocols were versioned internally. The checks verify calculations against the supplied data. They cannot independently authenticate a logged session or validate a judgment.

Keep these files outside any participant workspace. They include future decisions, expected behavior and assessment code.
