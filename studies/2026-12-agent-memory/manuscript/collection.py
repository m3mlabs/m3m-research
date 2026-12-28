"""Reconcile reported session totals with the models' counters."""

from .layout import rows


def volume(b):
    b.page("usage", "Appendix   /   Study conduct", "How many sessions did we run?")
    records = rows("usage")
    models = ["astra", "opus", "qwen4"]
    fields = ["input", "read", "write", "output"]

    def count(key="fresh_sessions", model=None, mode=None, samples=None):
        return sum(
            int(r[key])
            for r in records
            if (not model or r["model"] == model)
            and (not mode or r["mode"] == mode)
            and (not samples or r["panel"] in samples.split())
        )

    b.lead(
        f"We ran {count(mode='agent'):,} interactive sessions and {count(mode='fixed'):,} calls on fixed inputs. A coding session can contain many model turns. The same jobs recur across the studies."
    )
    assignments = [
        ("Customer decisions", "contracts"),
        ("Intake and transfer", "writers additional handoff"),
        ("Index and comments", "joined inline"),
        ("Responsibility and release", "ownership continuity merge"),
        ("Public release pointers", "field"),
        ("Searchable issue threads", "tickets unmarked"),
        ("Earlier change notes", "authors"),
        ("Three repair comparisons", "local direct strong"),
        ("Repeated reminders", "replication"),
        ("Issue writers and readers", "triage_author triage"),
        ("Integration notes", "forecast integration"),
        ("Argo review", "argo"),
        ("Proposed and confirmed", "ratify-qwen ratify-opus"),
        ("Conflicting approvals", "supersession"),
        ("Search displays and units", "receipts units quiet"),
        ("Choosing what to hand on", "queue_writer queue_reader"),
        ("Ranking earlier work", "slate_writer slate_reader"),
        ("Summaries written at review", "late_writer late_reader"),
    ]
    stages = [p for _, a in assignments for p in a.split()]
    assert len(stages) == len(set(stages))
    assert set(stages).symmetric_difference({r["panel"] for r in records}) <= {
        "unmarked",
        "receipts",
        "units",
        "quiet",
        "queue_writer",
        "queue_reader",
        "late_writer",
        "late_reader",
        "integration",
    }
    table = []
    for label, samples in assignments + [("Total", None)]:
        vals = [count(model=m, samples=samples) for m in models]
        table.append(
            [
                label,
                *[f"{v:,}" if v else "-" for v in vals],
                f"{count('reused', samples=samples):,}",
            ]
        )
    b.grid(
        ["Work", "Astra", "Opus", "Qwen4", "Shared"],
        table,
        [202, 64, 64, 70, 82],
        dy=14.5,
        highlight=(len(table) - 1,),
    )
    b.caption(
        "Session counts.",
        "The first six rows used native tools. Shared counts uses of identical replies within a panel. We count reused programs once. Identical stores can require no reader.",
    )
    b.head("How much text was processed?")
    b.grid(
        ["Model", "Fresh input", "Cache reads", "Cache writes", "Output"],
        [
            [
                m.title() if m != "qwen4" else "Qwen4",
                *[f"{count(field, model=m):,}" for field in fields],
            ]
            for m in models
        ],
        [70, 104, 108, 108, 92],
        dy=19.5,
    )
    b.caption(
        "Reported token units.",
        "Each recorded session contributes once. Codex reports cached input without a separate write count. The local runs use a fresh cache. Tokenizers, cache policies and generation accounting differ. These quantities cannot be added up into a bill.",
    )
    b.para(
        "A new response on one repair supplies another draw on that job. All the Argo calls probe one decision in one project. The ranking trials include repeats with the display order reversed."
    )
    b.note(
        "This inventory covers completed study sessions. It excludes operator work, probes, calibration, earlier pilots and external test execution. The archive identifies response reuse, incomplete attempts and receipt times separately."
    )
