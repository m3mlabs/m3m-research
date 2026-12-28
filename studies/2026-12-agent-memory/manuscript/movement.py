"""A historical intervention on the move of a recorded line."""

from .layout import data, link, rows


def sample(b):
    x = data("moves-inventory")
    pair = rows("moves-comparison")
    assert (
        len(pair),
        len({r["uid"] for r in pair}),
        len({r["uid"] for r in pair if r["observed"] == "1"}),
    ) == (768, 727, 663)
    b.page("move-population", "Appendix   /   Upkeep", "Which moves deserve an inspection?")
    b.lead(
        "A file moved. The linked sentence still looks right. Is it worth spending a review on the move so the next change can attract a warning?"
    )
    b.para(
        "We traced 15,832 destinations from 1,688 changes in 71 projects. We used first-parent diffs, 50% Git rename similarity and the same five calendar years as the first citation study. At 9,129 destinations the file bytes were identical. Inferred moves can be wrong. One project reached the limit for inexact comparisons."
    )
    table = []
    for title, k in [
        ("Edited", "edit"),
        ("Moved again", "move"),
        ("Deleted", "delete"),
        ("Other change", "other"),
        ("No later touch", "untouched"),
    ]:
        y = x["production"]
        table.append(
            [
                title,
                f"{x['all']['fate'][k]:,}",
                f"{y['fate'][k]:,}",
                f"{y['week_fate'][k]:,}" if k != "untouched" else "–",
            ]
        )
    b.grid(
        ["Next event", "All paths", "Production", "After a week"],
        table,
        [163, 96, 105, 118],
        dy=22,
        highlight=(0,),
    )
    b.caption(
        "First touch of the destination through the last available commit.",
        "Production requires a qualifying path on both sides. The last column further requires at least seven days. We cannot know what happened to untouched files later. Bulk moves count once for every destination.",
    )
    b.head("A line picked early, and a line we know will disappear")
    b.para(
        "We looked for lines unique in each file with identical bytes before and after the move. Each had a letter and at least 16 nonspace bytes, at most 300 bytes in all. We kept line endings. We used regular text files up to 512 KiB."
    )
    z = x["edit_early_week"]
    assert [z[k] for k in ("n", "exposed", "risk")] == [2688, 246, 2103]
    b.para(
        "Among 2,688 qualifying files edited at least a week later, a line chosen by hash before consulting the later content disappeared 246 times. Yet in 2,103 files we could find some qualifying line that disappeared. Choosing that line with hindsight gives the reminder many more opportunities."
    )
    b.para(
        "We selected one file per move commit and up to 32 commits per project by separate hashes in each group. A third group followed a destination deleted at least a week later. The three groups gave 768 entries and 727 unique placements. We could run 663 using the full trees."
    )
    b.note(
        "An earlier Helm example prompted this test. All groups condition on a move and a later change. A selected line represents a possible site for a record. We do not assume it deserves one."
    )


