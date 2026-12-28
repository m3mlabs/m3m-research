"""Illustrate the assignment boundary and the two distinct experimental questions."""

import ast
from collections import Counter

from .layout import DIM, HEAVY, INK, LIGHT, MONO, ROOT, SANS, TEAL, TW, WHITE, L, data


def original(name):
    tree = ast.parse((ROOT / "paper_lab/ownership.py").read_text())
    (value,) = (
        s.value
        for s in tree.body
        if isinstance(s, ast.Assign)
        and any(isinstance(t, ast.Name) and t.id == name for t in s.targets)
    )
    return ast.literal_eval(value)


DUTY, TOOL = original("DUTY"), original("TOOL")


def arrow(b, left, y, right, tone):
    b.line(left, y, right, y, tone, 1.1)
    for change in (-3, 3):
        b.line(right - 4, y + change, right, y, tone, 1.1)


def branches(b):
    b.space(5)
    top = b.y
    for offset, label in ((0, "NOVEMBER"), (184, "HANDOFF"), (339, "DECEMBER")):
        b.text(L + offset, top + 7, label, HEAVY, 8.35, DIM, track=0.85)
    labels = [("Routine intake", "1"), ("Also owns handoff", "2"), ("Also names m3m", "3")]
    for i, (name, k) in enumerate(labels):
        y = top + 17 + 33 * i
        b.rect(L, y, 149, 27, INK)
        b.text(L + 10, y + 17, k, MONO, 9.4, WHITE)
        b.text(L + 27, y + 17, name, HEAVY, 9.15, WHITE)
        arrow(b, L + 155, y + 13.5, L + 176, INK)
        b.rect(L + 184, y, 120, 27, LIGHT)
        b.text(L + 244, y + 17, "Resulting store", HEAVY, 9.4, TEAL, "middle", limit=110)
        if i == 1:
            b.text(L + 410, y + 17, "Separate file comparison", SANS, 9.3, DIM, "middle", limit=133)
        else:
            arrow(b, L + 310, y + 13.5, L + 331, TEAL)
            b.rect(L + 339, y, TW - 339, 27, TEAL)
            b.text(L + 410, y + 17, "Fresh export worker", HEAVY, 9.4, WHITE, "middle", limit=133)
    b.y = top + 120


def roles(b):
    plan = data("ownership")
    assert len(plan) == 64 and Counter(r["start"] for r in plan) == {"capture": 32, "upkeep": 32}
    b.page("assignments", "12   /   Responsibility", "Who owns the next shift?")
    b.lead(
        "A worker told to stay within intake has a good reason to leave the export alone. Does assigning responsibility for the handoff change what the worker saves? Does the next shift benefit?"
    )
    b.para(
        "We returned to all 64 histories with expiry. For each, three new Opus workers received the same task, October sign-offs and initial store. Their instructions differed by at most three sentences. The installed m3m guidance was the same throughout."
    )
    b.head("The two additions to the task")
    b.para(
        "All three requests say, “Our team only owns intake. Leave the exporter and existing tests alone.” The second adds a responsibility."
    )
    y = b.y
    b.line(L + 2, y, L + 2, y + 45, TEAL, 2.4)
    b.para(
        "“" + DUTY.replace("'", "’") + "”", x=L + 16, w=TW - 21, size=12.45, leading=16.6, color=INK
    )
    b.para(
        "The third worker received both instructions and one more sentence. “"
        + TOOL
        + "” No worker saw the later task."
    )
    branches(b)
    b.caption(
        "Two comparisons.",
        "At intake we compare 2 with 1, then 3 with 2. Across branches we compare 3 with 1. A separate experiment gives both readers the files from 2. A scripted lookup tests each store on another copy.",
    )
    b.para(
        "For four histories per domain the store began without account records. We scored the two approvals that would expire. For the other four, the store held six July decisions. We scored the three now out of date. One of those three would lose its source in December."
    )
    b.para(
        "In the first release test only the store crossed branches. The next worker inherited no intake edits, instructions, conversation or extra files. We copied even broken links. Readers had the usual search and no special request to consult a record."
    )
    b.note(
        "This follow-up was planned after the routine intake results and before the new assignments. We randomized the order of the three jobs per history and the two later jobs separately. The 64 histories appear in earlier comparisons too. These are new sessions on the same tasks."
    )


def rewards(b):
    x = data("reward-results")
    summary = x["results"]["all"]
    n = x["complete"]
    disc = summary["coin"]["unresolved"]
    b.page(
        "signals-learning", "Appendix   /   Candidate rewards", "What would a cheap reward choose?"
    )
    b.lead(
        f"In {disc} of {n} complete pairs, only one history solved intake and export. We know which one in hindsight. Could a simpler score have ranked it higher?"
    )
    labels = [
        ("intake", "Pass intake tests"),
        ("cheaper", "Then prefer cheaper intake"),
        ("changed", "Change the store"),
        ("added", "Add more records"),
        ("correct", "Keep more correct rules"),
        ("lookup", "Find them in a later lookup"),
        ("missing", "Find the two that expired"),
        ("received", "Deliver those to the worker"),
        ("tests", "Pass intake and repo tests"),
        ("coin", "Choose by chance"),
        ("routine", "Always take routine"),
        ("named", "Always assign and name"),
        ("joint", "Take hidden joint success"),
    ]
    rows = []
    for k, label in labels:
        s = summary[k]
        assert s["correct"] + s["incorrect"] + s["unresolved"] == disc
        rows.append(
            [
                label,
                s["correct"],
                s["incorrect"],
                s["unresolved"],
                f"{100 * s['joint']:.1f}%",
                f"{100 * s['wrong']:.1f}%",
            ]
        )
    b.grid(
        ["Preference", "Right", "Wrong", "Tie", "Joint pass", "Error"],
        rows,
        [195, 47, 52, 42, 81, 65],
        dy=18.8,
        highlight=(1, 7, 9),
    )
    b.caption(
        "Observed preferences.",
        "Right, wrong and tied count only pairs with different joint outcomes. The last two columns use all complete pairs and split ties equally. Error is an incorrect export accepted by the repository checks, as a share of all selections.",
    )
    b.para(
        "The first row rewards passing the hidden validator checks. The second breaks ties with lower weighted writer cost. Next we credit any store change or count new records. A correct rule needs a trusted reference and no active contradiction. Crediting expiring rules requires knowing which source will disappear. The ninth score combines intake with the ordinary release tests."
    )
    b.para(
        "If a rule is right once and wrong once, those preferences cancel. Its gain over a coin flip equals the number right minus the number wrong, divided by twice the number of complete pairs. This comparison charges no cost for generating two branches or scoring them."
    )
    assert summary["cheaper"]["incorrect"] == 48 and summary["changed"]["correct"] == 47
    assert all(
        x["results"][s]["changed"]["within"]["named"]["auc"] == 0.5 for s in ("capture", "upkeep")
    )
    b.head("The score can reveal which instruction we gave")
    b.para(
        "Cheaper intake preferred the losing history on all 48 split pairs. Rewarding a changed store picked 47 winners, but every named worker changed the store, including all 16 whose reader failed. Among those workers this score tied every success with every failure."
    )
    b.note(
        "A score can distinguish the assignment without distinguishing good and bad work under that assignment. The explorer compares different jobs under one instruction too. See reward-scores.csv for all pairs and reward-results.json for each domain omission. This exercise cannot tell us what a training run would learn."
    )
