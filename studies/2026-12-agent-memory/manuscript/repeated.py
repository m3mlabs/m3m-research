"""Three further rounds on the same 107 inputs and two ways of classifying reminders."""

from .layout import DIM, HEAVY, INK, LINE, MONO, SANS, TEAL, WARM, L, R, data, diff, pct

CATEGORIES = [("Restates", "restates"), ("Related", "adjacent")]


def span(endpoints, d=1):
    return " to ".join(diff(v, d) for v in endpoints)


def rounds(b, summary):
    b.space(3)
    first = data("base-shift")["primary"]["initial"]
    last = summary["delta"]["estimate"]
    g = [first, *summary["rounds"], last]
    lo, hi = summary["delta"]["welch"]
    width = 312
    mid = L + 243
    margin = (int(max(abs(x) for x in [*g, lo, hi]) * 10) + 1) * 10

    def x(v):
        return mid + width / 2 * 100 * v / margin

    for mark in [-margin, -margin / 2, 0, margin / 2, margin]:
        where = x(mark / 100)
        b.text(where, b.y + 10, f"{mark:+.0f} pp" if mark else "0", MONO, 8.5, DIM, "middle")
        b.line(where, b.y + 16, where, b.y + 123, INK if not mark else LINE, 0.7)
    b.space(16)
    for i, (label, value) in enumerate(
        zip(["Initial", "Round 1", "Round 2", "Round 3", "Three rounds"], g, strict=True)
    ):
        base = b.y + 11
        tone = WARM if i == 0 else TEAL
        b.text(L, base + 3, label, HEAVY if i in [0, 4] else SANS, 9.5, INK)
        if i == 4:
            b.line(x(lo), base, x(hi), base, TEAL, 1.45)
            for v in (lo, hi):
                b.line(x(v), base - 4, x(v), base + 4, TEAL, 1.1)
        b.dot(x(value), base, 3.7, tone)
        b.text(R, base + 3, diff(value, 2), MONO, 10.0, tone, "right")
        b.space(22)
    b.space(2)


def main(b):
    r = data("replication-results")
    s = data("base-shift")
    assert r["missing"] == 0 and r["complete"] == 321
    assert r["clients"] == {"2.1.357": 642} and r["models"] == {"claude-opus-5-5": 642}
    assert max(r["rounds"]) < 0 and r["delta"]["welch"][1] < 0.011
    primary = s["primary"]
    assert abs(primary["later"] - r["delta"]["estimate"]) < 1e-7
    b.page("repeat-trials", "14   /   Repeated repairs", "Does the same reminder help twice?")
    b.lead(
        "Seven wins and seven losses could hide a real difference. A note might help when it draws attention to a known rule, yet distract when it mentions a related idea. We tested that prediction on fresh draws."
    )
    b.para(
        "In 45 jobs the note repeated a relevant constraint. It gained six repairs and lost none. In 62 other jobs it described a related mechanism without specifying which fix to choose. It gained none and lost five. We selected these categories after seeing the result. Their difference was 21.4 percentage points."
    )
    b.head("Three new rounds of the same work")
    b.para(
        "We kept all 107 assignments, including ties. We fixed the randomized order for three more rounds and ran 642 fresh Opus calls with tools disabled. Every request matched its original digest. One reader in each pair also received the note. The reported model stayed the same. Claude Code moved from 2.1.354 to 2.1.357 between experiments."
    )
    rounds(b, r)
    b.caption(
        "Difference in gains, percentage points.",
        "For each group subtract the pass rate with the base packet from the rate with the note. Then subtract the related group’s improvement from the restatement group’s improvement. The interval uses just the three fresh rounds, averaged within each job.",
    )
    q = r["delta"]
    b.head("The difference reversed in every round")
    b.para(
        f"Across the repeats, the note changed repair success by {diff(r['restates']['mean'], 2)} points when restating a constraint and by {diff(r['adjacent']['mean'], 2)} on the related jobs. The gap was {diff(q['estimate'], 2)} points (95% Welch interval {span(q['welch'], 2)})."
    )
    b.para(
        f"The six original wins recurred in {r['restates']['discordant']['gain']} of 18 fresh pairs. The five losses recurred in {r['adjacent']['discordant']['loss']} of 15. On the other 96 jobs the new gap was {diff(r['concordant'], 2)} points."
    )
    b.para(
        "The upper end of the interval is only 1.1 points. A large advantage for restating the rule did not recur. Both sides moved. For example, the base pass rate on those jobs rose from 69% to 80% without any change to the request."
    )
    b.note(
        "These are fresh samples on the same requests. The groups differ in project, quality of the notes and difficulty of the repairs. Rewriting the same note to change its category would be a different experiment."
    )


