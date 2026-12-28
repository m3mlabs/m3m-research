"""Following a candidate test from a net change to a measured regression."""

from .layout import HEAVY, INK, LIGHT, TEAL, L, data

METHODS = [
    ("path", "Production path"),
    ("lines_first", "Blame, leading exact"),
    ("lines_five", "Blame, five exact"),
    ("lines", "Blame, all exact"),
    ("context_five", "Blame, top five nearby"),
    ("recent", "Recent file history"),
    ("search", "Nearby and recent"),
    ("m3m", "m3m review"),
    ("m3m_new", "Only new alerts"),
    ("search_m3m", "Nearby, recent and m3m"),
    ("lines_five_m3m", "Five exact and m3m"),
]


def table(b, groups):
    outcomes = []
    for k, label in METHODS:
        v = groups["missed"][k]
        outcomes.append(
            [
                label,
                f"{v['changes']:,}",
                v["target_file"],
                v["target_function"],
                v["target_detected"],
                groups["missed_other"][k]["target_detected"],
            ]
        )
    b.grid(
        ["Inspect", "Commits", "File", "Function", "Indexed", "Other repos"],
        outcomes,
        [157, 64, 48, 70, 66, 77],
        dy=20.4,
        highlight=(3, 7),
    )
    b.caption(
        "All 200 deliberate losses the later grader missed.",
        "Commits sum the lengths of candidate lists. The next three columns count lists containing the old test file, its function or the originating revision. The last column restricts the indexed result to the 26 cases outside SymPy.",
    )


def volume(b, groups):
    schedules = []
    for k, label in [("all", "All earlier decisions"), *METHODS]:
        row = [label]
        for group in ("control", "submission"):
            v = groups[group][k]
            row.extend([f"{v['functions']:,}", f"{v['selectors']:,}", v["with_checks"]])
        schedules.append(row)
    y = b.y
    for offset, title in ((160, "121 maintainer repairs"), (321, "370 passing submissions")):
        b.rect(L + offset, y, 161, 22, LIGHT)
        b.text(L + offset + 80.5, y + 14, title, HEAVY, 9, TEAL, "middle", limit=155)
    b.text(L + 5, y + 14, "Proposed review", HEAVY, 9, INK)
    b.y += 22
    b.grid(
        ["Test candidates", "Funcs.", "Tests", "Edits", "Funcs.", "Tests", "Edits"],
        schedules,
        [160, 59, 53, 49, 59, 53, 49],
        dy=20,
        highlight=(4, 8),
    )
    b.caption(
        "Review burden on changes that passed.",
        "Functions count distinct candidates from each list of commits. Tests count scheduled names with the index. Edits count patches with at least one such name. An earlier test can already be in the later grader.",
    )


def find(b):
    d = data("test-routing")
    groups = d["groups"]
    b.page("find-test", "Appendix   /   Following a decision", "Could a reviewer find that test?")
    b.lead(
        "The reversal experiment gave the evaluator the exact test name. How close could a reviewer get from just the proposed change and the project’s earlier work?"
    )
    b.para(
        "We combined each of the 216 reversals with its maintainer repair as a single patch on the original opening. We left out the new tests. Review saw only the combined edit. Each earlier pointer identified an integration and asked the reader to check its tests."
    )
    table(b, groups)
    b.para(
        "All 211 lost behaviors, including the 11 the later grader caught, had a lead to the exact function from both m3m and attribution of all replaced or deleted lines. For the 200 in the table, m3m added one originating revision to the five leading exact matches and 20 to the combined nearby and recent list."
    )
    b.para(
        "For each earlier commit, we listed the Python test files it changed and the test functions with at least one line added or replaced. A different commit could also point to that file or function. Neither result guarantees the right test would run."
    )
    b.para(
        "We then gave every method the same hypothetical index from earlier integrations to the exact test names. If a list contained the right integration, we credited the detection verified twice in the earlier experiment. Real pointers in this study did not carry that index."
    )
    b.note(
        "Git attributes lines to their last change along the first-parent history. Exact considers only deleted or replaced lines. Nearby adds ten lines on either side of each edit and takes five commits. Rank by number of lines, breaking ties by commit ID. Recent takes five changes per touched file."
    )


