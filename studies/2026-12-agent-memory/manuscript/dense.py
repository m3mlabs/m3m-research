"""Revision-level history for the 24 testable choices. Keep the original tests first."""

import json
from collections import Counter

from .layout import DATA, DIM, HEAVY, INK, LIGHT, LINE, MONO, TEAL, WARM, L, R, data, link, rows


def source(repo, pr):
    return link(f"https://github.com/{repo}/pull/{pr}", f"#{pr}")


def intervals(b):
    stats = data("sequence-results")
    base = stats["original"]
    assert stats["prior_checks"] == {"n": 533, "mismatches": 0, "shared_env": 533}
    assert base["tests"]["pass"] == 19720 and stats["alternatives"]["tests"] == {"pass": 3441}
    assert base["changed_steps"] == 6 and base["events"]["recovery"] == 4
    assert base["repeats"] + stats["alternatives"]["repeats"] == 370
    b.page("continuous", "Appendix   /   Following a decision", "The gaps between assignments")
    b.lead(
        "Eight of the 24 checks stopped passing at least once. Four had recovered before the next assignment. None of the eight establishes that a team forgot a decision."
    )
    b.para(
        "We returned to the six projects after seeing the opening results. We ran each check at integration and on every subsequent first-parent revision through the final opening. The 22,237 observations include 22,213 transitions across 7,199 distinct changes. Several decisions often share a change."
    )
    b.head("What would trigger another look?")
    q = base["queues"]

    def line(label, name):
        v = q[name]
        return [label, f"{v['reviews']:,}", f"{v['steps']:,}", v["decisions"], v["departures"]]

    b.grid(
        ["Rule for reviewing a decision", "Reviews", "Changes", "Decisions", "Of 8 losses"],
        [
            [
                "Every change",
                "22,213",
                "7,199",
                sum(s["transitions"] > 0 for n, s in stats["programs"].items() if int(n) > 0),
                8,
            ],
            line("Original Python path changed", "direct"),
            line("Registered path changed", "linked"),
            line("Raised by m3m review", "raised"),
            line("Absent from prior drift list", "new"),
        ],
        [190, 73, 67, 74, 78],
        dy=23,
        highlight=(3,),
    )
    b.caption(
        "Review volume.",
        "A loss means the original program went from a pass to a repeatable nonpass. Changes and decisions count distinct revisions and original choices reviewed. The final row restricts the preceding one.",
    )
    assert q["joint"] == {"0/0": 21042, "0/1": 9, "1/0": 193, "1/1": 969}
    b.para(
        "We registered a pointer to each accepted change and its tests on 95 production locations. We used the same eight-location limit as in the archive study. We held the registrations fixed. No worker cleared warnings. Every m3m alert reported a content change."
    )
    b.para(
        "Path history and m3m agreed on 969 reviews. A path alone gave 193 and m3m alone gave nine. Both included the same four losses. A policy of considering only alerts absent from the parent drift list caught just one. Three of the four pointers already showed drift."
    )
    b.head("How stable was the measurement?")
    b.para(
        "We also ran the four previously adjusted checks on all 3,441 relevant revisions. All passed. For the combined 25,678 primary runs, 370 same-environment repeats agreed. At each runtime boundary we crossed both adjacent states with both environments. The 32 additional executions left the result unchanged."
    )
    b.note(
        "We chose the nearest calibrated runtime by number of commits, breaking ties toward the earlier one. All 533 comparisons with earlier historical observations agreed. The counts are workloads. Adjacent states share code, and these few loss events give a poor basis for extrapolation."
    )


def detail(b):
    events = [r for r in rows("sequence-events") if r["event"] == "departure"]
    assert {int(r["code"]) for r in events} == {17, 18, 24, 40, 56, 64, 67, 69}
    assert {int(r["code"]) for r in events if r["raised"] == "1"} == {18, 24, 56, 64}
    hyp = "HypothesisWorks/hypothesis"
    sym = "sympy/sympy"
    b.page("intervals", "Appendix   /   Following a decision", "What the alerts could miss")
    b.para(
        f"The four losses that raised an alert involved interfaces. We traced them to SymPy {source(sym, 25511)}, xarray {source('pydata/xarray', 5580)}, Click {source('pallets/click', 2217)} and Hypothesis {source(hyp, 4034)}. Together they explain 2,432 of the 2,517 nonpassing observations. The four other losses came from just two changes."
    )
    b.head("One import failure, three checks")
    b.para(
        f"On 23 February 2022, SymPy {source(sym, 22677)} changed the summation module. Three programs raised ImportError for two consecutive revisions. The next day {source(sym, 23155)} changed where the module imported the symbol illegal. All three checks immediately worked again. None of their original production paths changed at either boundary."
    )
    b.head("One test that the maintainers had already updated")
    path = [json.loads(s) for s in (DATA / "sequence-health.jsonl").read_text().splitlines()]
    assert len(path) == 83
    assert Counter((r["original"][0]["status"], r["exempt"][0]["status"]) for r in path) == {
        ("AssertionError", "AssertionError"): 1,
        ("pass", "pass"): 3,
        ("other", "pass"): 79,
    }
    assert all(r["same_setting"] for r in path[2:])
    b.para(
        f"Hypothesis {source(hyp, 2889)} fixed a problem with generating self-referential data. In October 2023 the project exempted its regression test from two health checks in {source(hyp, 3769)}. Our separate program used a deterministic run of up to 40 examples with no such exemption. It stopped at {source(hyp, 4186)} in November 2024 and resumed at {source(hyp, 4250)} in January 2025."
    )
    y = b.y + 4
    w = (R - L - 132) / 5
    for j, name in enumerate(["Opening", "Accepted", "Before", "79 revisions", "After"]):
        x = L + 132 + w * j
        b.text(x + w / 2, y + 9, name, HEAVY, 8.6, DIM, "middle", limit=w - 6)
    for i, label in enumerate(["Original program", "With exemptions"]):
        h = y + 16 + i * 27
        b.text(L + 2, h + 16, label, HEAVY, 9.2, INK, limit=125)
        for j in range(5):
            x = L + 132 + w * j
            word = "assertion" if j == 0 else "filtered" if (i, j) == (0, 3) else "pass"
            yes = word == "pass"
            b.rect(x + 1, h, w - 2, 24, LIGHT if yes else LINE)
            b.text(x + w / 2, h + 15, word, MONO, 9.3, TEAL if yes else WARM, "middle")
    b.y = y + 74
    b.caption(
        "Retrospective diagnostic.",
        "Two trials per setting and revision. The opening predates the original fix. Before and after are the immediate neighbors of the 79 affected revisions. Column widths do not indicate time.",
    )
    b.para(
        "Every interruption reported too many filtered examples. We added only the two exemptions, for filtering and speed. The program still distinguished the opening from the accepted repair and passed throughout the interruption. We kept all original scores."
    )
    b.head("Which location would have mattered?")
    b.para(
        "The two original anchors pointed to lines 70 and 75 of the recursive strategy. The October change touched the regression test in a separate file. Our check stopped passing 362 first-parent changes after that update."
    )
    b.note(
        "A worker following only the production anchors would have missed the earlier update to the test. This case suggests retaining the identity of a living test alongside the claim. It gives no estimate of the benefit of delivering such a link to an agent."
    )
