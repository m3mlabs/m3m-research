"""Assess variation for a second draw under the very same local prompt."""

import hashlib
from collections import Counter, defaultdict

from .layout import data
from .layout import rows as table


def variation():
    flow = data("reader-flow")
    assert flow["stage_order"] == [
        "empty_at_cap",
        "other_empty",
        "no_edit",
        "failed_edit",
        "passed",
    ]
    rows = []
    for a, label in [("archive", "Base"), ("source", "Prior excerpt"), ("summary", "Handoff")]:
        pair = flow["second_vs_first"][a]
        grid = pair["rows_left"]
        both = grid[4][4]
        split = sum(pair["gains"] + pair["losses"])
        assert pair["n"] == 167 and split == sum(grid[4][:4]) + sum(row[4] for row in grid[:4])
        edits = grid[3][4] + grid[4][3]
        rows.append([label, 167 - both - split, both, split, edits])
    assert rows[-1] == ["Handoff", 150, 10, 7, 0]
    matrix = flow["second_vs_first"]["summary"]["rows_left"]
    assert matrix[4][0] + matrix[0][4] == 7
    nonempty = defaultdict(list)
    empty = hashlib.sha256(b"").hexdigest()
    for p in table("local-repairs"):
        if p["arm"] == "summary" and p["note_input"] != empty:
            nonempty[p["id"]].append(int(p["resolved"]))
    assert all(len(v) == 2 for v in nonempty.values())
    assert Counter(map(sum, nonempty.values())) == {0: 139, 1: 6, 2: 10}
    return rows


def start(b):
    b.page("different-seeds", "16   /   Learning", "Can two draws teach a preference?")
    b.lead(
        "Give the local model exactly the same input twice and change the seed. On how many jobs does it return two usable changes, one of which passes and one of which fails?"
    )
    b.grid(
        ["Qwen4 input", "Neither passed", "Both passed", "Split", "Split with two edits"],
        variation(),
        [111, 96, 91, 49, 135],
        highlight=(2,),
        dy=23,
    )
    b.caption(
        "Repeated input.",
        "Each row covers 167 jobs in the original low-effort setting. We verified matched request hashes and distinct seeds. The last column requires applicable edits in both responses. It is part of the preceding column.",
    )
    b.para(
        "In the handoff condition, scores split on seven jobs. Every failing draw hit the limit without returning text. One of the seven came from the 12 abstentions, which share their answers with the base. Of 155 jobs with actual notes, 139 failed twice, ten passed twice and six split. A learner could get a signal about submitting an answer here. It would see no contrast between a passing edit and a failing edit under the same note."
    )
    b.para(
        "These runs test a reader given a handoff. A policy that decides whether to save or retrieve one would face another source of ties. For example, preserving the current approval seldom matters to a test of the intake validator. The exporter is where the consequence appears."
    )
    b.head("What a previous training result establishes")
    b.para(
        "Luo and colleagues [14] used a task reward to train agents with persistent files. Their protocol required a continuation file at context replacement. Among trajectories that reached this boundary with content, erasing memory reduced average success by 14.1 points across four environments. A new engineer arriving with a different task is a separate test of generalization."
    )
    b.head("A check before spending on training")
    b.para(
        "Sample several traces for a fixed assignment and starting store. Look for different valid actions and a later outcome that can distinguish them. A binary grade gives no ordering when every rollout passes or every rollout fails. Retain those histories in evaluation even if they contribute little to a preference update."
    )
    b.note(
        "Direct mode produced many more applicable changes but has only one draw per condition. Comparing different packets cannot supply the missing second draw. Two seeds in the original setting cannot establish that an individual task is impossible or saturated. See reader-flow.json, second_vs_first."
    )
