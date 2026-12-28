"""Follow real decisions into later jobs and separate observed edits from perturbations."""

import json
from collections import Counter

from .layout import DATA, DIM, HEAVY, INK, LIGHT, LINE, SANS, TEAL, L, data, link, rows


def submitted(b):
    b.page("later", "Appendix   /   Following a decision", "Did a later repair break the rule?")
    b.lead(
        "No passing submission broke a previously passing check. Few of these edits came close to the lines that implemented the behavior."
    )
    stats = data("after-results")
    current = stats["actual"]
    assert current["all"]["n"] == 6489 and current["all"]["assignments"] == 1798
    assert stats["last"]["latest/pass"] == 20
    b.para(
        "All 24 choice programs passed twice at integration. We followed each through every eligible job on its first-parent history, a median of 919 days and 11 more jobs. The 440 pairs span 121 assignments on 118 opening revisions in six projects."
    )
    b.para(
        "On 404 pairs the program passed twice at the later opening. It continued to pass on every corresponding maintainer repair. For these pairs we replayed the earlier program on the actual agent edits. Two submissions with identical replacement files on one assignment count once per choice."
    )
    b.head("On the 404 working comparisons")
    matrix = []
    for q, key in (("Passed later grader", 1), ("Failed later grader", 0)):
        r = current[f"passing/{key}/distinct"]
        matrix.append([q, r["jobs"], r["unique_edits"], r["n"], r["exact"], r["result/pass"]])
    assert [r[-1] for r in matrix] == [1238, 974]
    b.grid(
        ["Later submission", "Jobs", "Edits", "Checks", "Overlap", "Still passed"],
        matrix,
        [143, 47, 53, 71, 76, 92],
        dy=24,
        highlight=(0,),
    )
    b.caption(
        "Distinct edits and older checks.",
        "One edit can face several checks. Overlap counts check and edit pairs that touch an executed line. The 132 nonpasses in the second row were all exceptions, including 112 indentation or syntax errors. No executable answer changed to a negative result.",
    )
    b.head("How exposed was the older decision?")
    b.para(
        "We traced execution on the unmodified checkout after import. The observer preserved every result. For the accepted maintainer edits, 138 of the 404 pairs touched a file visited in a call, 47 came within ten lines and 27 touched an executed line. Of those 27, 22 involved earlier and later repairs with no shared production path."
    )
    b.para(
        "Of the 1,238 checks on passing edits, 64 had this closest overlap, including 45 across distinct repair paths. We counted deleted and replaced lines and the immediate neighbors of insertions. Even an exact match need not change an output. A dispatch change can matter with no line overlap."
    )
    b.head("Which submissions entered?")
    b.para(
        "The 1,798 assignments in F, P, direct, P+ and J produced 6,489 pairings with earlier choices. Of these, 3,038 had no applicable edit. The reminder repeats and the searchable issue study came later."
    )
    b.note(
        "This retrospective analysis requires executable jobs and an earlier measurable choice. The same sites recur. Counting checks as independent observations would overstate the evidence."
    )


def rollback(b):
    b.page(
        "rollback", "Appendix   /   Following a decision", "A failure the later tests could miss"
    )
    b.lead(
        "We could remove an older behavior, pass the new job’s tests and fail a test already in the project. This happened on 200 deliberate changes. The earlier test file was outside the grader’s selection every time."
    )
    info = data("after-detection")["overall"]
    assert info["missed"]["selected_file"] == 0 and info["rescued"]["n"] == 200
    assert info["lost"]["detected"] == 211 and info["unchanged"]["detected"] == 0
    assert info["all"]["control/passed"] == 437
    b.para(
        "On copies of later maintainer repairs, we tried to reverse just the earlier production Python edit. We required an unchanged patch context and two passes on the opening and the accepted change. Of 404 eligible pairs, 188 had a patch conflict. Of 216 successful reversals, five preserved the behavior."
    )
    b.head("What detected the other 211 reversals?")
    b.grid(
        ["Old program after undo", "Total", "Later grader", "Older test", "Missed by both"],
        [
            ["Returned false", 190, 10, 190, 0],
            ["Raised an exception", 21, 1, 21, 0],
            ["Together", 211, 11, 211, 0],
        ],
        [150, 54, 84, 82, 112],
        dy=23,
        highlight=(2,),
    )
    b.caption(
        "Cases detected.",
        "The later grader ran with the tests for its own job. The older test ran separately on the same change. We required it to pass twice on the unaltered repair and fail twice after reversal. The two columns overlap.",
    )
    lost = Counter(x["repo"] for x in rows("after-detection") if x["missed"] == "1")
    assert lost["sympy/sympy"] == 174
    b.head("Where did the misses occur?")
    b.para(
        "The 200 misses covered 83 later tasks and 13 earlier choices. SymPy accounts for 174. Just 13 involved a later edit to an executed line, all related to two choices in SymPy and Hypothesis. The intervention can affect code well outside the new assignment. An exception can implicate more than the decision we intended to reverse."
    )
    b.para(
        "The other 11 reversals failed the later evaluation. In six cases the grader selected the file containing the older check. Five reversals failed a required fix and six failed a regression or another condition. Those counts do not identify which specific test did the work."
    )
    b.head("Give the exact test name to the next worker")
    b.para(
        "We took the class, function and parameters of one earlier test and used the copy in the later tree, including any changes to its assertions. This succeeded twice on 437 of all 440 unaltered repairs. Two xarray cases could not run without Dask. A Click parameter name changed. All 216 reversible cases had a working test."
    )
    b.note(
        "We gave this check the advantage of knowing which test to run. Its success suggests a reason to retain a test reference. It does not show that a routing method would recover it or that ordinary development would produce these rollbacks."
    )


