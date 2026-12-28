"""Diagnose the ambiguous SymPy comparison, keeping the benchmark grade intact."""

from .discussion import source
from .layout import data, link, rows

REV = "https://github.com/sympy/sympy/blob/d68c3bd11db864f3e499d165af44cc9c00c34ef2/sympy/"


def opening(b):
    x = data("opening-ticket-results")
    assert x["inputs"] == 524 and x["repeats"] == 2 and x["shared"] == 238
    groups = x["strict"]
    assert groups["jobs"] == 98 and groups["earlier_tests"] == 7668
    primary = groups["comparisons"]["summary_archive"]
    assert primary["tests"] == dict(same=86, both_pass=9, separated=1, unclear=2)
    assert primary["choices"] == dict(same=20, no_submission=1)
    b.page(
        "prior-ticket", "Appendix   /   Searchable issues", "What the old tests could distinguish"
    )
    b.lead(
        "In nine of the thirteen cases where search and linked repairs split, both passed the older checks. One earlier failure picked the winning repair. The other three pairs need separate explanations."
    )
    b.para(
        "We took the file names from the eventual evaluation and restored the versions that a worker could have run at the opening. The workers in this comparison had no execution tool. We replayed their edits afterwards, twice each on clean copies. This measures available feedback within a favorable choice of files."
    )
    b.head("How many rejected edits would have looked safe?")
    tab = []
    for name, arm in [("Search", "archive"), ("Linked", "summary"), ("Expanded", "source")]:
        g = groups["arms"][arm]
        tab.append(
            [
                name,
                sum(v for k, v in g.items() if k.startswith("0/")),
                g["0/pass"],
                g.get("0/detected", 0),
                g.get("0/unavailable", 0),
                g.get("0/absent", 0),
            ]
        )
    b.grid(
        ["Route", "Rejected", "Green", "Failed", "Stopped", "No edit"],
        tab,
        [113, 80, 66, 66, 81, 76],
        dy=22,
    )
    b.caption(
        "Same 98 issues per row.",
        "Both controls had to exit cleanly twice, with all files present and at least one common pass. Green also requires retaining every earlier stable pass. Failed means losing at least one of them twice.",
    )
    b.para(
        "The opening supplied 7,668 stable passes in these jobs. Two jobs had no selected file to run. In fourteen more, existing checks failed even on the maintainer’s repair. One of those fourteen accounts for the pair in which both workers lost earlier tests."
    )
    b.head("The three remaining splits within the 98")
    b.para(
        "Four existing Hypothesis tests failed twice on the rejected linked edit for job 48. Another test varied across runs. Job 103 changed four passes to skips on both the linked and historical fixes. The rejected search edit stayed green. On job 105 an existing solver test stopped the search run before a verdict."
    )
    b.para(
        "On the 21 preselected choice examples here, the two routes made the same measured choice twenty times. One edit was missing. Both repairs passed the older tests in the two cases where the later overall grade split."
    )
    b.note(
        "We recorded 524 distinct job and file combinations. The 238 also tested in the packet study had identical results. Two new inputs varied, both in job 48. The archive includes all 114 jobs and all 84,370 individual test reports."
    )


