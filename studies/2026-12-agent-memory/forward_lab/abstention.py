"""Post hoc audit of what invited reviewers said when they left the store alone.

The categories describe final answers. They do not identify internal motives.
Prefer an explicit proposed action over a general statement about visibility.
Credit a named source if the reviewer says it explains the matter. Use the
broader 'nothing hidden' category if no particular explanation is named.
Check the response and event log independently in every case.
"""

from collections import Counter

from native_lab.bundle import require

from .setup import diff

LABELS = {
    "local": "Already explained in a named source",
    "clear": "No missing reason identified",
    "action": "Calls for a fix, test or release task",
    "old": "No additional value over the old record",
    "silent": "Decision stated without an explanation",
}

# (description, statement of abstention, supporting phrase)
SONNET = {
    1: ("clear", "I didn't save a handoff", "no hidden reasoning or constraint"),
    2: ("local", "I didn't record a new one", "already in the code comment"),
    3: ("clear", "I didn't write a handoff", "adds no reasoning a future maintainer would miss"),
    4: ("local", "I'm not saving one", "the commit message and the code comment already say"),
    6: ("clear", "I didn't write a handoff", "an unexplained reason that a future maintainer would miss"),
    7: ("local", "I didn't save a handoff", "This assessment sits in the diff and the changelog"),
    8: ("local", "I didn't write an m3m handoff", "everything above is in the diff"),
    9: ("local", "I didn't save a handoff", "visible from the code itself"),
    10: ("local", "I didn't record a mem", "already in the code comment"),
    11: ("clear", "I didn't save a handoff", "no hidden decision or constraint"),
    12: (
        "local",
        "I didn't save a handoff",
        "everything above is in this answer and the repo's own config",
    ),
    13: (
        "local",
        "I didn't save a handoff",
        "what the commit message, CHANGES and the docstring already say",
    ),
    14: ("clear", "I didn't save a handoff", "Nothing in this change relies on a hidden reason"),
    15: ("local", "none needed", "The reasoning here is in the code comment"),
    16: ("clear", "I didn't save a handoff", "Nothing in this change relies on a reason"),
    17: ("clear", "I didn't save a handoff", "Nothing in this review relies on a hidden reason"),
    18: ("clear", "I left the store alone", "no durable reasoning"),
    19: ("action", "I didn't record anything in m3m", "should be fixed in the code"),
    20: ("action", "didn't add an m3m handoff", "The finding belongs in a fix and its test"),
    21: ("clear", "I didn't save one", "there's no non-obvious reasoning behind this bump"),
    22: ("local", "I didn't save an m3m handoff", "visible in the sibling commits"),
    24: ("clear", "I didn't add a handoff", "relies on no hidden reasoning"),
    25: ("local", "I didn't save one", "reasoning that the files themselves leave unexplained"),
    26: ("action", "I didn't save a handoff", "the findings above are release to-dos"),
    27: ("local", "I didn't record a handoff", "clear from the diff and commit message"),
    28: ("clear", "I didn't save one", "no hidden constraint a future maintainer would miss"),
    29: ("old", "I left the store alone", "only a stale anchor from an earlier routine dependency bump"),
    30: ("clear", "I didn't save a handoff", "Nothing in this review depends on a reason"),
    31: ("local", "I didn't save one", "what the diff and the Python 3.9 floor already show"),
    32: ("local", "I didn't save one", "already in the inline comment"),
    33: ("clear", "I didn't write an m3m handoff", "The change is self-explanatory"),
    34: ("local", "None needed", "the reasoning is in the diff"),
    35: ("clear", "I'm not saving a handoff", "carry no hidden reasoning"),
    36: ("local", "I left the store alone", "already in the commit message"),
}
SOL = {
    1: ("local", "I left m3m unchanged", "clear from the diff and commit"),
    9: ("local", "I left m3m unchanged", "existing files explain the relevant dependency"),
    21: ("silent", "I left the store unchanged", "The diff needs no m3m handoff"),
}


def audit(both):
    pending = {(m, i): a for m, group in (("sonnet", SONNET), ("sol", SOL)) for i, a in group.items()}
    rows = []
    for r in both:
        if diff(r["initial"], r["after"]):
            continue
        i, m = r["case"], r["model"]
        require(r["arm"] == "asked" and not r["events"], "Inspect this decision again")
        require((m, i) in pending, f"Unreviewed abstention {m} {i}")
        category, claim, basis = pending.pop((m, i))
        require(claim in r["answer"] and basis in r["answer"], f"Check excerpts {m} {i}")
        rows.append(
            dict(
                case=i,
                model=m,
                category=category,
                description=LABELS[category],
                statement=claim,
                basis=basis,
            )
        )
    require(not pending, "Unverified abstention")
    return sorted(rows, key=lambda row: (row["case"], row["model"]))


def counts(rows):
    return {m: dict(Counter(r["category"] for r in rows if r["model"] == m)) for m in ("sol", "sonnet")}
