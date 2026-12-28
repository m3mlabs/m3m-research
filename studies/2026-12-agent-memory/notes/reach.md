# What can the next session actually retrieve?

The [historical store](bootstrap.md) has 96 proposed reasons attached to 45 project files plus old release excerpts. A failed handoff could mean the claim never existed, the agent never touched the right lines, the tool omitted the reason or the agent ignored it. This check holds the stored text fixed and scripts the reads. It uses no language model and gives no credit for agent skill.

I reconstructed the original review and later snapshots. All 96 proposed records were still in the store. I looked for each complete original code or document passage verbatim in the later version of that file. There was exactly one match for 95 of them, with 31 at different line numbers. One had no match. The probe uses this independent mapping to choose the first line of each surviving block. It is an evaluator with privileged knowledge of the right locations.

## Outcomes

| Route in the later snapshot | Full original reasons returned | Denominator |
| --- | ---: | ---: |
| Read the opening slice of the selected file | 17 | 96 |
| Ask for a file lookup using the historical tool wrapper | 87 | 96 |
| Run the default file lookup directly | 94 | 96 |
| Run the native file lookup with all rows | 96 | 96 |
| Read the first line of the current matching passage in a fresh session | 95 | 95 |
| Repeat that same read in the same session | 0 | 95 |
| Explicitly look up the current line after those reads | 95 | 95 |
| Read the original line number in a fresh session after the passage moved | 0 | 31 |

Each route checks for the complete reason after whitespace normalization. Each initial file read returns at most 32 lines and shortens long slices. In a separate sequence, an opening read followed by a current-line read surfaced all 95 reasons across the two calls. Seventeen were already in the opening result. The second read supplied the other 78. No other complete historical reason accompanied a current-line hook. Its median payload was 657 characters.

One file contained twelve selections. Its opening slice produced a count and guidance to narrow the read, with zero full reasons. The wrapper limits m3m output to 3,600 characters. It retained five complete reasons from the broad lookup here. The native default returned ten, as specified in the local CLI help. With `--max-rows all` it returned twelve. That unrestricted command was available to the evaluator alone. The twelve precise reads each returned the requested reason. I ran the probe twice with fresh stores. All measurements in common were identical.

## Consequences for evaluation

Treat the first useful delivery as an event. Charging a second miss for the same read would penalize suppression of repeated context in these sessions. Track actionable text, simple counts, warnings and truncated tool output separately. Vary how easy it is to find a current location and how many records genuinely compete on that location. These histories test multiple records per file with different passages. They provide limited evidence about ranking contradictory claims on one selection.

The [record-level observations](../results/reach.json) include the density, movement and channels, without the private source or reasons. Reproduce with `.venv/bin/python -m memory_lab.reach ../m3m`. The command builds a new isolated store, so it leaves both the local project notes and the product workspace untouched.
