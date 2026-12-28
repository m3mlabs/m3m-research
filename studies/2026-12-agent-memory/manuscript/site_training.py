"""Chronological placement reanalysis. The only feedback is a measured lookup."""

from .layout import DIM, HEAVY, INK, LIGHT, MONO, SANS, TEAL, TW, L, data, rows


def design(b):
    b.page("past-fit", "Appendix   /   Learning a location", "Which choices can teach a writer?")
    b.lead(
        "Suppose a team knows which decisions mattered after every integration. It can also replay a lookup at every location the writer considered. How much feedback would this give a model that selects one location?"
    )
    task = data("site-transfer")
    report = task["training"]["other_preserve"]
    assert (task["cases"], report["opportunities"], task["sensitive"]) == (347, 145, 90)
    assert data("site-results")["preserve"]["full"]["every_site"]["n"] == 50
    b.para(
        "Among the 347 earlier decisions worth preserving for a particular later assignment, 50 came back at every location. On 152 pairs no choice worked. Only 145 pairs let us prefer one option to another. Some reflect the same earlier release."
    )
    at = b.y
    b.rect(L, at, TW, 88, LIGHT)
    b.text(L + 12, at + 17, "347 PRESERVATION PAIRS", HEAVY, 8.7, TEAL, track=0.6)
    x = L + 12
    for n, label, c in [(152, "No site", DIM), (145, "Some sites", TEAL), (50, "All sites", INK)]:
        w = (TW - 24) * n / 347
        b.rect(x, at + 27, w - 1.7, 12, c)
        b.text(x + 1, at + 57, label, SANS, 9.7, c, limit=w - 3)
        b.text(x + 1, at + 75, str(n), MONO, 11, c, limit=w - 3)
        x += w
    b.space(99)
    b.para(
        "Only 90 of 867 releases with candidate locations supplied a preference. The 145 comparisons involved 103 later assignments across 28 owners. Seventy-three concern a decision outside the first five discussion hits. All these comparisons assume a reviewer with access to the later solution."
    )
    b.head("Replaying the decision in date order")
    b.para(
        "We selected one site at integration for each release with a menu and kept it for every later visit. Each training example became eligible only after integration of the later repair. The main fit excluded all projects under the target GitHub owner. A typical release had 80 prior comparisons from 14 other owners, using the median of each count."
    )
    assert report["n"]["median"] == 80 and report["contributors"]["median"] == 14
    assert report["no_feedback"] == 49 and report["multiple_without_feedback"] == 30
    b.para(
        "The model ranked the options by source order, span length, path depth, number of candidates on that path, frequency and recency of earlier work there, and two Qwen4 scores. These were the digit score following SAVE and the average conditional probability across rotations. Each feature ranked a site against its own alternatives."
    )
    b.para(
        "For each usable pair we took half the difference between the mean features of returning and missing locations. We fit a target of one on these differences by least squares, with a penalty of four times the squared length of the coefficients. Ties favored the earliest site in source order. This default applied to all 49 releases without training data, including 30 with a choice."
    )
    b.note(
        "We fixed the ranking rules after examining the earlier scores and before fitting. The simulation excludes future feedback by date. It cannot remove any previous exposure of the language model or the investigators. There was no update to Qwen4."
    )


def transfer(b):
    b.page(
        "transfer-fit", "Appendix   /   Learning a location", "The learned choice lost nine matches"
    )
    info = data("site-transfer")
    policy = info["policies"]
    b.lead(
        "Training on decisions worth preserving produced ten matches that Qwen4 missed. It lost 19. With the first five discussion results also available, coverage changed from 164 of 212 assignments to 163."
    )
    table = []
    keys = [
        ("Qwen4", "plain"),
        ("Rotations", "plain_mean"),
        ("First site", "first"),
        ("Longest", "widest"),
        ("Prior work", "prior"),
        ("Uniform", "uniform"),
    ]
    for scope, name in [("other", "Outside"), ("any", "All")]:
        for label, key in [
            ("lookup", "all"),
            ("preserve", "preserve"),
            ("extra", "additional"),
            ("paths", "paths"),
        ]:
            keys.append((name + " · " + label, scope + "_" + key))
    for label, k in keys:
        d = policy[k]
        assert d["unrated"] == 0
        table.append(
            [
                label,
                *[
                    round(d[t])
                    for t in (
                        "returns",
                        "revise",
                        "preserve",
                        "wins",
                        "losses",
                        "plus_pairs",
                        "plus_jobs",
                    )
                ],
            ]
        )
    assert table[0][1:] == [522, 34, 119, 0, 0, 55, 33] and table[7][1:] == [
        507,
        30,
        110,
        10,
        19,
        49,
        32,
    ]
    b.grid(
        ["Rule", "All", "Revise", "Keep", "Won", "Lost", "Extra", "Jobs"],
        table,
        [128, 48, 59, 53, 45, 45, 51, 53],
        dy=17.8,
        highlight=(0, 7),
    )
    b.caption(
        "One pointer per earlier release with a menu.",
        "All counts returned pairs. Revise and Keep concern changing and continuing decisions. Won and Lost compare Keep with Qwen4. Extra counts Keep matches outside search. Jobs counts newly covered assignments beyond the 131 covered by search. Uniform gives rounded expectations.",
    )
    b.para(
        "Outside excludes the target owner from training. All includes earlier work by that owner. Lookup learns from all 683 informative pairs. Preserve uses 145. Extra uses the 73 missed by search. Paths learns from the same 145 without either Qwen4 score. No rule returned an unassessed pair."
    )
    s = policy["other_preserve"]
    assert (s["changed"], s["changed_sensitive"]) == (254, 37)
    g = s["project"]
    assert (g["better"], g["worse"], g["projects"]) == (3, 8, 35)
    b.para(
        "The main ranking changed 254 choices, including 37 of the 90 where placement could affect a continuing decision. Three projects gained, eight lost and 24 tied. The difference averaged −1.1 points with equal project weights. With one project omitted from scoring it ranged from −3.9 to −1.5 points."
    )
    refits = rows("site-refits")
    assert [r["drop"] for r in refits if int(r["delta"]) > 0] == ["s-knibbs"]
    b.para(
        "Removing one owner from both fitting and scoring changed the range to −3.0 to +1.5 points. The ranking reversed only when we removed the owner of Dataclasses JSON Schema, which contributed 84 of 347 pairs."
    )
    b.note(
        "The worker must still request the right region, interpret the evidence and implement the change. See site-transfer.json for the complete results."
    )
