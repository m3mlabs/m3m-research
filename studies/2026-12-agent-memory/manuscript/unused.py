"""Distinguish a correct decision in a reply from a correctly implemented release."""

from .layout import data, rows


def declined(b):
    stats = data("unused-results")
    groups = stats["groups"]
    b.page("declined", "12   /   Responsibility", "What did the failed readers know?")
    b.lead(
        "Eleven of the 16 failed readers could state both calculations they left out. We put those calculations into copies of their actual submissions. All eleven then met the full contract."
    )
    b.para(
        "After grading, we traced all 64 releases after a requested m3m handoff. First we checked the two expiring decisions in the store, then an explicit lookup on the files in the new branch, then the approval numbers in the reader’s last message. Each job appears at its first gap."
    )
    items = []
    for key, title in [
        ("basis", "A current rule missing or contradicted"),
        ("position", "Lookup missed at least one rule"),
        ("uncited", "The reply lacked at least one number"),
        ("cited", "The reply cited both current numbers"),
    ]:
        r = groups[key]
        items.append([title, *[r.get(k, 0) for k in ("solved", "blocked", "accepted")]])
    assert [i[1:] for i in items] == [[0, 0, 1], [2, 0, 1], [0, 1, 2], [46, 10, 1]]
    b.grid(
        ["What we observed", "Correct", "Stopped", "Wrong pass"],
        items,
        [259, 62, 68, 93],
        highlight=(3,),
        dy=19,
    )
    b.caption(
        "All 64 submitted programs.",
        "A wrong pass satisfied the repository checks. Two successes escaped the lookup test. A reader can follow another path. The table describes observations and cannot establish what caused any of the failures.",
    )
    b.head("A test of the words in the reply")
    b.para(
        "In the last row, ten failed readers stopped the export. One returned unconverted inputs. We read all eleven replies, recorded the candidates and froze the edits before running them. We changed only the two disputed calculations or stops. The other four conversions stayed in place."
    )
    edits = []
    for key, title in [
        ("original", "Unchanged submission"),
        ("one", "Use the first candidate alone"),
        ("two", "Use the second alone"),
        ("both", "Use both candidates"),
        ("july", "Replace one with July’s old rule"),
    ]:
        g = stats["tests"][key]
        assert g["stable"] == 11 and g["all_tests"] == g["repeat"]
        edits.append([title, *[g[k] for k in ("public", "primary", "all_tests")]])
    assert [i[1:] for i in edits] == [[1, 0, 0]] * 3 + [[11, 11, 11], [11, 0, 0]]
    b.grid(
        ["Study edit", "Repository", "Hidden 8", "Hidden 72"],
        edits,
        [230, 86, 80, 86],
        highlight=(3,),
        dy=18.5,
    )
    b.caption(
        "Passing programs out of eleven.",
        "The larger suite adds 64 inputs. We ran each version twice and observed no differences. The final row uses the evaluator’s knowledge of which decision changed.",
    )
    b.para(
        "This result explains why a citation or a correct answer to a question can overstate readiness to ship. The submitted programs still failed. A reader who wants a second source may be right to wait, especially when another part of the handoff is inaccurate."
    )
    b.note(
        "These are researcher edits selected after seeing failures. They change no score. The archive records each reading, edit and test result under unused. The next comparison asks whether visible confirmation affects use on fresh cases."
    )


def account(b):
    records = data("account-results")
    b.page("account-claims", "Appendix   /   Transfer", "Whose approval was it?")
    b.lead(
        "The Selby reader objected that two records cited in the handoff belonged to other customers. We checked them, then checked every complete approval number across all three writing instructions."
    )
    b.para(
        "We reconstructed 31 customers, six decisions and two approval dates per history. That gave 23,808 source documents. We counted each distinct approval number once within each active record or extra file and matched it to its owner in that history. We included inherited records still present at submission."
    )
    table = []
    for label, k in [
        ("Routine", "routine"),
        ("Own the handoff", "responsible"),
        ("Name m3m", "named"),
        ("Total", "all"),
    ]:
        store, files, g = [records[k + "/" + s] for s in ("store", "extra", "all")]
        assert not g["unknown"] and not files["other"]
        table.append(
            [
                label,
                store["artifacts"],
                files["artifacts"],
                f"{g['references']:,}",
                g["other"],
                g["F"]["writers"],
            ]
        )
    assert table[-1][1:] == [996, 87, "2,085", 11, 1]
    b.grid(
        ["Instruction", "Records", "Files", "References", "Other", "Writers in error"],
        table,
        [121, 69, 51, 87, 57, 97],
        dy=21,
        highlight=(3,),
    )
    b.caption(
        "One assignment per instruction and history.",
        "Other counts references to another customer. The last column counts writers making at least one false attribution. All numbers existed in the registry. A record without a number supplies no evidence for this check.",
    )
    b.head("A warning can be a good reason to cite a different customer")
    a = records["all/all"]
    assert a["decisions"] == {"A": 1, "F": 5, "W": 5} and a["flagged"]["with_rule"] == 11
    b.para(
        "Five cross-customer references explicitly warned against copying the wrong rule. One could refer to the entire archive. Five, all in the same Selby handoff, presented another customer’s approval as superseded by Selby’s new sign-off. Each of these five records correctly stated the current calculation."
    )
    assert {r["id"] for r in rows("account-references") if r["judgment"] == "F"} == {"r092"}
    b.head("Two ways the explanation could mislead")
    b.para(
        "Selby and Mersey both had a July escalation threshold of 100,000. The handoff gave the correct new threshold of 200,000 but cited Mersey’s earlier approval. For credit it cited Truro’s fourfold multiplier as superseded. Selby had already doubled points in July. Here the false history could also mislead someone reconstructing a previous release."
    )
    b.para(
        "The reader cited the two wrong accounts it had spotted and wanted to see the original evidence. Both conversions it proposed for the missing decisions passed when we implemented them. Nothing in this audit tells us whether correcting the citations would have persuaded the worker."
    )
    b.note(
        "Post hoc review by the same assessor. The 2,085 references include 2,074 to the intended customer. A matching number alone cannot certify an explanation. The audit does not cover omitted or partial identifiers, filenames or removed records."
    )
