"""Read reach with every accumulated release, per assignment and per release."""

from .layout import data


def growth(b):
    b.page("growth", "Appendix   /   Accumulation", "What happens as the store fills up?")
    b.lead(
        "Over 952 assignments, 898 releases could have left a note for a later worker. When we linked up to eight locations per release, the hook returned 118 distinct notes at least once. Looking up the entire file exposed 507."
    )
    b.para(
        "We replayed the 1,000-job calendar in 51 projects. At integration we recorded a commit identifier and a suggestion to check its tests. Each later job inherited the eligible records without upkeep."
    )
    v = data("accumulation-results")
    a, z = v["first"], v["wider"]
    assert [q["retention"]["read"]["first"]["n"] for q in [a, z]] == [66, 118]
    assert z["retention"]["full"]["first"]["n"] == 507
    assert z["cases"]["total"]["probes"] == 1419
    b.para(
        "We compared the first production hunk with up to eight, retrying refusals once. With hindsight we placed 1,419 reads around the first edit in each of up to three pre-opening files. We kept the 53 jobs with no earlier writer and the 23 with no usable read."
    )
    assert z["cases"]["n"] - z["cases"]["any"]["probes"] == 23
    b.head("What one earlier release could yield")
    items = []
    for q, name in [(a, "First hunk"), (z, "Up to eight")]:
        r = q["retention"]
        items.append(
            [name, r["n"], r["saved"], f"{r['spans']:,}"]
            + [r[k]["first"]["n"] for k in ("read", "lookup", "full")]
            + [f"{r['read']['first']['median']:.0f} d"]
        )
    b.grid(
        ["Locations", "Eligible", "Stored", "Spans", "Read", "Lookup", "File", "Delay"],
        items,
        [110, 55, 54, 55, 47, 58, 46, 57],
        highlight=(1,),
    )
    b.caption(
        "Distinct releases.",
        "Read counts automatic delivery. Lookup uses the same region explicitly. File asks for the whole file. Delay is the median time to the first automatic return among releases that resurfaced. Later releases have shorter follow-up.",
    )
    b.head("What a later assignment received")
    cells = []
    for key, title in [
        ("empty", "No prior job"),
        ("1-9", "1 to 9"),
        ("10-29", "10 to 29"),
        ("30-59", "30 to 59"),
        ("60+", "60 or more"),
    ]:
        g = z["groups"][key]
        cells.append(
            [
                title,
                g["n"],
                g["any"]["read"],
                g["any"]["lookup"],
                g["any"]["unsettled"],
                g["total"]["read"],
                f"{g['chars']['p95']:,}",
            ]
        )
    b.grid(
        ["Earlier jobs", "Jobs", "Read", "Lookup", "Unsettled", "Returns", "Chars, p95"],
        cells,
        [108, 52, 52, 61, 72, 63, 74],
        dy=19,
    )
    b.caption(
        "Up to eight locations.",
        "Read and lookup count jobs with at least one return. Unsettled counts jobs where at least one passage had moved or could not be located. Returns sums distinct earlier records per job. Characters include read warnings. In each row 95% of jobs received at most the indicated number.",
    )
    b.para(
        "A moved passage can still match the original text. With wider links, 783 of the 785 jobs with unsettled locations had at least one passage we could not locate. Across all jobs the larger set of links raised the 95th percentile of text added on reads from 333 to 1,262 characters. Warnings alone take space."
    )
    b.note(
        "The pre-opening and integration-parent source had to match. One Java checkout expanded two Git version tags. Contracting just those tags reproduced the archived bytes. This job had no earlier writer."
    )


def marked(b):
    b.page("marked", "Appendix   /   Accumulation", "When the routes disagree")
    b.lead(
        "Search and explicit regional lookup each reached 72 of 119 marked pairs. They missed different cases. Combining them reached 98. Automatic returns added 13 to the 72 found by discussion search."
    )
    b.para(
        "A pair connects a particular earlier release with a later assignment. We marked it when the later edit replaced a surviving line at least seven days old or when the issue or its pre-opening discussion referred to that earlier work. Six pairs meet both criteria. These 119 pairs involve 90 jobs."
    )
    v = data("accumulation-results")
    z = v["wider"]["exposures"]
    items = []
    for k, label in [
        ("line", "Replaced line"),
        ("ref", "Prior citation"),
        ("target", "Either condition"),
        ("all", "All exposures"),
    ]:
        q = z[k]
        r = [q[j] for j in ("n", "search", "read", "read_only", "lookup", "lookup_only", "full")]
        items.append([label] + [f"{n:,}" for n in r])
    b.grid(
        ["Relationship", "Pairs", "Search", "Read", "Extra", "Lookup", "Extra", "File"],
        items,
        [109, 56, 56, 46, 47, 60, 48, 60],
        highlight=(2,),
    )
    b.caption(
        "Wide links.",
        "Search uses the top five earlier discussion matches, including candidates outside the calendar. Each Extra column counts the additional pairs from the immediately preceding route beyond search. File is an explicit whole-file lookup. One release can recur on many jobs.",
    )
    b.head("Narrow and wide links on the same work")
    t = []
    for k, label in [
        ("target_read", "Automatic return"),
        ("target_lookup", "Regional lookup"),
        ("target_full", "Whole file"),
    ]:
        d = v["paired"][k]
        t.append([label, d["both"], d["losses"], d["gains"], d["neither"]])
    b.grid(["Marked pairs", "Both", "First only", "Wide only", "Neither"], t, [157, 61, 87, 90, 87])
    b.caption(
        "The same 119 pairs.",
        "Earlier positions were linked before the later assignment. The wider rule gained 21 automatic returns and lost two on this subset. Every marked release was recorded under both policies.",
    )
    assert z["target"]["n"] == 119 and z["target"]["jobs"] == 90
    assert z["target"]["lookup_only"] == 26 and z["target"]["read_only"] == 13
    b.head("What about the other returns?")
    b.para(
        "The wider policy returned 158 pairs during localized reads. Of these, 112 had neither mark. A shared design can span different lines and files, so we examined these connections too. Conversely, a citation might refer to the source of a regression, where the earlier advice now needs a qualification."
    )
    b.para(
        "Across the projects, the 19,398 opportunities for exposure share both writers and readers. These counts measure how often an earlier release becomes visible under these access patterns. We turn to the paired coding experiments to ask whether making that evidence available changed an implementation."
    )