def check(b):
    d = data("moves-results")
    b.page("move-comparison", "Appendix   /   Upkeep", "What confirming a move changes")
    b.lead(
        "Acknowledging a move could both suppress a repeated warning and restore a new one. The answer depended on what happened to the selected text at the next edit."
    )
    b.para(
        "We linked one line immediately before a move and copied the confirmed store. In one copy we acknowledged the move only when m3m found the right line in the right file and the saved text still matched. We left the other copy alone. The pointer asked a reader to check the earlier revision. The text check cannot certify an engineering decision."
    )
    table = []
    for label, k in [("Early", "early"), ("Exposed", "exposed"), ("Deletion", "deletion")]:
        q = d[k]["full"]
        assert q["placed"] == q["observed"] and q["fresh"]["leave"] == 0
        for branch, title in [("leave", "Leave"), ("act", "Check")]:
            table.append(
                [
                    label,
                    title,
                    q["n"],
                    q["confirmed"] if branch == "act" else "–",
                    *[q[x][branch] for x in ("before", "lookup", "review", "fresh")],
                ]
            )
    b.grid(
        ["Line", "Move", "Cases", "Confirmed", "Pending", "Lookup", "Review", "New"],
        table,
        [74, 51, 54, 74, 65, 59, 56, 49],
        align="llrrrrrr",
        dy=22,
        highlight=(1, 3, 5),
    )
    b.caption(
        "Separate observations.",
        "Pending and direct lookup refer to the instant before the next edit. Review covers the edit itself. New means a return without an earlier pending warning. Exposed uses a line selected for its subsequent loss. Groups overlap. We count no return on a blocked checkout.",
    )
    b.head("The cost when we choose the line in advance")
    b.para(
        "In 383 early placements, we could examine 349 and confirm 249. The other 100 included 99 unresolved addresses and one changed selection. Thirty new warnings cost 8.3 successful confirmations each, in addition to the unsuccessful checks. Review gained 29 returns and lost 215. All 215 losses involved text still present after the edit."
    )
    b.para(
        "With a line picked for later loss, 217 confirmations gave 214 new warnings. Review gained 212 returns and lost three. After a whole-file deletion 48 confirmations gave 48 new warnings, including 43 returns that would otherwise have been absent."
    )
    b.note(
        "Allow one gain or loss for each unavailable comparison. The changes in new warnings are then bounded by −4 to 64 for Early, 187 to 241 for Exposed and 43 to 53 for Deletion. Equal project weighting gives observed changes of 7.1, 77.1 and 78.5 percentage points. These describe different selection rules."
    )


def cases(b):
    z = data("moves-endings")
    d = data("moves-results")
    assert z["panels"]["early"]["confirmed_unique"] == 219

    def ref(i, text):
        r = z["mismatches"][i]
        return link("https://github.com/" + r["project"] + "/commit/" + r["later"], text)

    b.page("move-cases", "Appendix   /   Upkeep", "A line can survive twice")
    b.lead(
        "Four confirmed placements gave an unexpected answer if we predicted a new warning from the disappearance of the exact line. We checked all four against the original files."
    )
    b.head("A copy in SymPy")
    b.para(
        f"Line 13 survived the move. Eleven days and 22 intervening changes later the {ref(3, 'next edit')} left matches on lines 20 and 74. A literal search could still find it. After confirmation at the move, the new ambiguity raised a warning. Leaving the move pending gave no return at review."
    )
    b.head("Three last lines in Kiota")
    b.para(
        f"We had counted line endings when looking for missing text. Two edits added a final newline, one at {ref(0, 'line 54')} and one at {ref(2, 'line 13')}. In the {ref(1, 'third case')} the old line 274 appeared on line 284 without its newline. All three strings were still present. No new warning followed confirmation."
    )
    table = []
    for label, k in [("Early", "early"), ("Exposed", "exposed"), ("Deletion", "deletion")]:
        a = d[k]["full"]
        assert a["prior_leave_among_gains"] == a["fresh"]["act"]
        table.append(
            [
                label,
                a["fresh"]["act"],
                a["fresh_with_visibility_gain"],
                a["lookup_leave_among_gains"],
                a["scan_leave_among_gains"],
                a["older_blame_among_gains"],
            ]
        )
    b.grid(
        ["Placement", "New", "Newly seen", "Lookup", "Full scan", "Attribution"],
        table,
        [97, 51, 90, 71, 78, 95],
        dy=22,
        highlight=(0,),
    )
    b.caption(
        "Among new warnings after confirmation.",
        "Newly seen counts a change in whether review showed the record at all. Lookup asks about the moved line before the edit with the original store. Full scan checks the original store after the edit. Attribution asks whether the parent’s blame could reach back before the move.",
    )
    b.head("What a quiet review meant")
    b.para(
        "A reviewer checking every pending record after the next edit could already find every one of these leads in the untouched store. Git file history reached the move in all cases. The extra service was timing. Confirmation made a new review distinguish a moved but stable line from one that later needed attention."
    )
    b.para(
        "In the early group, all 29 confirmed lines whose text disappeared produced new warnings. None of the 219 confirmed lines with one surviving copy did. This distinction concerns text. Whether the warning would have prevented an error is a different question."
    )
    b.note(
        "The mismatches come from moves-endings.json. We did not change eligibility or any original score after inspecting them."
    )
