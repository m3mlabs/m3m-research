"""The same fixed public window supplied with a prior commit or its summary."""

from .figures import point, result
from .layout import diff, rows


def repairs(b):
    b.page("linked", "14   /   Earlier commits", "Seven repairs gained, seven lost")
    q = result("strong")
    assert [q["arms"][a]["resolved"] for a in ["archive", "summary", "source"]] == [117, 117, 114]
    assert q["distinct"] == {"changes": 0, "n": 397, "second": 397}
    b.lead(
        "Could a short explanation do better than a pointer? We gave Opus a Qwen4 handoff on an earlier change touching the code. Across 167 historical repairs, Opus passed 117 with the note, 117 with the base packet alone and 114 with the earlier commit excerpt."
    )
    b.para(
        "We located the repair in advance. Every reader saw the issue, numbered code windows and search results over earlier work. Git attribution picked one earlier change. The writer saw only its excerpt. The reader received one prompt and returned an edit. This isolates delivery, with no opportunity to search further."
    )
    x, y = [point("strong-" + arm) for arm in ("archive", "source")]
    z = q["questions"]["source_vs_archive"]["resolved"]
    cases = []
    for label, r in [("Note vs base", x), ("Note vs commit", y), ("Commit vs base", z)]:
        cases.append(
            [
                label,
                r["gained"],
                r["lost"],
                r["tied"],
                diff(r["mean"], 2),
                f"{diff(r['lower'], 2)} to {diff(r['upper'], 2)}",
            ]
        )
    b.grid(
        ["Comparison", "Gain", "Loss", "Tie", "Net, pp", "Interval, pp"],
        cases,
        [132, 53, 52, 48, 70, 127],
        highlight=(0,),
    )
    b.caption(
        "Table 6.",
        "A gain is a passing repair only on the left. Paired 97.5% intervals for the two note comparisons and 95% for the descriptive last row. Each row uses the same 167 jobs. Exact paired p-values were 1.000, 0.581 and 0.607 respectively.",
    )
    b.head("How large an average gain is still plausible?")
    b.para(
        "Both paired intervals lie inside the prespecified range of -10 to +10 points. A gain of three points over the base remains plausible, as does harm of that size. With a conservative bound covering all 16 comparisons together, the interval against the base widens to -10.19 to +10.19. The result applies to this reader and task mix."
    )
    b.para(
        "We counted 104 tasks resolved in all three conditions and 42 resolved in none. In 112 tasks the note and base produced different edits. On 98 of those the verdict stayed the same. Fresh answers can vary even when an input is repeated. A different edit by itself tells us little about what an agent learned."
    )
    b.head("How often could the note provide a missing fact?")
    b.para(
        "Review of the earlier excerpts found 133 useful points already visible to the reader. Only two excerpts had a clear additional detail. One reached a note. Neither job passed in any arm. On this measure the best possible gain through a clearly transmitted new point was one job in 167. A reminder of an existing rule could still help."
    )
    b.note(
        "Public P+. Of 501 assigned cells, 12 saved an identical call when the writer abstained. All 397 distinct applicable edits received the same grade on recheck. Decision coding is retrospective, with these model grades concealed during the initial review."
    )


def mixture(b):
    b.page("mix", "Appendix   /   Earlier commits", "Results depend on the project mix")
    q = result("strong")
    v = q["questions"]["summary_vs_archive"]
    trials = rows("strong-repairs")
    by = {(r["id"], r["arm"]): int(r["resolved"]) for r in trials}
    project = {r["id"]: r["project"] for r in rows("note-review")}
    b.lead(
        "SymPy accounts for 77 of 167 jobs and five of the seven improvements with the note. Outside it, the base solved 61 of 90 jobs and the note solved 57. Equal project weights give a difference of -2.10 points across the eight projects."
    )
    items = []
    for name, r in sorted(v["project"].items(), key=lambda pair: -pair[1]["n"]):
        ids = [k for k in project if project[k] == name]
        assert len(ids) == r["n"]
        label = {"sympy": "SymPy", "hypothesis": "Hypothesis", "click": "Click"}.get(
            name.split("/")[1], name.split("/")[1]
        )
        items.append(
            [label, len(ids)]
            + [sum(by[k, a] for k in ids) for a in ("archive", "source", "summary")]
            + [r["gained"], r["lost"]]
        )
    b.grid(
        ["Project", "Jobs", "Base", "Commit", "Note", "Gain", "Loss"],
        items,
        [147, 51, 52, 71, 53, 55, 53],
        dy=19,
        highlight=(0,),
    )
    b.caption(
        "Repairs passing all checks.",
        "Gains and losses compare the note with the base. Removing a single project in turn yields estimates from -4.44 to +1.46 percentage points. Without SymPy, the 97.5% interval runs from -11.57 to +2.68. Small projects have little influence on the task-weighted figure.",
    )
    b.head("Task selection and record quality")
    b.para(
        "On the 59 jobs in the earlier queue we observed two gains and five losses. On the other 108 we saw five gains and two losses. Restricting to the 152 jobs with the entire reference edit in view gave six gains and seven losses. The 165 jobs calibrated on the first attempt included all 14 disagreements."
    )
    b.para(
        "Gains matched losses within each support rating. There was one of each among 18 fully supported notes, four of each among 99 with an overstatement and two of each among 38 with an error. On the 60 jobs actually changing the nominated line, there were three of each."
    )
    b.head("Cost of a single reading")
    ref = v["per_task_all_copies"]["reference"]
    assert round(ref["mean"]) == 224 and round(ref["treatment_observed"]) == 11668
    b.para(
        "The base averaged 11,444 input-equivalent tokens per reader. The note used 11,668, an increase of 224 with a paired 95% interval from -224 to +673. The commit used 12,046. The note saved 378 units against that alternative, with an interval from a saving of 911 to an increase of 155. The 166 local writers used 67,559 input and 42,638 generated tokens separately."
    )
    b.note(
        "All arms are costed as deployed, including the 12 identical prompts. The actual 489 calls used 978 fresh input, 2,791,384 cache creation and 449,906 output tokens. The client reported zero cache reads."
    )
    b.note(
        "The independent-job bound at 97.5% is -8.30 to +8.30 points against the base and -5.98 to +10.08 against the commit. Flipping whole projects gives two-sided tails of 1.000 and 0.875 respectively. Repeated repairs from the same history could also share other sources of error."
    )
