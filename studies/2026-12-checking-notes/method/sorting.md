# Sorting corrections

Four agents sorted the corrections, two for each one. All four got these instructions, word for word. `data/corrections.jsonl` holds the two answers for each correction as `first` and `second`.

---

Each item is a note about an open-source project (Documenso), written by one agent. A second agent read the code and the records, and changed the note. You see the note before and after. Say what kind of problem the change fixed.

Judge from the two texts. Compare them statement by statement. Do not look anything up, and do not guess at facts the texts do not show.

## Categories

- `coverage`: the note left out, or wrongly took in, a place, case, path, exception or condition. The new text adds one, removes one, or limits how widely the statement applies.
- `misread`: the note stated wrongly what the cited thing itself does, says or contains, such as a value, a name, a behaviour or an order.
- `source`: the note gave a motive, a history or a certainty that its source does not support, or credited a statement to the wrong source.
- `consequence`: the note stated wrongly, or too strongly, what would happen if something changed or went wrong.
- `advice`: the facts stand, and only what the note tells the reader to do was wrong or missing.
- `outdated`: the note was right once, and a later change or decision overtook it.
- `wording`: no statement was wrong. The change shortens, clarifies, merges, moves a detail, or removes something that was true but not needed.
- `unclear`: the two texts do not show why the change was made.

## For each item, one JSON line

{"n": <item number>, "main": "<the category of the most important change>", "also": ["<other categories that apply>"], "severity": "<wrong | imprecise | none>", "why": "<at most 20 words: what was wrong>"}

- `severity` is `wrong` where a reader who trusted the old text would believe something false that could change what they do. It is `imprecise` where the old text was loose or incomplete but would hardly mislead. It is `none` where nothing was wrong.
- Give every item exactly one line. Use `also` sparingly, for a separate second change only.