def guard(b):
    figures = data("ticket-stop")
    assert figures["errors"] == 4 and figures["unchanged"] == 10 and figures["total"] == 20
    assert figures["stops"][0]["name"].endswith("::test_substitution_with_infeasible_solution")
    b.page(
        "solver-interruption",
        "Appendix   /   Searchable issues",
        "One stop was worth investigating",
    )
    b.lead(
        "A single ambiguous grade equals the whole net margin in 114 issues. Giving that search edit a pass would produce a tie. We tried to find out what the program did."
    )
    b.para(
        f"On SymPy job 105 the {source(105, 'discussion')} suggested skipping a call to checksol when substitution had already produced a Boolean. In isolation all three edits fixed the reported exception. Both runs of the search edit stopped in the 153rd of 154 tests in the full file. That test concerned infeasible solutions and carried an expected failure marker."
    )
    b.para(
        "Alone it again hit the 140 CPU second limit twice. On the opening version, integrated repair and other two edits it reached the expected failure in under one CPU second. We kept the guard unchanged. No worker faced that limit while editing."
    )
    b.head("What happens when the residual is zero?")
    b.para(
        f"An equation that reduces to zero is satisfied. The {link(REV + 'core/numbers.py#L1866-L1867', 'opening source')} points out that numeric zero compares equal to Python False, but differs from SymPy false. Converting zero to a Python Boolean produces False. The {link(REV + 'solvers/solveset.py#L3119-L3125', 'next branch')} then discards a candidate."
    )
    values = []
    tags = ["Opening", "Search", "Integrated", "Linked", "Other pairing"]
    checks = ["Original", "Python", "Python", "SymPy", "SymPy"]
    actions = ["Original", "Convert", "Keep", "Convert", "Keep"]
    for r, t, c, a in zip(rows("residual"), tags, checks, actions):
        values.append(
            [
                t,
                c,
                a,
                r["observed"],
                r["drop_zero"] + " of " + r["zeros"],
                "Stop" if r["outcome"] == "stopped" else "Expected",
            ]
        )
    b.grid(
        ["Program", "Compare", "Result", "Calls", "Zero drops", "Test"],
        values,
        [98, 80, 81, 54, 88, 81],
        dy=19,
        highlight=(1,),
    )
    b.caption(
        "One expression changed.",
        "We traced at most 64 visits to the helper. Calls gives the observed prefix. Zero drops counts visits that reached the deletion branch on zero. The two passes through the five versions agreed in reverse order.",
    )
    b.note(
        "The search, linked and integrated variants reproduce the full syntax tree of the respective solver modules. The expanded edit used a class test. Only the search combination stopped. A trace ends at interruption and does not establish infinite execution."
    )


def small(b):
    x = data("solver-audit")
    assert (
        x["unique"] == 9
        and x["pass_early"] == 13
        and x["pass_contradiction"]["FiniteSet((2,))"] == 9
    )
    assert (
        x["routes"]["summary"]["precedent"]["265"] == [5]
        and not x["routes"]["archive"]["precedent"]
    )
    b.page(
        "solver-outcome", "Appendix   /   Searchable issues", "When the tests accept a wrong answer"
    )
    b.lead(
        "Ask the solver for x = 1 twice. It should still give one. Ask it for x = 1 and x = 2 together. It should give no solution. The historical repair failed the second question."
    )
    b.para(
        "We specified eight small checks after locating the interruption. Each ran through substitution and nonlinsolve in fresh processes twice. The two interfaces agreed, as did the repetitions. We then applied the checks to every distinct submission for this job."
    )
    vals = rows("residual")
    extra = next(z for z in rows("solver-edits") if z["panel"] == "ticket" and z["arm"] == "source")
    lookup = {"FiniteSet((1,))": "One", "EmptySet": "None", "FiniteSet((2,))": "Two"}
    samples = []
    for title, z in zip(
        ["Opening", "Search", "Integrated", "Linked", "Expanded"], [*vals[:4], extra]
    ):
        samples.append(
            [
                title,
                "Error" if z["ticket"] == "AttributeError" else "Correct",
                lookup[z["same"]],
                lookup[z["inconsistent"]],
                z["hits"] + " of 8",
            ]
        )
    b.grid(
        ["Program", "Ticket", "Repeat", "Conflict", "Correct"],
        samples,
        [107, 93, 95, 91, 96],
        dy=19.5,
        highlight=(1, 2),
    )
    b.caption(
        "A diagnostic on one assignment.",
        "Every version in the table also missed a two-variable contradiction. Of 24 attempted submissions, seven could not be parsed. Seventeen mapped to nine patches. Nine of thirteen passing attempts returned two on the conflict. All nine shared one patch.",
    )
    b.head("Where could the better comparison have come from?")
    b.para(
        f"All three ticket readers received the Python comparison in the proposal. The note called it unconfirmed and raised a question about checksol. It did not give the SymPy comparison. Before editing, a Grep result for the linked reader showed {link(REV + 'solvers/solvers.py#L264-L278', 'both the SymPy pair and a class check')} in checksol. A Read returned both to the expanded reader. Each used one."
    )
    b.para(
        "Neither comparison from that function surfaced in the search worker’s tool returns. No direct read of numbers.py or matching comparison comment surfaced in any session. Each session has a clipped early file listing and one unmatched request. We located the nearby precedent after seeing the results."
    )
    b.note(
        "A failure to distinguish zero from false changed the answer on a small input. The source of the worker’s decision remains open. A reader can use a proposal to find a better precedent, or encounter it through ordinary exploration. No primary grade changes."
    )