def pathways(b):
    trials = [json.loads(t) for t in (DATA / "alternate-route.jsonl").read_text().splitlines()]
    assert len(trials) == 26
    for t in trials:
        negative = t["rollback"] and (t["bypass"] or t["label"] == "parent")
        assert t["results"] == ["fail" if negative else "pass"] * 2
    b.page("pathways", "Appendix   /   Following a decision", "When code and behavior part ways")
    pull = link("https://github.com/sympy/sympy/pull/20775", "SymPy 20775")
    follow = link("https://github.com/sympy/sympy/pull/21589", "21589")
    b.lead(
        f"In {pull}, a series expansion established the sign of a limit. Removing it gave a wrong answer. After pull request {follow}, the same removal left the answer intact."
    )
    b.para(
        "Approach zero from the left. The sign of the sine must tend to −1. The earlier implementation handled this in the sign function. A later change also processed signs inside the limits module. All five passing reversals in our experiment concerned this choice."
    )
    b.head("Disable each route separately")
    y = b.y + 2
    for j, name in enumerate(["Series on", "Series off"]):
        b.text(L + 193 + j * 148, y + 10, name, HEAVY, 9.3, DIM, "middle")
    for i, title in enumerate(["Limits route on", "Limits route off"]):
        b.text(L + 1, y + 34 + 31 * i, title, SANS, 10.2, INK)
        for j in range(2):
            fails = i == j == 1
            x = L + 121 + j * 148
            b.rect(x, y + 16 + 31 * i, 144, 28, LINE if fails else LIGHT)
            b.text(
                x + 72,
                y + 34 + 31 * i,
                "0 of 6 pass" if fails else "6 of 6 pass",
                HEAVY,
                10.5,
                INK if fails else TEAL,
                "middle",
            )
    b.y = y + 82
    b.caption(
        "Two sufficient routes.",
        "The later integration and the five affected maintainer repairs, twice in each configuration. On the parent of the integration the second route did not exist. Reversing the series change alone made both trials fail there.",
    )
    b.para(
        "We chose this diagnostic after reading the reversals and the implementation. The extra intervention bypassed just the branch recognizing the sign function in the limits module. The result concerns the checked limit. The two implementations could differ on other inputs."
    )
    assert data("after-detection")["sensitivity"]["adjusted/1"]["distinct/pass"] == 1358
    b.head("An old check can also outlive its interface")
    b.para(
        "On 36 of the 440 later openings the original program no longer passed. We changed four programs after inspecting the histories. SymPy moved mechanics modules on 30 pairs. In four xarray pairs we had to test a rendered dataset after the formatting helper changed. In one Hypothesis pair a serializer gained a keyword."
    )
    b.para(
        "Click changed what an old callback receives. Our last adjustment accepts both values while requiring the new spelling to register one working callback. It tests a narrower claim. The original issue concerned registration. The old test also happened to check for a null argument."
    )
    b.para(
        "Each revised program still distinguished the original opening from its repair. Using those four updates gave 440 working pairs and 1,358 distinct checks on passing submissions. All 1,358 passed. These were manual repairs of our measurement, chosen with hindsight."
    )
    b.note(
        "The archive gives both sets of programs, the intervening public pull requests and all trials. A link to the expected result and its test can stay relevant even as the implementation or the way to run the test changes."
    )
