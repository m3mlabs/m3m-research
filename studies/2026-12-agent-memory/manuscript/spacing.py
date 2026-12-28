"""What a perfect location choice could and could not achieve at registration."""

from collections import Counter

from review.site_frame import frame_for, oracle

from .layout import DIM, HEAVY, INK, LINE, MONO, SANS, TEAL, TW, WHITE, L, link


def split(b, counts):
    left = L + 127
    width = TW - 127
    n = sum(counts)
    b.space(4)
    b.text(L, b.y + 12, f"{n} pairs", SANS, 9.7, DIM)
    b.text(L, b.y + 27, "Which locations worked?", HEAVY, 9.3, INK)
    for name, count, color, fg in zip(
        ("Every", "Some", "None"),
        counts,
        (INK, TEAL, LINE),
        (WHITE, WHITE, INK),
        strict=True,
    ):
        w = width * count / n
        b.rect(left, b.y, w - 1, 36, color)
        b.text(left + w / 2, b.y + 13, name, HEAVY, 8.5, fg, "middle", limit=w - 2)
        b.text(left + w / 2, b.y + 28, count, MONO, 11, fg, "middle")
        left += w
    b.space(43)


def grid(b):
    b.page("possibilities", "Appendix   /   Placement", "How much can location change?")
    b.lead(
        "For 145 of 347 earlier decisions worth preserving, the location chosen by the writer determined whether a lookup returned the link. For 152, no location on the menu worked."
    )
    cases, totals = frame_for()
    assert totals["linked"] == 3200 and totals["retried"] == 336
    assert totals["first_reg_mismatch"] == totals["first_discrepancies"] == 0
    b.para(
        "We tried a separate pointer at each of 3,248 offered locations. Of these 3,200 registered, including 288 after adjusting the endpoints. We repeated all 1,419 line lookups at 952 openings. For the first location in file order, each registration and return agreed with the separately constructed store."
    )
    keep = [r for r in cases if r["decision"] == "preserve"]
    change = [r for r in cases if r["decision"] == "revise"]
    assert all(r["regional"] == int(bool(r["hits"])) and r["size"] for r in keep + change)

    def location(r):
        return 0 if len(r["hits"]) == r["size"] else 1 if r["hits"] else 2

    counts = Counter((location(r), r["search"]) for r in keep)
    parts = [sum(counts[i, j] for j in (0, 1)) for i in range(3)]
    assert parts == [50, 145, 152] and sum(bool(r["hits"]) and r["size"] == 1 for r in keep) == 27
    split(b, parts)
    b.caption(
        "Earlier release and later job pairs.",
        "A return means that asking m3m about any of the scripted regions brought back a pointer to the earlier release. Among the 50 pairs where every location worked, 27 had only one to choose from.",
    )
    b.head("Did discussion search fill the gap?")
    assert counts[2, 1] == 74 and counts[2, 0] == 78
    b.grid(
        ["Search for the earlier release", "Every site", "Some sites", "No site", "Total"],
        [
            [label, *[counts[i, j] for i in range(3)], sum(counts[i, j] for i in range(3))]
            for j, label in ((1, "In the top five"), (0, "Outside the top five"))
        ],
        [193, 77, 79, 71, 62],
        highlight=(1,),
        dy=23,
    )
    b.caption(
        "Overlap.",
        "The earlier release surfaced in 74 cases through search alone and 96 through a location alone. Neither route returned it in 78. A matching release could still leave the reader to infer the rule.",
    )
    b.head("Can the writer choose once for all future jobs?")
    assert oracle(keep) == 193 and oracle(change) == 52
    assert sum(r["first"] for r in keep) == 113
    b.para(
        "With hindsight, one fixed site per release could reach 193 pairs. Choosing anew at every visit could reach 195. The first site reached 113. For the 64 decisions to revisit, the same three counts were 52, 52 and 28. The hindsight maximum ignores false leads and reaches beyond what any writer could know."
    )
    rev = "fafde1d677361521b4b55a23dd0dbca7f75e3219"
    url = f"https://github.com/argoproj/argo-workflows/blob/{rev}/workflow/creator/creator.go#L"
    b.para(
        f"In Argo the menu included an {link(url + '6', 'import')} and the {link(url + '22', 'line trimming hyphens')}. Only the second location reached the later label change. The issue search independently ranked that release first."
    )
    b.head("How much else came back?")
    returned = [q for q in cases if q["hits"]]
    assert len(returned) == 928 and all(q["reviewed"] for q in returned)
    b.para(
        "Across 19,398 possible pairs the union of locations reached 928. Of these, 195 concerned preservation and 52 revision. The remaining 681 were in the earlier assessment without either judgment. The union found no pairs outside that assessment."
    )
    b.note(
        "This exercise uses explicit lookup, with hindsight about where the later edit would be. It does not establish automatic display, successful writing or repair. The earlier assessment itself favored pairs discoverable by file or link."
    )
