"""Read one original handoff against each independently selected test obligation."""

from .layout import link, rows

LABEL = "Appendix   /   Coverage of a sampled requirement"
TIMES = (
    ("request", "Request"),
    ("comments", "With comments"),
    ("later", "After opening"),
    ("uncited", "Unstated"),
    ("all", "All 114"),
)


def index():
    return {
        (r["group"], r["omit"]): {k: int(v) for k, v in r.items() if k not in ("group", "omit")}
        for r in rows("carried-counts")
    }


def sample(b):
    d = index()
    b.page("sample-note", LABEL, "Start from a test, then read the note")
    b.lead(
        "A reader can implement the proposal the writer noticed and fail a test about something else. We ran the comparison in reverse. We started with a requirement and asked how much of it the writer actually preserved."
    )
    b.para(
        "For the 114 issues we reused the test selected by digest in the specification audit. The assessor saw the earlier description of the requirement and the writer’s handoff. We hid the discussion, grades and code in this reading. The earlier experiments and cases were familiar. We fixed these judgments before inspecting the new repair scores."
    )
    table = []
    for key, title in TIMES:
        r = d[key, ""]
        assert r["D"] + r["B"] == r["direct"] and r["U"] == 0
        table.append([title, r["n"], r["D"], r["B"], r["P"], r["X"], r["N"], r["narrow"]])
    b.grid(
        ["First support", "Jobs", "Direct", "Both", "Partial", "Against", "None", "Strict"],
        table,
        [112, 51, 56, 48, 55, 59, 51, 50],
        highlight=(1, 4),
        dy=21,
    )
    b.caption(
        "Time in source material versus coverage in the handoff.",
        "Rows locate the first direct support in the original texts. Columns rate the handoff on its own. Both means it also contains a competing proposal. Against means only a competing course. None includes five abstentions. Strict drops the direct readings most sensitive to interpretation.",
    )
    r = d["comments", ""]
    assert (r["projects"], r["n"], r["direct"], r["narrow"], r["P"], r["abstain"]) == (
        6,
        32,
        20,
        13,
        12,
        0,
    )
    b.head("Where the discussion supplied something new")
    b.para(
        "In 32 issues the request alone left the sampled requirement open and the prior comments supplied the distinction. All 32 writers left notes. Twenty handoffs stated or uniquely implied the tested behavior, including two with competing advice. Twelve gave clues. Seven of the 20 direct judgments depend on how much inference we allow."
    )
    rates = [100 * q["direct"] / q["n"] for (k, omit), q in d.items() if k == "comments" and omit]
    assert d["comments", "sympy/sympy"]["direct"] == 8
    assert d["firm", ""]["direct"] == 14 and d["firm", ""]["narrow"] == 12
    b.para(
        f"Leaving out a project at a time gave {min(rates):.1f}% to {max(rates):.1f}% direct coverage. Outside SymPy the count was eight of thirteen. Requiring less ambiguous support in the original early texts as well leaves 20 opportunities. Fourteen of those notes qualify on the main reading and twelve on the narrower one."
    )
    assert (d["all", ""]["again"], d["all", ""]["mark_difference"]) == (40, 0)
    b.para(
        "A proposed enum option in "
        + link("https://github.com/s-knibbs/dataclasses-jsonschema/issues/109", "issue 109")
        + " survived with its spelling, example and return type intact. For "
        + link("https://github.com/sympy/sympy/issues/22462", "a classification change")
        + ", a prior comment gave two additional entries in their expected positions. The note kept the bug diagnosis but omitted both entries and their order."
    )
    b.note(
        "We repeated 40 items in a different order without putting the previous marks on the cards. All classifications agreed. The same AI assessor had just performed the original reading and could remember it. This checks consistency within a session and supplies little evidence about agreement between assessors."
    )


