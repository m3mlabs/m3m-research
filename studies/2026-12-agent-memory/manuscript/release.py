"""Post hoc release scenario, kept separate from the fixed primary outcomes."""

from .layout import DIM, HEAVY, INK, LINE, MONO, SANS, TEAL, WARM, L, R, data


def bars(b, counts):
    x0, x1 = L + 105, R - 150
    y = b.y + 3
    b.line(L, y, R, y, INK)
    b.text(L + 4, y + 16, "Evidence", HEAVY, 8.5, DIM)
    b.text(x0, y + 16, "Each block represents one job", SANS, 8.3, DIM)
    cols = [("good", "Right", TEAL), ("blocked", "Stopped", DIM), ("wrong", "Wrong", WARM)]
    for i, (k, label, tint) in enumerate(cols):
        b.text(R - 4 - (2 - i) * 46, y + 16, label, HEAVY, 8.5, tint, "right")
    y += 24
    for arm, name in (("archive", "Archive"), ("old", "With July"), ("current", "With October")):
        b.line(L, y, R, y, LINE)
        q = counts[arm]
        assert sum(q[k] for k, _, _ in cols) == 32
        b.text(L + 4, y + 18, name, SANS, 9.8, INK)
        dx = (x1 - x0) / 32
        j = 0
        for i, (key, _, color) in enumerate(cols):
            b.text(R - 4 - (2 - i) * 46, y + 18, q[key], MONO, 10, color, "right")
            for _ in range(q[key]):
                b.rect(x0 + j * dx, y + 9, dx - 1.2, 11, color if key != "blocked" else "#9BAEB3")
                j += 1
        y += 29
    b.line(L, y, R, y, INK)
    b.y = y + 4


def release(b):
    b.page("release", "08   /   Release checks", "What would the tests let through?")
    b.lead(
        "An unfinished adapter stops a release. An adapter that emits a plausible label in an obsolete format can pass its repository tests. Measuring successful jobs alone gives both outcomes the same score."
    )
    b.para(
        "After seeing the incorrect choices, we restored the original test tree in each of the 480 submissions. We ran its two tests twice in separate processes. Every repeat agreed. Both alternatives passed in all eight calibration domains. A separate hidden check of values distinguished them."
    )
    root = data("release-results")
    counts = root["public_none_1"]["triples"]["counts"]
    assert [counts[k]["wrong"] for k in ("archive", "old", "current")] == [5, 29, 4]
    bars(b, counts)
    b.caption(
        "Table 3.",
        "The same 32 expiry histories in all three rows. Right means the original tests accepted a completely correct implementation. Wrong means the tests accepted a program that failed the hidden requirements. A test failure stops the job. Sorting each row by outcome changes the order of jobs.",
    )
    b.head("The hidden cost of the old record")
    b.para(
        "July turned 24 blocked jobs into accepted errors. None moved the other way. That is an increase of 75 points in the chance of a wrong acceptance, with a descriptive 95% paired interval of 59.1 to 90.9 points. Leaving out one domain at a time gave 71.4 to 78.6. A second screen that checked output types on all eight hidden inputs changed no decision."
    )
    b.para(
        "Refreshing the record removed 25 of the 29 accepted errors and added none. The four that remained were placeholders in sessions without an observed receipt of the current rules. In the 64 triples with full retention all 192 programs passed both the original and hidden checks."
    )
    b.head("Would the warnings protect a reviewer?")
    b.para(
        "Holding back submissions that explicitly asked for confirmation would still admit 25 incorrect July exports. Holding back unresolved assumptions as well would admit four. Requiring review for every stated gap would stop all the incorrect exports and all 26 correct October exports."
    )
    b.note(
        "Exploratory calculation. We asked agents to report unresolved assumptions. The gate models a system using these checks alone. There was no real release, reviewer or measured cost of a production incident."
    )


def frontier(b):
    b.page("frontier", "Appendix   /   Decision analysis", "When only some records are current")
    b.lead(
        "A team can refresh some accounts and leave the rest with earlier guidance. The calculation depends on which risk the team wants to reduce. Consider the 32 release histories with an expired agreement and both versions of the record."
    )
    scenario = data("release-results")["public_none_1"]["triples"]
    b.para(
        "If every account has the same independent probability <i>q</i> of a full refresh, the expected count of correct acceptances is 26 × <i>q</i>. The expected count of incorrect acceptances is 29 − 25 × <i>q</i>. The first improves as soon as any account is updated. The second only matches the archive’s five incorrect acceptances at 96%."
    )
    out = []
    for j in [0, 8, 16, 24, 30, 31, 32]:
        out.append(
            [
                f"{j} of 32",
                f"{26 * j / 32:.1f}",
                f"{29 - 25 * j / 32:.1f}",
                scenario["minimum"][j],
                scenario["maximum"][j],
            ]
        )
    b.grid(
        ["Updated", "Mean correct", "Mean wrong", "Least wrong", "Most wrong"],
        out,
        [88, 101, 100, 95, 98],
        dy=19.5,
        highlight=(3,),
    )
    b.caption(
        "An illustrative policy.",
        "Means use uniform selection at a fixed count. Extremes sort the realized effects, giving the range if the team could select particular accounts. Four jobs had an accepted error in both copies. These extremes use outcomes unavailable to a deployment policy. All figures concern whole customers, each with six rules.",
    )
    b.head("How much worse is a wrong release than a delay?")
    b.para(
        "The July copy saved 11,569 reader units per job over the archive in these triples. It also exchanged a stop for an accepted error in 24 of 32 jobs. If an error costs over 15,425 units more than a stop, that inference saving disappears. This comparison already favors July by treating record creation as free."
    )
    b.para(
        "October cost 4,432 more reader units per job than July. With a penalty of 50,000 for each unresolved job, the observed extra completions would allow another 36,193 units per later job for refresh work. The descriptive 95% interval runs from 27,304 to 45,082. A more severe penalty for wrong releases would increase that allowance."
    )
    b.note(
        "The 96% intersection depends on just one fewer wrong acceptance in October than in the archive. Their paired difference was −3.1 points, with a descriptive interval of −14.3 to +8.0. The intersection is too sensitive to serve as a target."
    )
