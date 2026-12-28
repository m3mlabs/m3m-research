"""How often does the same implementation choice appear again?"""

from collections import Counter

from .layout import rows

CHOICES = [
    ("8", "xarray", "Call an inline renderer"),
    ("14", "SymPy", "Change the operation count"),
    ("17", "SymPy", "Fold the nested expression"),
    ("2", "Hypothesis", "Keep an unresolved reference"),
    ("3", "Hypothesis", "Report selected invariant checks"),
    ("6", "Hypothesis", "Keep one endpoint for beta"),
    ("12", "SymPy", "Accept a reversed argument pair"),
    ("18", "SymPy", "Supply base class methods"),
]


def cases(b):
    splits = rows("repeat-cases")
    records = {r["case"]: r for r in splits}
    assert len(splits) == 33 and len(records) == 19
    counts = Counter(r["relation"] for r in splits)
    assert counts == {"Shared": 19, "Separate": 1, "None": 6, "Open": 5, "Different": 2}
    assert [r["case"] for r in splits if r["relation"] == "Different"] == ["11", "15"]
    assert {k for k, r in records.items() if r["choice"] != "na"} == {k for k, _, _ in CHOICES}
    b.page("repeat-cases", "Appendix   /   Repeated repairs", "Which choices came back?")
    b.lead(
        "In eight of the 107 jobs the same side won at least two of three fresh pairs. We saw the same specific distinction between the passing and failing edits each time in five of those jobs."
    )
    name = {"1": "Note", "-1": "Base", "0": "Tie", "N": "Note", "B": "Base", ".": "Tie"}
    table = []
    for k, project, choice in CHOICES:
        r = records[k]
        table.append(
            [
                project + " " + r["id"].rsplit("-", 1)[1],
                name[r["initial"]],
                *[name[s] for s in r["winner"]],
                "Yes" if r["choice"] == "same" else "No",
                choice,
            ]
        )
    b.grid(
        ["Project and PR", "First", "1", "2", "3", "Same", "Winning behavior"],
        table,
        [93, 42, 35, 35, 35, 44, 198],
        align="lrrrrrl",
        size=8.9,
        dy=19,
        highlight=(0, 1, 2),
    )
    b.caption(
        "Which reader passed?",
        "First is the original comparison. The next three columns give the fresh winners. Same asks about a specific code choice in those wins. The winning SymPy edits varied in how they counted operations or folded branches. The single judge saw the edits and scores.",
    )
    b.head("A helpful change in focus")
    b.para(
        "The xarray issue asked to show units in an overview. In four attempts the base reader changed display labels. With the note the reader always called a hook for custom array formatting with the remaining width. The author named the right dispatcher and the width rule but incorrectly described an earlier backend. Neither prompt gave the hook’s name."
    )
    b.para(
        "Our earlier intervention confirmed that the width mattered. It remains possible that the note simply directed attention to the dispatcher, and that the model knew or guessed the interface. The two other notes with three fresh wins also contained an error or an unsupported claim."
    )
    b.para(
        "Losses also recurred. In Hypothesis 4298 the note reader repeatedly changed a shared distribution and broke a second caller. The base reader kept the callers separate."
    )
    b.head("All 33 changes in verdict")
    b.para(
        "Nineteen pairs treated the previously identified point alike. One failed elsewhere. Six had no point and five were ambiguous, including the three xarray pairs. Two turned on the point itself. The note lost both. One omitted the expected expression. One showed the order of two arguments but left out the error type for reversing them."
    )
    b.note(
        "We selected this inspection after seeing the grades. The verdict held on retest in all 33 pairs. In Hypothesis 2366 individual failed checks varied. The repeat-cases table gives both patch hashes, the earlier point and the explanation. We cannot infer intent from code."
    )
