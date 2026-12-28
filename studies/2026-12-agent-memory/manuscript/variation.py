"""Separate contrast at one draw from repeated changes on the same job."""

from .layout import data, diff, pct, probability

PANELS = [("Pass or fail", "resolved"), ("Pass both runs", "double"), ("Exact edit", "patch")]


def span(v):
    return " to ".join(diff(x, 2) for x in v)


def again(b):
    results = data("repeat-variation")
    r = results["resolved"]
    c = r["patterns"]
    assert sum(c.values()) == 107 and c["three_same"] == 3 and c.get("three_mixed", 0) == 0
    assert r["score"] == 22 and r["gains"] == 17 and r["losses"] == 16
    b.page("variation", "14   /   Repeated repairs", "Would the answer change anyway?")
    b.lead(
        "A different answer after adding a note might be a coincidence. Ask the same model twice with the same input and its answer can change. Our three rounds let us measure both kinds of variation."
    )
    b.para(
        "Imagine two rounds. Compare the base with the base and the note with the note. Then compare the first base with the second note and the first note with the second base. Repeat for every pair of rounds. Each side now contains six comparisons per job."
    )
    values = []
    for title, key in PANELS:
        q = results[key]
        assert q["cross_pairs"] == 642 and q["draws"] == 321
        values.append(
            [
                title,
                q["within"],
                q["across"],
                pct(q["within_rate"], 2),
                pct(q["across_rate"], 2),
                diff(q["effect"], 2),
            ]
        )
    b.grid(
        ["Difference in", "Same", "Switch", "Same, %", "Switch, %", "Gap, pp"],
        values,
        [119, 56, 63, 85, 84, 75],
        dy=22,
        highlight=(0,),
    )
    b.caption(
        "How often the answers differ.",
        "Same uses two runs of the same policy. Switch compares two different policies on the same repair. The 642 comparisons in each column share 107 jobs and 642 responses. The first two rows look at pass or fail. Exact edit checks whether the applied changes match, even when both yield the same grade.",
    )
    b.head("Does the same side win again?")
    b.para(
        f"In the 321 fresh pairs within rounds, the note won {r['gains']} times and the base won {r['losses']}. All three pairs tied in {c.get('none', 0)} jobs. The verdicts differed only once in {c.get('once', 0)} jobs."
    )
    b.para(
        "Eight jobs had two splits. The winner switched in three and stayed the same in five. In the remaining three jobs the note won every round. These three jobs alone account for 18 of the 22 excess mismatches."
    )
    b.head("Variation beyond a fresh draw")
    b.para(
        f"The difference in verdict variation was {diff(r['effect'], 2)} points (descriptive 95% interval {span(r['interval'])}). For exact edits the difference was {diff(results['patch']['effect'], 2)} points. About three quarters of edits differed in text even when we kept the prompt fixed."
    )
    b.head("One extra pass in 321 attempts")
    b.para(
        "For the same request a note can change the probability of success. If it helps on one job and hurts equally on another, the gains cancel. The extra mismatches can still be visible. The randomized order check in Appendix O suggests that some verdicts depended on the prompt. All three consistent wins came from two projects. The evidence for a benefit on the next job is much weaker."
    )
    b.note(
        "We chose this diagnostic after the new calls and the first test execution but before inspecting the repeat grades. Its sign describes repeatability. The paired pass rates give direction."
    )


def detail(b):
    results = data("repeat-variation")
    main = results["resolved"]
    b.page(
        "variation-detail", "Appendix   /   Repeated repairs", "Checking for a repeatable effect"
    )
    b.lead(
        "Subtract the base grade from the note grade in each round. With binary grades the excess mismatch rate for two rounds is exactly the product of these two differences."
    )
    b.para(
        "Two gains or two losses contribute one. Opposite outcomes contribute minus one. Any tie contributes zero. Under independent draws with constant success probabilities for each policy on one job, the expected product is the squared change in that job’s probability of passing."
    )
    b.para(
        "For text edits the analogous quantity is half the sum of squared changes in category probabilities. This is half of the paired statistic in equation 4 of Gretton and colleagues [37], using exact equality as the kernel. We kept the signed estimate even when negative."
    )
    lines = []
    for key, fn in [
        ("Rounds 1 and 2", lambda r: r["pairs"][0]),
        ("Rounds 1 and 3", lambda r: r["pairs"][1]),
        ("Rounds 2 and 3", lambda r: r["pairs"][2]),
        ("Restates a rule", lambda r: r["groups"]["restates"]["effect"]),
        ("Related idea", lambda r: r["groups"]["adjacent"]["effect"]),
        ("Equal project weight", lambda r: r["equal"]),
        ("Omission range", lambda r: [min(r["omitted"].values()), max(r["omitted"].values())]),
        ("95% interval", lambda r: r["interval"]),
    ]:
        values = [fn(results[k]) for _, k in PANELS]
        lines.append([key, *[span(z) if isinstance(z, list) else diff(z, 2) for z in values]])
    lines.append(
        ["Shuffle tail", *[probability(results[k]["random"]["probability"]) for _, k in PANELS]]
    )
    b.grid(
        ["Check", "Pass or fail", "Both runs", "Exact edit"],
        lines,
        [131, 117, 117, 117],
        size=9.2,
        dy=18.4,
        highlight=(7,),
    )
    b.caption(
        "Differences in percentage points, except for the last row.",
        "Intervals use the standard deviation of the 107 job means. Omission drops one project at a time. For the last row we swapped policy labels independently within each pair and counted values at least as far from zero in either direction. Convolving eight possible assignments per job yields the exact count.",
    )
    edit = results["patch"]
    b.para(
        f"All {edit['edits_archive'] + edit['edits_summary']} responses gave applicable edits. One test process failed at runtime. The recorded result counts as a failure. Giving its entire job the full range of possible scores yielded {span(main['bounds'])} points for the first contrast."
    )
    b.head("Two different questions")
    b.para(
        "The interval allows the jobs to vary. The shuffle holds these jobs and answers fixed. Only 1.2% of labelings gave at least this much separation. A few influential jobs can give a small shuffle tail and an interval that includes zero."
    )
    b.para(
        "Three wins give six extra mismatches. Flipping one winner gives a deficit of two. Only two of eight labelings leave all three wins on the same side."
    )
    b.note(
        "This exploratory check treats label order as a fair shuffle and assumes no effect of one draw on another. Shared services, caches, changing response policies or project dependencies could invalidate these assumptions."
    )
