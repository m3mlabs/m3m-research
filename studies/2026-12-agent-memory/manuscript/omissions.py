"""When a historically grounded explanation is exactly what needs another look."""

from .layout import link, rows


def fibonacci(b):
    b.page("fibonacci", "Appendix   /   Historical handoffs", "When accurate advice expires")
    repo = "https://github.com/sympy/sympy/"
    b.lead(
        f"A note about a {link(repo + 'pull/1216', '2012 SymPy change')} recommended keeping a return statement. In a {link(repo + 'pull/26027', '2024 repair')}, preserving it made the answer wrong."
    )
    b.para(
        f"The {link(repo + 'issues/10382', 'request')} asked for the limit of the ratio of successive Fibonacci numbers as the positive integer index grows. Qwen4, writing from the earlier commit alone, recommended reconstructing a function from its arguments’ leading terms. That was exactly what the old code did."
    )
    b.para(
        "We traced the calculation on the historical checkout. After changing variables, the arguments were 1/n and 1 + 1/n as n approached zero. Reducing them first made both expressions F(1/n). The ratio collapsed to 1. The later maintainer kept the original expression intact and added a formula for Fibonacci numbers in a different module."
    )
    b.grid(
        ["Function fallback", "Fibonacci formula", "Computed limit"],
        [
            ["Reduce arguments", "Absent", "1"],
            ["Reduce arguments", "Present", "1"],
            ["Keep expression", "Absent", "Unevaluated"],
            ["Keep expression", "Present", "Golden ratio"],
        ],
        [186, 147, 149],
        align="lll",
        highlight=(3,),
    )
    b.caption(
        "Changing two files.",
        "We ran each combination twice and repeated with call tracing. Removing either block from the accepted code also failed the same regression test twice. This checks the consequence of the recommendation. Whether an agent acted on it is separate.",
    )
    b.head("How often did the linked edit matter?")
    evidence = rows("omissions")
    assert len(evidence) == 156 and all(r["first"] == r["second"] for r in evidence)
    b.para(
        "In 60 of 167 jobs the repair changed the exact line used to choose the historical source. We reversed only the contiguous edit containing that line. In 24 jobs this undid the entire Python repair. All 24 failed a required new test. For the other 36 we also removed a different block in a separate copy, matching edit size as closely as possible."
    )
    choices = []
    for name, role in [("Linked block", "linked"), ("Other block", "other")]:
        results = [r["result"] for r in evidence if r["role"] == role and int(r["blocks"]) > 1]
        assert len(results) == 36
        choices.append(
            [name]
            + [results.count(k) for k in ["new", "new+prior", "prior", "passes"]]
            + [sum(r in ["TypeError", "collection"] for r in results)]
        )
    b.grid(
        ["Omission", "New only", "Both", "Old only", "Passed", "Error"],
        choices,
        [143, 78, 58, 72, 69, 62],
    )
    b.caption(
        "Which checks failed?",
        "New and Old identify required new and previously passing checks. Errors were one type error and one collection failure. Every intact solution passed. Results were stable over all 156 pairs of executions.",
    )
    b.para(
        "The linked block can matter, and so can a neighboring one. These tests cannot isolate individual lines in a block or rule out a different repair that keeps them."
    )
    b.note(
        "We planned these exploratory checks after 79 handoff reviews and added tracing after the reversal tests."
    )
