"""First look at the evidence. All reported values use the job as their denominator."""

from collections import Counter

from .edition import buttons
from .figures import forest
from .layout import BOLD, DIM, HEAVY, INK, LINE, MONO, SANS, TEAL, TW, L, R, rows


def comparison(b):
    ledger = Counter((r["lapse"], r["arm"]) for r in rows("sessions") if r["resolved"] == "1")
    assert [ledger[k, a] for k in ("0", "1") for a in ("archive", "current")] == [128, 128, 0, 55]
    b.line(L, b.y, R, b.y, INK, 1)
    b.text(L + 1, b.y + 14, "RELEASES COMPLETED CORRECTLY", HEAVY, 8.25, DIM, track=0.75)
    b.text(R, b.y + 14, "Each square is one release", SANS, 8.4, DIM, "right")
    b.space(23)
    for is_lost, label, n in [
        ("0", "All approvals searchable", 128),
        ("1", "Two approvals expired", 64),
    ]:
        b.line(L, b.y, R, b.y, LINE)
        b.text(L, b.y + 17, label, BOLD, 12.7, INK)
        b.text(L, b.y + 32, f"{n} matched jobs", SANS, 8.9, DIM)
        for i, (a, description, color) in enumerate(
            [("archive", "Search", INK), ("current", "Search + record", TEAL)]
        ):
            k = ledger[is_lost, a]
            y = b.y + 7 + i * 17
            b.text(L + 152, y + 8, description, SANS, 8.9, color)
            for j in range(n):
                b.rect(
                    L + 226 + 3.02 * (j % 64),
                    y + 4.75 * (j // 64),
                    2.35,
                    3.9,
                    color if j < k else "#D8E1E4",
                )
            b.text(R, y + 8.2, f"{k} / {n}", MONO, 9.8, color, "right", limit=59)
        b.space(41)
    b.line(L, b.y, R, b.y, INK, 1)
    b.space(8)
    b.note(
        "Generated customer contracts. Both clients could search and use m3m. One copy had six extra, current records tied to the code. Gray marks incomplete jobs, including requests for clarification."
    )


def title(b):
    b.page(
        "title",
        "Working paper   /   Software engineering",
        None,
        "What should a coding agent remember?",
    )
    b.text(L - 1, b.y + 36, "What should a coding", BOLD, 43.7, INK, limit=TW)
    b.text(L - 1, b.y + 81, "agent remember?", BOLD, 43.7, TEAL, limit=TW)
    b.space(99)
    b.para(
        "Search, handoffs and upkeep across coding sessions",
        font=SANS,
        size=14.05,
        leading=19.2,
        color=INK,
        gap=21,
    )
    comparison(b)
    b.space(4)
    b.head("Abstract")
    b.para(
        "We split 192 generated customer histories evenly between Astra in Codex and Opus in Claude Code. We varied which approvals survived and what the earlier worker left behind."
    )
    b.para(
        "After expiry, current records raised completion from zero to 55 of 64. Separately, Opus solved 64 of 64 with maintained code comments and 48 with identical linked text. In 32 expiry histories, repository tests accepted 29 wrong programs with obsolete records and five with the archive alone."
    )
    b.para(
        "When only the store crossed branches, Opus completed zero of 64 releases after routine intake and 48 when we asked the earlier worker for an m3m handoff. All intake jobs passed. Combined weighted token use rose 65%."
    )
    b.para(
        "When writers chose the medium, both readers could search any files they left. Adding each writer’s m3m store raised completion from 49 to 59 of 64. All ten gains came in the 15 histories without a handoff file."
    )
    b.para(
        "On public projects Opus solved 49 of 59 repairs with release pointers and 48 without. With edit locations supplied, adding an earlier commit summary gained seven repairs and lost seven, leaving 117 of 167 correct. The clearest gains came when a needed source disappeared."
    )
    b.space(2)
    buttons(
        b, [("Contents", "guide"), ("Key estimates", "results"), ("Evidence index", "appendix")]
    )
    b.note(
        "An AI coding assistant ran the study, rated the evidence and drafted this working paper for the m3m project. No independent review has taken place."
    )


def results(b):
    b.page("results", "Summary   /   Main comparisons", "Which outcomes moved?")
    b.lead(
        "The clearest gain came from a rule that was otherwise unavailable. We saw little change in public repair averages when we added an account of work still available in Git or the issue archive."
    )
    b.head("A later session implements customer decisions")
    forest(
        b,
        [
            ("All approvals searchable", "A1"),
            ("Two approvals expired", "A2"),
            ("Updated vs old records", "B"),
        ],
        step=20,
        dy=23,
        label_width=146,
        header="Rule accuracy",
    )
    b.caption(
        "Average paired change in percentage points.",
        "The first two rows add current, linked summaries to ordinary search. The third updates old summaries. Each scores a different subset of rules. Intervals cover 98.33% individually. The jobs overlap.",
    )
    b.head("A later session repairs software")
    forest(
        b,
        [
            ("Release pointers", "F"),
            ("Earlier note vs base", "strong-archive"),
            ("Earlier note vs excerpt", "strong-source"),
        ],
        step=5,
        dy=23,
        label_width=146,
        header="Passing jobs",
    )
    b.caption(
        "A closer scale.",
        "Opus used a full checkout in the first row and a fixed edit window in the other two. The intervals are 95% for the first comparison and 97.5% for the latter two. They include changes of practical interest in both directions.",
    )
    b.head("How to interpret the gap")
    b.para(
        "The controlled jobs establish what is possible when a decision disappears. The public repairs measure specific retrieval and writing policies on tasks where related evidence often survives. The size of the difference between these studies cannot tell us the prevalence of missing knowledge in a company."
    )
    b.para(
        "Keeping a fact in a readily accessible place mattered. Opus solved 64 of 64 expiry jobs with maintained code comments and 48 with identical text in m3m. Thirteen losses had no recorded delivery. The earlier intake workers faced another obstacle. All 192 passed their own tests, yet none saved or corrected the conversion needed later."
    )
    b.note(
        "The intervals describe variation across jobs under the stated assumptions. The evidence index links to alternative assumptions, including simultaneous bounds, shared-project checks and every changed test verdict in the two public comparisons above."
    )