def samples(b):
    r = data("replication-results")
    q = r["delta"]
    b.page(
        "repeated-samples", "Appendix   /   Repeated repairs", "All three draws on each assignment"
    )
    b.lead(
        "For every job we asked for two new repairs in each round. The original eleven differences in this subset led to the question. They contribute no observations to the new estimate."
    )
    values = []
    for label, key in CATEGORIES:
        for which, g in [*enumerate(r[key]["rounds"], 1), ("All", r[key])]:
            values.append(
                [
                    label,
                    which,
                    g["pairs"],
                    g["archive"],
                    g["summary"],
                    g["gain"],
                    g["loss"],
                    g["tied"],
                    diff(g["mean"], 2),
                ]
            )
    b.grid(
        ["Note", "Draw", "Pairs", "Base", "Note", "Up", "Down", "Tie", "Net, pp"],
        values,
        [88, 47, 49, 51, 50, 43, 50, 41, 63],
        dy=20,
        highlight=(3, 7),
    )
    b.caption(
        "Repetition counts.",
        "Base and Note are passing responses. Up and Down count wins for the note and the base. Each job appears three times in its total row. All three responses were byte-identical for "
        + str(r["identical_all"])
        + " of 214 prompts. Of 642 new responses, "
        + str(r["same_as_initial"])
        + " matched the original answer.",
    )
    b.head("The uncertainty depends on what repeats")
    b.para(
        f"The primary analysis gives each of the 45 and 62 jobs its mean difference over three rounds. The variance of each group mean is its sample variance across jobs divided by its job count. We added these two variances and used {q['df']:.1f} Welch degrees of freedom."
    )
    b.para(
        f"Holding these jobs fixed, we instead estimated the variance of each job’s difference across draws, divided by three. Summing these estimates with squared job weights gave a normal 95% interval of {span(q['fixed'], 2)} points. This calculation assumes independent draws. Service, cache or sampling effects could correlate them."
    )
    b.para(
        f"Omitting each project in turn gave {span([min(r['drop'].values()), max(r['drop'].values())], 2)} points. Giving the {sum(v is not None for v in r['within'].values())} projects with both groups equal weight gave {diff(r['equal'], 2)}. The composition of the groups can still differ within a project."
    )
    b.head("Requiring two passes per edit")
    b.para(
        f"We had {r['unique_parsed']} distinct job and edit combinations for evaluation. The full grade changed on recheck in {r['disagree']} of 642 assigned responses. Requiring both passes gave a gap of {diff(r['double']['estimate'], 2)} points. Allowing either result for {r['unclear']} uncertain outcomes gave bounds of {span(r['gap_bounds'], 2)} points."
    )
    b.note(
        "The schedule is in replication.jsonl. Input, response and patch hashes are in replication-repairs.csv. We reused grades for identical edits on the same job."
    )


def baseline(b):
    r = data("base-shift")
    b.page("base-movement", "Appendix   /   Repeated repairs", "How much did the baseline move?")
    b.lead(
        "A note can look useful because the reader given less information had a bad draw. We tracked both sides of the comparison, including a second way of defining a reminder."
    )
    b.para(
        "The second definition requires a point visible in the base that the note clearly conveyed. All seven initial gains were in 71 such jobs and all seven losses in the other 96. The 107 jobs selected for repeats include 53 and 54 of these respectively. Both definitions were fixed before repeating."
    )
    vals = []
    for label, k in [("Restates", "primary"), ("Visible", "alternative")]:
        for yes in ("yes", "other"):
            g = r[k][yes]
            a, h = g["archive"], g["summary"]
            n = a["n"]
            vals.append(
                [
                    label if yes == "yes" else "Remainder",
                    n,
                    pct(a["initial"] / n),
                    pct(h["initial"] / n),
                    pct(a["later"] / (3 * n)),
                    pct(h["later"] / (3 * n)),
                    diff(g["later"], 2),
                ]
            )
    b.grid(
        ["Definition", "Jobs", "Base 1", "Note 1", "Base 2", "Note 2", "Net 2, pp"],
        vals,
        [96, 44, 66, 66, 66, 66, 78],
        dy=22,
        highlight=(0, 2),
    )
    b.caption(
        "Each definition partitions the same 107 jobs.",
        "1 is the initial pass rate. 2 averages the three new responses to each prompt. Net 2 subtracts the new base from the new note rate. Remainder always refers to the definition above it.",
    )
    b.head("Separating a change in the note from a change in the base")
    for label, name in [("restatement", "primary"), ("visible point", "alternative")]:
        z = r[name]
        b.para(
            f"Under the {label} definition, the gap in gains moved from {diff(z['initial'], 2)} to {diff(z['later'], 2)} points. The note’s pass rate in the first group relative to the second moved by {diff(z['summary_movement'], 2)} points. Subtract the corresponding base movement of {diff(z['archive_movement'], 2)} to obtain the change in the gap."
        )
    b.head("A repeat in the issue discussion study")
    rows = []
    for label, k in [
        ("All 114", "retest"),
        ("Shared 72", "overlap_triage"),
        ("Shared 72, repeats", "overlap_rep"),
    ]:
        u = r[k]
        row = [label]
        for name in ("yes", "other"):
            x = u[name]["archive"]
            row.extend([x["n"], pct(x["initial"] / x["n"]), pct(x["later"] / (x["n"] * x["draw"]))])
        rows.append(row)
    b.grid(
        ["Base only", "Visible", "Initial", "Later", "Other", "Initial", "Later"],
        rows,
        [126, 58, 58, 61, 55, 61, 63],
        dy=20,
    )
    b.caption(
        "The base request had the same digest.",
        "The first two rows use a single fresh draw in the issue study. The last uses the same 72 jobs but averages the three separate reminder repeats. Both compare against the original response.",
    )
    b.note(
        "Visible and Other give job counts. No prompt change is needed for the base to move. These outcome-selected comparisons share jobs and the initial responses."
    )
