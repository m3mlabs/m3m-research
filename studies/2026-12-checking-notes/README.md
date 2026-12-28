# Checking notes, December 2026

**Question.** An agent writes a note about a codebase, and a second agent checks it. What does the second agent find?

**Answer.** It changed about one note in four. Few of the mistakes were misreadings. Most often, the note had missed another place, case or exception. The blog post [What the agent didn't read](https://m3mlabs.com/blog/what-the-agent-didnt-read) explains the results.

**Limits.** A correction is the second agent's judgment, and we did not verify all of them. We used one project and one family of models. We do not know whether checked notes lead to better work later. [More limits](#limits) are below.

## Check the post

```sh
python3 post.py
```

The script recomputes the post's main numbers from the files in `data/`. It needs Python 3.12 and nothing else. It does not run any model again, and it does not cover [every number](#what-this-folder-cannot-show).

## How it worked

1. In nine runs, agents wrote notes about [Documenso](https://github.com/documenso/documenso) 2.17.0, an open-source project for signing documents. Each note explains something that a future change could break, and cites the passages it rests on.
2. A different agent read each note, the code and the project's history. It confirmed the note, corrected it or dropped it.
3. From the saved sessions, we took the wording that the second agent saw and what it did with the note.
4. More agents sorted the corrections by what each one fixed. Two agents sorted each correction separately, following [the same rules](method/sorting.md) and without knowing what we expected.
5. We listed the corrections that changed a number of places, such as "both pages", under [a written rule](method/counting.md). Another agent applied the rule without seeing our list.

The runs used different versions of our instructions for writing and checking notes. A later version became part of [m3m](https://github.com/m3mlabs/m3m).

## Data

| File | One row for each | Fields |
| --- | --- | --- |
| [`data/notes.csv`](data/notes.csv) | note, 1,471 in all | the run, what the second agent did, both models, and whether the note says "only", "every" or "never". The last two fields are blank for a note that was never checked. |
| [`data/corrections.jsonl`](data/corrections.jsonl) | correction that changed the words, 280 in all | the note before and after, the passages it cited before, and the `first` and `second` sorting |
| [`data/places.jsonl`](data/places.jsonl) | correction that changed a number of places, 26 in all | the old and new number, what is counted (left out where the text is withheld), and whether we had listed it too. The post uses the 25 that both lists hold. |

`run` and `id` together name a note in all three files. In `notes.csv`, `lines changed` means that the second agent corrected only which lines the note cites. The files hold 285 notes marked `corrected`. Five of those had the same words before and after, so `corrections.jsonl` leaves them out.

**The text of 108 corrections is withheld.** One names a person. The others touch on security or paid plans, or cite the same lines as a note that does, and nobody has verified what they say. Their rows are still here, so the totals match. The text of the notes that were not corrected is not here either.

Apart from the two examples in the post, the notes whose text is here are unverified too. Do not take one as a fact about Documenso without checking it.

## Limits

- A checker that goes looking for missing places may find more of them than of other mistakes.
- Claude Opus wrote nearly all of the notes. Claude Sonnet did 1,050 of the 1,190 checks, and Opus did the rest. Agents from one family may share their blind spots.
- Several runs covered the same code from the start, and three continued an earlier run. So some notes in different runs say much the same.
- The runs used different instructions, and the share of notes that changed ranged from 14% to 43%.
- 281 notes were never checked, mostly because a run reached its spending limit. We also left out 58 notes that replaced an earlier one, and about 80 whose first wording we could not recover. Those two groups are not in the files.
- We make m3m, and AI agents wrote, checked, sorted and graded the notes under our direction.

## What this folder cannot show

These numbers in the post come from sessions or records that we have not published:

- **The blind check of confirmed notes.** Fresh agents read four samples and found 97 of 105 notes fully true, 8 partly true and none false. By sample: 29 of 30, 27 of 30, 26 of 30 and 15 of 15. One sample comes from a run that is not among the nine.
- **The 12 planted false statements.** The checker passed none. It called 11 partly right and one wrong. They were planted in notes about our own project.
- **Our own log.** The post's numbers about how notes change over repeated reviews, and the story of the setup script, come from m3m's private log. So do the 20 confirmed notes of our own that we graded blind: 13 were fully true and 7 partly true.

The raw sessions and the code that started the runs are not included.