def burden(b):
    d = data("test-routing")
    audit = d["audit"]
    assert audit["distinct"] == 667 and audit["commits"] == 1454
    assert audit["drift_mismatch"] == audit["review_mismatch"] == 0
    assert audit["eligibility"] == {
        "pending": {"unavailable": 36, "conflict": 104},
        "quiet": {"conflict": 84, "preserved": 5, "lost": 211},
    }
    b.page("test-burden", "Appendix   /   Following a decision", "What would the reviewer read?")
    b.para(
        "The five panels supplied 370 distinct passing submissions. Forty reproduced the maintainer’s change. We kept the two groups separate. We counted candidate functions once per patch and kept the names suggested by an index separate from these candidates."
    )
    volume(b, d["groups"])
    b.head("An important selection effect")
    b.para(
        "All 216 reversals that applied concerned decisions without prior drift warnings. Of the 140 decisions with a warning at the later opening, 36 had an unusable check and 104 had a patch conflict. Among 300 without a warning, 84 had a conflict. This diagnostic systematically misses older work already affected by drift."
    )
    b.para(
        "An exact rollback tends to touch precisely the material the original writer changed. It gives Git and m3m a much easier problem than recognizing the same assumption in a different file. Neither the rollback rate nor the review hit rate estimates how often future workers would make these errors."
    )
    b.note(
        "We ran the study build of m3m 0.1.2 with a local store and the installed 0.1.2 client with a temporary service on this machine. Both reported identical prior drift and review alerts on all 667 distinct job and edit pairs. The comparison covers these commands and states."
    )


def catalog(b):
    groups = data("test-curation")
    g = groups["missed"]
    assert g["lines"]["functions"] == 23543 and g["lines_catalog"]["functions"] == 308
    assert data("test-routing")["audit"]["tests"] == dict(parsed=7597, deleted=142, SyntaxError=117)
    b.page("catalog", "Appendix   /   Following a decision", "What made the lists short?")
    b.lead(
        "A single old commit can touch hundreds of tests. The advantage of the linked records in this example came from restricting which commits counted."
    )
    b.para(
        "After seeing the long lists, we gave Git a catalog containing the same earlier decisions available to m3m. We kept each matching commit and inspected its diff. Even without an index of test names, the catalog removed most candidate functions."
    )
    cases = []
    for k, label in [
        ("lines", "All exact Git matches"),
        ("lines_catalog", "Git within catalog"),
        ("path", "Original production path"),
        ("m3m", "m3m review"),
        ("lines_common", "Git and m3m agree"),
    ]:
        v = g[k]
        assert v["target_function"] == v["target_detected"] == 200
        cases.append(
            [
                label,
                v["changes"],
                f"{v['functions']:,}",
                int(v["median"]),
                f"{v['maximum']:,}",
                v["selectors"],
            ]
        )
    b.grid(
        ["Policy", "Commits", "Functions", "Median", "Max.", "Indexed"],
        cases,
        [158, 67, 75, 62, 50, 70],
        dy=23,
        highlight=(1, 3),
    )
    b.caption(
        "Test lists for the 200 hidden losses.",
        "Every row included the target function in every case. Median and maximum describe functions per patch. Indexed counts the exact test names a separate catalog would schedule. The numbers describe candidates, with no timing assumption.",
    )
    b.para(
        "On 370 successful submissions, restricting exact Git matches to the catalog reduced the total from 29,848 function candidates to 19. The m3m list contained 86. Requiring agreement between the two methods left six. This last filter kept all targets on the artificial reversals."
    )
    b.head("Why not always require agreement?")
    b.para(
        "In the larger release calendar, m3m surfaced eleven decisions to reconsider beyond even the nearby Git matches. An intersection would discard those. A deliberate rollback returns to the site of an old edit. A new feature can introduce a use in a place the original author never edited."
    )
    b.para(
        "The catalog is selective. To enter it, a decision needed a public discussion, a calibrated test and a later repair. A real team would need a way to choose entries at the time of the first change. Neither the size of a real catalog nor the workload of maintaining one is known."
    )
    b.note(
        "We inspected 1,454 distinct historical commits. Of 7,856 changes to Python test files, 142 deleted the file and 117 could not be parsed in the study runtime. We counted those files but no functions from them. Parsing succeeded for all test changes in the catalog."
    )
