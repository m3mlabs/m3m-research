"""What was detectable in the selected tests before changing their assertions?"""

from .discussion import source
from .layout import data, rows


def previous(b):
    b.page("opening-tests", "Appendix   /   Feedback", "Would the existing tests have helped?")
    b.lead(
        "In the localized issue study, 18 jobs changed verdict when a handoff arrived. In 12 the existing tests passed both versions of the code. They distinguished the winner in three."
    )
    replay = data("opening-triage-results")
    assert replay["inputs"] == 498 and not replay["repeats"]
    assert replay["uncertain"] == {"no_file": 20}
    assert replay["all"]["assignments"] == 365 and replay["all"]["edits"] == 301
    b.para(
        "We knew the files used in the later evaluation. We restored their contents at the opening, without the maintainer’s test edits. We identified 498 distinct inputs, including the original and accepted versions, submissions and diagnostic edits. Ten had no file to run. We tested the other 488 twice. All repeated states agreed."
    )
    assert replay["opened"]["jobs"] == 112 and replay["strict"]["jobs"] == 98
    assert replay["opened"]["reference"] == {"detected": 14, "pass": 97, "unclear": 1}
    b.para(
        "Two jobs had no such files. On 14 more, tests that passed at opening failed on the maintainer’s fix. We required all selected files, clean exits on both controls and at least one common passing test. This kept 98 jobs, including a Hypothesis fix that changed four passes to skips."
    )
    table = []
    for label, k in [
        ("Handoff and base", "summary_archive"),
        ("Discussion and base", "source_archive"),
        ("Handoff and discussion", "summary_source"),
        ("Changed copy and original", "diagnostic"),
    ]:
        a = replay["strict"]["comparisons"][k]
        scores = a["tests"]
        n = a["n"] - scores["same"]
        fields = [scores.get(x, 0) for x in ("separated", "both_pass", "no_submission")]
        assert n == sum(fields)
        table.append([label, n, *fields])
    b.grid(
        ["Pair", "Split verdicts", "Separated", "Both passed", "No edit"],
        table,
        [174, 84, 78, 85, 61],
        highlight=(0,),
        dy=20,
    )
    b.caption(
        "On the 98 jobs.",
        "We require every original stable pass to survive twice. Separation requires a failing test in both runs of the rejected repair and a pass on the other. The last row uses edits made for diagnosis. Each counts against its own original. Rows overlap.",
    )
    checks = replay["strict"]["comparisons"]["summary_archive"]["choices"]
    assert checks == {"both_pass": 6, "separated": 1, "same": 14}
    vals = [x for x in rows("opening-triage-edits") if not x["change"] and x["number"] == "12"]
    assert len(vals) == 3 and all(x["tested"] == x["held"] == "38" for x in vals)
    b.head("When behavior changed")
    b.para(
        "Within the 98, the base produced 31 unsuccessful repairs. Five triggered an earlier failure. The handoff produced 24 unsuccessful repairs, four with an earlier failure. With the thread, one of 23 failures had that signal and one had no edit."
    )
    b.para(
        f"Of the seven differences on the choice program for handoff versus base, six passed the opening tests both ways. In the {source(12, 'negative series example')}, all 38 old checks passed in all three arms. In the remaining case, the base missed the proposed keyword and broke a separate regression. That failure alone did not name the keyword."
    )
    b.head("How the old tests can mislead")
    b.para(
        f"The other three splits were outside the 98. One had no test file. In one, both versions failed older checks. In {source(95, 'mpmath')}, the baseline passed 15 older tests and failed the repair. The winning code broke two older tests. The maintainer’s accepted change also failed old checks."
    )
    b.note(
        "The fixed readers had no test tool. Other files or a new test might identify the distinction. A green opening suite gives limited information about whether a proposed new behavior is correct."
    )