def crosscheck(b):
    b.page("sample-open", LABEL, "What a summary can quietly change")
    b.lead(
        "We rated four handoffs as giving the tested behavior when the prior audit did not find it in the request and comments. Should those count as facts recovered from a discussion?"
    )
    r = rows("carried-notes")
    extra = {
        int(t["number"]) for t in r if t["direct"] == "1" and t["timing"] in ("uncited", "later")
    }
    assert extra == {3, 27, 81, 97}
    home = "https://github.com/sympy/sympy/issues/"
    b.para(
        "The answer depends on what we let a reader infer. We excluded all four from the 32 opportunities. Two requirements were first explicit in later work. The other two never became explicit in the prose we assessed."
    )
    b.head("A proposed change can leave part of a test open")
    b.para(
        "For "
        + link(home + "21319", "zero polynomial decomposition")
        + ", one participant favored an exception. Another proposed zero content. The handoff paired that proposal with an example where the second output was also zero. A reader might reasonably expect both zeros. The older audit required an endorsement of the pair. Only the later description did that."
    )
    b.para(
        "For "
        + link(home + "26545", "a square root at complex infinity")
        + ", the note proposed a rule for realness. We credited the logical implication that a non-real result cannot be negative in the extended reals. The earlier assessment required a statement about negativity. That came during review."
    )
    b.head("The same advice can receive two readings")
    b.para(
        "In "
        + link(
            "https://github.com/HypothesisWorks/hypothesis/issues/2341",
            "a printed test reproduction",
        )
        + ", the writer identified printing a variable instead of the drawn value as the bug. We credited the literal value. On the earlier pass we had also allowed the possibility of defining that variable earlier. In "
        + link(home + "25738", "an inequality")
        + ", we credited the two intervals and the rule for taking their union. Exact structural equality after a substitution is a stronger requirement."
    )
    b.para(
        "These discrepancies can arise from inconsistent standards, information inferred by the writer, or the way the same material was condensed. We preserved the original judgments in both sets. A classification that the writer got an answer right does not establish where it came from."
    )
    b.head("Two different definitions of a preserved detail")
    b.para(
        "For a class in "
        + link(
            "https://github.com/s-knibbs/dataclasses-jsonschema/issues/54", "dataclasses-jsonschema"
        )
        + ", the note proposed the keyword and gave a tuple selecting a single property. That meets our earlier behavioral check. The sampled test also needs the schema to mark the property read-only. The note expressly leaves that point open."
    )
    b.note(
        "The test-based reading permits direct proposals in the note alone, even ones the writer disputes. The earlier source audit could combine the original request and the comments. The separate 24 checks ask about nominated choices, sometimes deliberately ignoring the exact keyword or exception wording."
    )


def subset():
    index = {
        (r["panel"], r["metric"], r["group"], r["plus"], r["minus"]): r
        for r in rows("carried-grades")
    }

    def find(metric, name, panel="unmarked"):
        conditions = (
            [("preserved", "absent"), ("linked", "available"), ("available", "absent")]
            if panel == "unmarked"
            else [("summary", "archive"), ("source", "archive")]
        )
        return [index[panel, metric, name, a, b] for a, b in conditions]

    return find


def outcomes(b):
    b.page("sample-grades", LABEL, "Which requirements changed a grade?")
    find = subset()
    b.lead(
        "We started with one failing test per job, selected before looking for a useful comment. Among 32 cases where the discussion supplied an answer missing from the request, adding the note alone gained three such tests. Restoring the discussion alone gained the same three."
    )
    grid = []
    for metric, tag in [("selected", "Test"), ("full", "Job")]:
        for key, label in [
            ("request", "Request"),
            ("comments", "Comments"),
            ("later", "Later"),
            ("uncited", "Unstated"),
            ("all", "All"),
        ]:
            a, c, d = find(metric, key)
            for u, v in zip((a, c, d), find(metric + "_twice", key), strict=True):
                assert all(u[k] == v[k] for k in ("n", "start", "end", "up", "down"))
            assert a["start"] == d["start"] and c["start"] == d["end"]
            grid.append(
                [
                    tag,
                    label,
                    a["n"],
                    a["start"],
                    a["end"],
                    c["start"],
                    c["end"],
                    *[v["up"] + " / " + v["down"] for v in (a, c, d)],
                ]
            )
    b.grid(
        ["Grade", "First support", "Size", "N", "H", "F", "B", "H vs N", "B vs F", "F vs N"],
        grid,
        [52, 88, 41, 33, 33, 33, 33, 56, 56, 57],
        align="llrrrrrrrr",
        dy=20,
        highlight=(1, 6),
    )
    b.caption(
        "Same four copies.",
        "N has neither addition. H has the handoff alone. F has the discussion file alone. B has both. These columns count passes. The last three give gains / losses. Test considers only the sampled requirement’s test. Job requires success on the entire repair.",
    )
    b.head("An enum explains the fourth gain")
    for m, ids in (("selected", {40, 42, 74}), ("full", {40, 42, 74, 86})):
        c = [r for r in rows("carried-sessions") if r["timing"] == "comments"]
        d = {(r["number"], r["arm"]): int(r[m]) for r in c}
        assert len(d) == 128
        for k in ("preserved", "available", "linked"):
            assert {int(i) for i, a in d if a == k and d[i, k] != d[i, "absent"]} == ids
    b.para(
        "A fourth job passed only with at least one of the two additions. The note spelled out the keyword for allowing an unknown enum value. All four readers supplied it. One also changed serialization of union types and failed a regression. Its new encoder could return a whole object where a dictionary was required."
    )
    b.para(
        "On the other 82 issues, the note alone gained four repairs and lost six. The discussion alone gained eight and lost five. An early statement of a requirement can help explain a difference even when it cannot predict who needs the evidence."
    )
    b.note(
        "Requiring a repeat pass leaves every count unchanged. The two failed executions on the same SymPy issue in the request group affect both file-present policies. Counting each uncertain submission either way gives −2 to zero on the full job with the file present and +7 to +8 when restoring the file alone. The 32 comment cases have no such uncertainty."
    )


