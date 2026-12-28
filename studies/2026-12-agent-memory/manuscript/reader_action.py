"""Observed tool sequences on both sides of each handoff comparison."""

from collections import Counter

from .layout import data

PANELS = (
    ("New branch", "continuity", ("Routine", "routine"), ("Named", "named")),
    ("Files travel", "merge", ("Files", "files"), ("Files + store", "both")),
)


def advice(b):
    samples = {p: data(p + "-followup") for _, p, *_ in PANELS}
    groups = []
    for label, panel, low, high in PANELS:
        for role, arm in (low, high):

            def total(part, narrow=False):
                rule = "specific" if narrow else "first"
                return Counter(samples[panel].get(f"{arm}/{rule}/{part}", {}))

            group = total("all")
            heard = total("prompted")
            strict = total("prompted", True)
            assert heard["sessions"] + total("absent")["sessions"] == group["sessions"] == 64
            assert heard["by_manual"] + heard["by_hook"] - heard["by_both"] == heard["new"]
            groups.append((role, heard, strict, group))
    b.page("followup", "Appendix   /   Display", "Who follows a lookup suggestion?")
    b.lead(
        "A count can carry useful advice. In the reader sessions we looked for the first time a hook suggested a lookup on a call naming either work file. We then followed the requests the reader made before trying to edit the exporter."
    )
    rows = []
    for role, g, strict, _ in groups:
        rows.append(
            [
                role,
                *[
                    g[k]
                    for k in (
                        "sessions",
                        "bare",
                        "lookup",
                        "lookup_ok",
                        "manual",
                        "reread",
                        "found",
                    )
                ],
            ]
        )
    b.grid(
        ["Assignment", "Told", "Bare", "Tried", "Done", "Any", "Read", "More"],
        rows,
        [107, 54, 49, 52, 58, 51, 54, 57],
        dy=21,
        highlight=(1, 3),
    )
    b.caption(
        "Sessions out of 64 in each row.",
        "Told received a suggestion. Bare means the hook gave no complete inherited record with it. Tried issued a lookup, Done got a successful return, Any requested some explicit m3m read and Read made another successful search or read naming a work file. More received a further current target. Counts overlap.",
    )
    b.head("What reached the reader afterwards?")
    rows = []
    for role, g, _, _ in groups:
        rows.append(
            [
                role,
                *[
                    g[k]
                    for k in (
                        "targets",
                        "before",
                        "new",
                        "by_manual",
                        "by_hook",
                        "by_both",
                        "clean",
                    )
                ],
            ]
        )
    b.grid(
        ["Assignment", "At risk", "First", "More", "Direct", "Hook", "Both", "Final"],
        rows,
        [107, 61, 48, 51, 57, 53, 49, 56],
        dy=21,
        highlight=(1, 3),
    )
    b.caption(
        "Target decisions in sessions with a suggestion.",
        "First had arrived by that point. More came through newly issued requests, by explicit read, automatic display or both. Final counts all received before editing, including simultaneous requests. We require a full, current reason with no live contradiction. These counts exclude ordinary file contents.",
    )
    b.head("How specific was the suggestion?")
    for label, idx in [("Named", 1), ("Files + store", 3)]:
        _, g, narrow, _ = groups[idx]
        b.para(
            f"{label} had {g['sessions']} suggestions under this rule. Requiring the suggested command itself to name either file left {narrow['sessions']} sessions. Of these, {narrow['lookup']} requested a lookup and {narrow['found']} got additional evidence through some later request."
        )
    b.note(
        "The clock stops at the first attempted edit or the end of a session without one. A request already in flight cannot be a response. A lookup may fail or address another file. The decision to follow advice was the reader’s own."
    )
