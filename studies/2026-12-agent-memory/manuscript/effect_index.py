"""A complete index across the component studies, in the order in paper/forty.md."""

from review.estimates import results

from .layout import TEAL, WARM, diff

FIRST = [
    "All rules, full archive",
    "Expired rules, reduced archive",
    "Revised rules, refresh vs old",
    "Voluntary capture, expired",
    "Voluntary upkeep, revised",
    "All rules, link vs archive join",
    "Expired rules, link vs comment",
    "Release pointers in checkout",
    "Qwen4 low, note vs base",
    "Qwen4 low, note vs excerpt",
    "Qwen4 direct, note vs base",
    "Qwen4 direct, note vs excerpt",
    "Opus, note vs base",
    "Opus, note vs excerpt",
    "Triage, note vs base",
    "Triage, note vs thread",
    "Lookup, assign vs routine",
    "Lookup, name tool vs assign",
    "Release, name tool vs routine",
    "Link with thread path given",
    "Reminder vs related, repeat",
]
LATER = [
    "Files, add same writer’s store",
    "Confirm, Opus",
    "Confirm, Qwen4",
    "Confirm with older source",
    "Obsolete with newer source",
    "Repair with newer source",
    "Link, discussion absent",
    "Link, discussion searchable",
    "Lost approval, preserve vs gap",
    "Lost, note vs filed copy",
    "Intact, note vs search",
    "Intact, both vs focused search",
    "Example vs zero",
    "Capture vs uniform filing",
    "Clarified vs standard",
    "Upkeep vs renewal in place",
    "Note vs excerpt at integration",
    "Both vs source at integration",
    "Review vs integration note",
]


def grid(b, labels, values):
    seq = []
    assert len(labels) == len(values)

    def limits(pair):
        return " to ".join(diff(value) for value in pair)

    for label, r in zip(labels, values, strict=True):
        complete = "mean" in r
        robust = r["joint"][0] > 0 or r["joint"][1] < 0
        title = label
        if r["harm"]:
            assert title.startswith("Obsolete")
            title = (title, WARM)
        seq.append(
            [
                title,
                r["n"],
                diff(r["mean"]) if complete else "—",
                f"{100 * (1 - r['alpha']):.2f}".rstrip("0").rstrip(".") + "%" if complete else "—",
                limits(r["individual"]) if complete else "—",
                (limits(r["joint"]), TEAL if robust else "#314F59"),
            ]
        )
    b.grid(
        ["Change or outcome", "Jobs", "Points", "Level", "Study interval", "40 comparisons"],
        seq,
        [147, 35, 49, 51, 100, 100],
        dy=18.0,
        size=8.75,
        hs=8.1,
    )
    b.caption(
        "Job averages in percentage points.",
        "Level is the study coverage. The last column uses the bounded method with 5% divided among 40 comparisons. Green intervals exclude zero.",
    )


def earlier(b):
    b.page("first-effects", "Appendix   /   Sensitivity", "The first 21 of 40 comparisons")
    b.para(
        "We show the original interval and a common check across all forty comparisons. Jobs can recur across comparisons. Within each, the check assumes independent jobs."
    )
    grid(b, FIRST, results()[:21])
    b.para(
        "The first seven rows score rule accuracy. The first two add current records. Voluntary handoffs compare inheriting store changes with bypassing them. The next nine rows score whole repairs."
    )
    b.para(
        "Lookup scores the share of targeted rules accessible without contradiction. The next two rows score a complete release or repair. The last row subtracts the effect on jobs with a related note from the effect on jobs with a reminder. Those groups use half the row’s allocation each."
    )
    b.note(
        "The projects and domain templates recur. These bounds cannot protect against dependence across jobs, bias in benchmark construction or the selection of follow-up questions after observing earlier results."
    )


def later(b):
    b.page("further-effects", "Appendix   /   Sensitivity", "The remaining 19 comparisons")
    b.para(
        "The first six comparisons use histories of customer decisions. The fifth counts exact use of an old rule after a change. A positive number on that line means more mistakes. The two questions about issue discussions follow the same 114 repairs."
    )
    grid(b, LATER, results()[21:])
    b.para(
        "The nine displays and the example comparison score a correct program. Allocation requires three correct programs for one customer. The last three rows score how often the reader picked the change the developer cited. They cover 2021–2025, including every miss in the initial search."
    )
    b.para(
        "We knew the first 27 results when we fixed this index. It includes favorable and unfavorable comparisons. It excludes the exploratory diagnostics, resource estimates and fitted policies. We keep the original error allocations and conclusions of each experiment visible."
    )
    b.note(
        "The study ledgers preserve the underlying precision. A missing comparison retains its allocation. A dash reports that the comparison is incomplete, with the full possible interval in the last column. Consult the individual studies for any narrower bounds from observed pairs."
    )