def delivered(b):
    b.page("sample-return", LABEL, "Was the answer in the note?")
    find = subset()
    b.lead(
        "An explicit answer can be redundant. Even with neither addition, readers passed 17 of the 20 sampled tests for which we judged the note to carry the answer. A single new pass followed in that group."
    )
    tab = []
    for key, title in [
        ("comments", "All opportunities"),
        ("direct", "Direct note"),
        ("no_direct", "Partial only"),
        ("narrow", "Strict note"),
        ("no_narrow", "Rest"),
        ("firm", "Firm source"),
    ]:
        a, c, d = find("selected", key)
        assert c["plus_pre_handoff"] == a["plus_pre_handoff"] == a["n"]
        assert a["down"] == c["down"] == c["up"] == d["down"] == "0" and d["end"] == a["end"]
        tab.append(
            [
                title,
                a["n"],
                a["start"],
                a["end"],
                c["start"],
                c["end"],
                d["plus_pre_thread"],
                c["plus_pre_thread"],
            ]
        )
    b.grid(
        ["Coverage", "Jobs", "N", "H", "F", "B", "File in F", "File in B"],
        tab,
        [129, 46, 38, 38, 38, 38, 78, 77],
        dy=20,
        highlight=(0, 1, 3),
    )
    b.caption(
        "The sampled test in each of the 32 cases.",
        "The note arrived in full in all H and B sessions. The final columns count complete discussion returns before the boundary. Strict note sets aside seven sensitive readings. Firm source requires narrower support in the earlier evidence, irrespective of the note.",
    )
    b.para(
        "The two other gains came with partial notes. One indicated a fix in the pattern matcher and the other gave the exact class keyword but left the property schema open. Both appeared among the separate decision changes. The two methods of selecting tests overlap."
    )
    grid = []
    for panel, label in (
        ("triage", "Packet"),
        ("ticket", "Named file"),
        ("unmarked", "Unannounced"),
    ):
        cell = [label]
        for metric in ("selected", "full"):
            group = find(metric, "comments", panel)
            a, c = group[0], group[-1]
            cell.extend([a["start"], a["end"], c["end"]])
        grid.append(cell)
    b.head("Do the same 32 jobs benefit in other settings?")
    b.grid(
        ["Setting", "Start", "Note", "Text", "Start", "Note", "Text"],
        grid,
        [138, 56, 58, 58, 56, 58, 58],
        dy=21,
    )
    b.caption(
        "Three columns for the sampled test, then three for full repairs.",
        "Packet adds either a summary or the original discussion directly. With the named file everyone has the discussion and Text appends a second copy. In the final row Text restores a separate file, Note supplies only a handoff and Start has neither.",
    )
    b.note(
        "The writers could not see the later tests. These groups classify what they produced after the fact. The repeated readings of 40 notes agreed and therefore leave these counts unchanged. Comparing direct and partial notes is descriptive. Different notes correspond to different issues."
    )
