"""Account for a single assessor's role in judging complete rules."""

from .layout import data


def gap(x):
    return f"{100 * x:+.1f}".replace("-", "−") if abs(x) > 1e-10 else "0.0"


def span(r, k):
    x = r[k]
    return f"{gap(x['lower'])} to {gap(x['upper'])}"


def number(v):
    return "Never" if v is None else str(v)


def audit(b):
    b.page("writer-ratings", "Appendix   /   Capture", "Who decides what counts as complete?")
    b.lead(
        "A short explanation can identify the right conversion and still omit the boundary case. A single assessor made those calls. How many judgments would need to change to erase an observed difference?"
    )
    a = data("rating-sensitivity")
    raw = data("ownership-results")
    groups = []
    for label, arm in [("Assign", "responsible"), ("Name m3m", "named")]:
        r = a[arm]["all"]
        main = raw["contrasts"][arm]["got_lookup"]
        assert r["n"] == 64 and abs(r["observed"] - main["mean"]) < 1e-9
        for population in ("all", "capture", "upkeep"):
            x = a[arm][population]
            groups.append(
                [
                    label,
                    population,
                    gap(x["observed"]),
                    gap(x["generous"]),
                    span(x, "switch"),
                    span(x, "all"),
                ]
            )
    b.grid(
        ["Change", "Tasks", "Original", "Lenient", "Switch partial", "Any grade"],
        groups,
        [76, 57, 56, 53, 120, 120],
        highlight=(0, 3),
        dy=18.6,
    )
    b.caption(
        "Difference in percentage points.",
        "Assign adds handoff responsibility. Name m3m adds the product instruction to that request. Positive means more decisions recoverable. Each history has equal weight. The partial and unrestricted bounds are sensitivity ranges.",
    )
    b.para(
        "The lenient reading promotes every partial description to complete. The next column also lets any complete statement become partial. The last lets us reread any new explanation as supporting a choice, contradicting it or saying nothing. It allows implausible readings. We hold July statements, actual lookup results and retired records fixed."
    )
    b.head("Minimum changes to reach zero or cross it")
    rows = []
    for label, arm in [("Assign", "responsible"), ("Name m3m", "named")]:
        for key, option in [("switch", "Partial or complete"), ("all", "Any grade")]:
            q = a[arm]["all"][key]
            rows.append(
                [
                    label,
                    option,
                    q["labels"],
                    number(q["labels_to_erase"]),
                    number(q["histories_to_erase"]),
                ]
            )
    b.grid(
        ["Change", "Allowed", "Labels", "To erase", "Whole histories"],
        rows,
        [85, 143, 67, 69, 118],
        dy=18.8,
    )
    b.caption(
        "Two units of sensitivity.",
        "Labels counts changeable explanation and target pairs. To erase is the smallest number of such labels. The last column lets every judgment in one history change together. Never means even changing everything in scope cannot erase the direction.",
    )
    b.para(
        "For each field, a returned explanation must support the current choice and no active explanation may contradict it. We enumerate both conditions together, giving the same text at identical selections the same grade. At each sum of field differences we keep the cheapest way to reach it."
    )
    b.note(
        "This check was added during collection before rating the writers. It concerns the sign of a point estimate. It estimates neither uncertainty across histories nor agreement between assessors. The later readers’ executable grades stay fixed."
    )
