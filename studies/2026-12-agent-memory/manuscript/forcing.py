"""Placement and opportunity prediction at integration. This is a model probe, not a rollout."""

from .layout import data, pct


def placement(b):
    model = data("site-opportunity")
    summary = data("site-results")
    pool = model["multiple"]
    assert model["all"]["menus"] == 867 and pool["menus"] == 609
    b.page("placement", "Appendix   /   Placement", "Which location would Qwen4 choose?")
    b.lead(
        "The original writer saved just nine times. To isolate location choice, we started a save command ourselves and used the number the model preferred. We tried this on all 867 menus, including the ones it had skipped."
    )
    b.para(
        "We verified the original prompts, masked five notification links and scored the next digit after SAVE or SAVE Site. We kept the first displayed option in a tie. A separate calculation averaged probabilities over every cyclic rotation of the menu. All 24 checks using fresh computation reproduced the scores."
    )
    b.head("From a location to an earlier decision")
    a = summary["preserve"]
    c = summary["revise"]
    fields = [
        ("First in path order", "pick_first"),
        ("First on the menu", "pick_display"),
        ("Longest span", "pick_widest"),
        ("Uniform draw", "uniform"),
        ("SAVE", "pick_plain"),
        ("SAVE, rotated", "pick_plain_mean"),
        ("SAVE Site", "pick_site"),
        ("SAVE Site, rotated", "pick_site_mean"),
        ("One link in a new store", "deployed"),
        ("Multiple links", "regional"),
    ]

    def n(r, key, group="full", what="n"):
        x = r[group][key][what]
        return f"{x:.1f}" if key == "uniform" else x

    b.grid(
        ["Policy", "Keep", "Jobs", "Sources", "Extra", "Revise"],
        [
            [
                name,
                n(a, k),
                n(a, k, what="jobs"),
                n(a, k, what="releases"),
                n(a, k, "missed_by_search"),
                n(c, k),
            ]
            for name, k in fields
        ],
        [159, 59, 54, 74, 64, 72],
        dy=18,
        highlight=(4, 8),
    )
    b.caption(
        "Line lookup across later edits.",
        "Keep counts pairs worth preserving out of 347, Jobs their distinct readers and Sources their earlier releases. Extra counts Keep pairs beyond the first five discussion hits. Revise counts pairs to revisit out of 64. The uniform row gives expectations.",
    )
    b.head("How much did the order matter?")
    b.para(
        f"Of 609 menus with multiple options, SAVE selected the first in {pool['plain_first']}, the last in {pool['plain_last']} and the same site on every rotation in {pool['plain_same']}. In {pool['plain_tie']} there was a tie. The two spellings selected the same site in {pool['both_words']}. The median probability assigned to any valid digit after SAVE was {pct(pool['plain_mass']['median'])}."
    )
    assert not summary["checks"]["grid_deployed_gaps"]
    total = summary["total"]["full"]
    b.para(
        f"We registered {summary['checks']['selected_stored']} chosen sites separately. Regional results matched the grid. Reads hit {n(a, 'hook')} Keep pairs in {total['hook']['n']} leads, line lookup {n(a, 'deployed')} in {total['deployed']['n']} and file lookup {n(a, 'file')} in {total['file']['n']:,}. Discussion search and line lookup together reached {a['combined']['deployed']['n']}."
    )
    delta = a["project_comparison"]["uniform"]
    lo, hi = delta["omitted_pp"]
    b.para(
        f"The difference from a uniform draw on Keep was {delta['equal_pp']:+.1f} points with equal project weights. Dropping one project at a time gave {lo:+.1f} to {hi:+.1f} points with equal pair weights."
    )
    b.note(
        "The scores measure conditional preference. They cannot establish whether a useful reason would be written or reach a future reader without help finding the right lines."
    )


def opportunity(b):
    d = data("site-opportunity")
    b.page("selection", "Appendix   /   Placement", "Could the writer anticipate a need?")
    a = d["5-preserve-0"]["margin"]
    assert a["n"] == 697
    b.lead(
        f"Of 697 releases with a menu and at least five visits, {a['positive']} had a decision worth preserving for one of the next five jobs. We tested whether a writer could have ranked these higher at integration."
    )
    b.para(
        "At the first token, take the model score for SAVE minus that for SKIP. Compare a positive release with a remaining one in the same project. Score one if the positive release ranks higher, half for a tie. A score of 0.5 corresponds to chance ranking. No threshold was fitted."
    )
    b.head("Five subsequent assignments")
    names = [
        ("Save preference", "margin"),
        ("Locations", "sites"),
        ("Discussion events", "events"),
        ("Input length", "length"),
        ("Earlier file matches", "prior"),
    ]

    def fmt(x):
        return f"{x:.3f}" if x is not None else "–"

    def cells(prefix, key):
        r = d[prefix][key]
        return [fmt(r["micro"]), fmt(r["macro"])]

    b.grid(
        ["Score", "Keep", "Equal", "Link", "Equal", "Given link", "Equal"],
        [
            [
                name,
                *cells("5-preserve-0", key),
                *cells("5-reviewed-0", key),
                *cells("5-preserve-1", key),
            ]
            for name, key in names
        ],
        [132, 57, 56, 51, 54, 77, 55],
        dy=21,
        highlight=(0,),
    )
    b.caption(
        "Within-project area under the ROC curve.",
        "Keep concerns preservation. Link asks if any pair entered review. Given link asks about preservation only among those with a reviewed link. Equal weights projects equally. Other columns weight all eligible comparisons equally.",
    )
    b.para(
        f"For Keep, {a['projects']} projects contributed {a['pairs']:,} comparisons. A release can appear many times. Earlier file matches count eligible releases at the writer’s own opening with at least one candidate path in common."
    )
    b.head("What if the original decision needed to change?")
    items = []
    for h in [1, 5, 10]:
        x = d[f"{h}-preserve-0"]["margin"]
        y = d[f"{h}-revise-0"]["margin"]
        items.append(
            [
                h,
                x["n"],
                x["positive"],
                fmt(x["micro"]),
                y["positive"],
                fmt(y["micro"]),
                fmt(y["macro"]),
            ]
        )
    b.grid(
        ["Visits", "Releases", "Keep", "AUC", "Revise", "AUC", "Equal"],
        items,
        [58, 83, 65, 62, 82, 65, 67],
        dy=21,
        highlight=(1,),
    )
    b.caption(
        "Count each release once per horizon.",
        "Keep and Revise count positive releases within that horizon. Each AUC uses the raw SAVE preference. Equal weights projects equally for revision.",
    )
    stats = d["all"]
    b.para(
        f"Across 867 prompts SAVE outranked SKIP {stats['save_higher']} times. Only three of those releases were among the nine valid saves in the separate generation experiment. We checked that overlap after noticing the equal counts. The median probability assigned to the two words together was {pct(stats['mass']['median'])}."
    )
    b.note(
        "A negative can mean that an earlier link never reached assessment. The calendar favors active projects and the time spanned by five visits varies. We designed this check after seeing the decisions. There was no training."
    )
