"""One checkable old decision. Keep the review experiment conditional on this case."""

from .layout import DIM, HEAVY, INK, LIGHT, MONO, SANS, TEAL, WARM, L, R, data, link, rows


def cite(n):
    kind = "issues" if n in (4058, 4880) else "pull"
    return link(f"https://github.com/argoproj/argo-workflows/{kind}/{n}", f"#{n}")


def schematic(b):
    y = b.y + 4
    b.text(L, y + 9, "An internal hyphen becomes the first character", HEAVY, 10, INK)
    b.text(R, y + 9, "CREATOR LABEL", MONO, 8.4, DIM, "right")
    y += 21
    for i, (name, prefix, label, col) in enumerate(
        [
            ("Input", "a-", "64 characters", INK),
            ("After the cut", " -", "Invalid", WARM),
            ("After a final trim", "  ", "Valid", TEAL),
        ]
    ):
        yy = y + i * 29
        b.text(L, yy + 16, name, SANS, 9.4, INK, limit=90)
        for j, c in enumerate(prefix):
            if c.isspace():
                continue
            x = L + 96 + j * 26
            b.rect(x, yy + 1, 23, 22, WARM if c == "-" else INK)
            b.text(x + 11.5, yy + 16, c, MONO, 12, "#FFFFFF", "middle")
        b.rect(L + 148, yy + 1, 251, 22, LIGHT)
        b.text(L + 273.5, yy + 16, "62 copies of z", MONO, 10, TEAL, "middle")
        b.text(R, yy + 16, label, HEAVY, 9, col, "right")
    b.y = y + 87


def history(b):
    b.page("argo", "07   /   Upkeep on public projects", "Why the order of two lines mattered")
    b.lead(
        "A new test passed. The previous test kept passing. Yet the old problem could happen again. Argo Workflows left a particularly clear example of why a future reader might need the reason for a line of code."
    )
    b.para(
        f"Argo stored a creator label with a limit of 63 characters. For long inputs, it kept the end. In December 2020 an earlier report {cite(4058)} led to a fix {cite(4643)}. Once the program took the last 63 characters, it removed leading hyphens. The test gave it 63 hyphens and a final letter. Only the letter should survive."
    )
    b.para(
        f"In January another report {cite(4880)} called for broader punctuation handling. The change {cite(4881)} cleaned both ends first. That passes the old example because every hyphen in that example was already at the start. But put one letter before the hyphen and the operations give different answers."
    )
    schematic(b)
    b.caption(
        "Reproduced on historical source.",
        "The first letter protects the internal hyphen during the initial cleanup. Shortening drops that letter. The integrated helper then returns a label starting with punctuation.",
    )
    b.head("What could have carried the reason forward?")
    b.para(
        "The later issue itself showed a possible implementation that retained the final check. The checkout still contained the line. Search could recover its origin. The missing step was to recognize that shortening can create a new boundary, even on a clean input."
    )
    b.para(
        "A note could make the dependency explicit and point to the history. An executable test using the 64-character example would do more. It would distinguish both implementations automatically. A note that said only to strip punctuation could easily be read as support for either version."
    )
    b.para(
        "The linked reference surfaced both on a read and during review, even though the line had moved. Our local writer skipped this release. When we supplied the reason ourselves, Qwen4 never both demonstrated this failure and accepted the correction in 160 paired trials. Appendix I traces a surprising weakness in the score."
    )
    b.note(
        "We chose this case after examining the review queues. It demonstrates a historical behavior in an isolated function. We have no evidence here of user impact, a production incident or the current state of the product."
    )


def evidence(b):
    b.page("argo-data", "Appendix   /   A public decision", "A reproducible boundary check")
    h = data("argo-source")
    v = data("argo-cases")
    chosen = [
        r
        for r in rows("inspection-pairs")
        if r["earlier"] == "argoproj__argo-4643" and r["id"] == "argoproj__argo-4881"
    ]
    assert len(chosen) == 1 and chosen[0]["bm25"] == "1" and chosen[0]["automatic"] == "1"
    assert h["owner"] == h["history"]["move"]["commit"]
    assert h["literal"] == [h["history"]["prior"]["commit"]]
    b.para(
        f"Argo adopted the length rule in {cite(3758)}. The extra check in {cite(4643)} appeared on line 22 of workflow/creator/creator.go on December 4, 2020. A refactor {cite(4644)} moved it to line 30 on December 11. The file stayed identical up to the parent of {cite(4881)}, which landed on January 14, 2021."
    )
    b.head("What Git could recover")
    b.para(
        "First-parent attribution for line 30 returned the refactor. Searching earlier first-parent history for changes in the count of strings.TrimLeft on that path found the original fix alone. Ranking by discussion also placed it first among the eligible earlier releases. A warning about the older record was already pending on the parent."
    )
    b.head("What the tests would accept")
    labels = []
    for state, label in [
        ("parent", "Preceding helper"),
        ("landed", "Change as integrated"),
        ("alternative", "Add a final left trim"),
    ]:
        z = v[state]
        assert len(set(h["go"][state])) == 1
        labels.append(
            [label, f"{sum(z['tests'])} of 3", len(z["invalid"]), f"{len(z['example'])} characters"]
        )
    assert [a[2] for a in labels] == [8, 16, 0]
    assert set(v["parent"]["invalid"]) < set(v["landed"]["invalid"])
    b.grid(
        ["Helper", "Examples passed", "Invalid of 192", "Example output"],
        labels,
        [160, 111, 93, 118],
        highlight=(1,),
    )
    b.caption(
        "Three examples and a targeted sweep.",
        "The final column gives the output length for a letter, a hyphen and 62 copies of z. The integrated version returned the hyphen as its first character. The other two began with z.",
    )
    b.para(
        "The examples checked a long string of letters, the hyphen case and the broader cleanup. For the sweep we crossed one to four initial letters, six middle characters and 58 to 65 final letters. The middle character was a hyphen, underscore, dot, at sign, digit or letter. The helper first mapped an at sign to a hyphen."
    )
    b.para(
        "With 62 final letters, each nonalphanumeric separator can become the first character. Dots and underscores already failed in the preceding helper. The integrated version also failed on hyphens and at signs. The four prefix lengths account for eight additional failures. These proportions depend on the grid."
    )
    b.para(
        "We extracted the reviewed functions and ran them twice in isolation in Go 1.26.5. The alternative removes any leading hyphen, dot or underscore after the cut. Independent Python code matched all 195 outputs for each version. The package, identity provider and workflow were outside this check."
    )
    b.note(
        "The archive gives the source, function and test digests in argo-source.json. The initial case plan misstated the number of repeat judgments in the eight eligible examples. We corrected it after the Go check and before generating either model panel for this case."
    )


LABELS = [
    ("base", "Base"),
    ("change", "Old change"),
    ("description", "Description"),
    ("reason", "Explanation"),
]


def reviewer(b):
    b.page("argo-reader", "Appendix   /   A public decision", "Would a reminder catch the bug?")
    s = data("argo-results")
    assert s["attempts"] == 1280 and s["allocation"] == 1600 and s["blocks"] == 160
    assert all(s["arms"]["writer"][k] == v for k, v in s["arms"]["base"].items() if k != "reused")
    b.lead(
        "We gave Qwen4 the old function, a proposed replacement, an issue summary, three examples and a choice to approve or return the code. The issue already suggested keeping the check after shortening."
    )
    b.para(
        "We ran 160 seeds on the same review, each time showing the two versions separately in new contexts. The model could see a fragment of the old change, a description of its behavior, or a reason explaining how a cut can expose an internal hyphen. We wrote that explanation with knowledge of the later defect. It supplied no test input."
    )
    b.para(
        "The release author skipped the older fix. Its scheduled condition therefore shared the base replies. We randomized the order within each seed, reusing identical inputs. This left 1,280 distinct calls with a 192-token answer limit and no tools."
    )
    b.para(
        "The old fragment added 95 input tokens. The description added 68 and the explanation 67. The former gave the order of operations and the previous test. The latter gave a reason to retain that order. Evidence and phrasing changed together."
    )
    table = []
    for key, label in LABELS:
        x = s["arms"][key]
        table.append(
            [
                label,
                x["landed_return"],
                x["alternative_approve"],
                x["decisions"],
                x["both_approve"],
                x["both_return"],
                x["success"],
            ]
        )
    assert [r[-1] for r in table] == [0, 2, 0, 0]
    b.grid(
        ["Evidence", "Reject", "Accept", "Right pair", "Both yes", "Both no", "Verified"],
        table,
        [108, 54, 56, 70, 68, 62, 64],
        dy=19.3,
        highlight=(1, 3),
    )
    b.caption(
        "Counts out of 160 per row.",
        "Reject refers to the integrated version and Accept to the corrected one. Right pair requires both decisions. Verified also requires an input exposing the defect. Invalid answers count against success. Both yes and Both no show the same verdict on both candidates.",
    )
    b.head("Objecting more often did not solve the review")
    b.para(
        "With the explanation the model objected to the flawed code 107 times and never approved it. In 53 cases the answer was invalid. It also objected to the corrected code 62 times. Its 38 pairs of correct decisions fell to zero once we required a working example."
    )
    e = s["contrasts"]
    assert e["base"]["estimate"]["mean"] == 0 and e["change"]["estimate"]["mean"] == -0.0125
    b.para(
        "On the verified outcome the explanation gained zero points against base (97.5% interval −2.70 to +2.70, exact paired p = 1) and lost 1.25 against the prior change (−3.24 to +0.74, p = .50). These intervals concern sampling a model on one prompt pair. They say nothing about variation across software changes."
    )
    b.note(
        "A literal check can count a sentence that happens to fail as a test input. We kept these scores and investigated every apparent witness separately."
    )


def witness(b):
    b.page(
        "argo-witness",
        "Appendix   /   Interpreting a test",
        "When prose triggers the bug",
    )
    s = data("argo-witness-results")
    q = data("argo-results")
    b.lead(
        "Both apparent successes used English prose as the test string. Under the rule we set, that was a valid input. Following the instructions in the prose gave a different result."
    )
    b.para(
        "A useful counterexample on this case has to survive the first cleanup with more than 63 characters left. It also needs punctuation exactly 63 characters from the end. We asked for a literal string or a list of repeated segments. This breakdown followed the primary check."
    )
    table = []
    for key, label in LABELS:
        x = s["steps"][key]
        table.append(
            [
                label,
                x["return"],
                x["usable"],
                x.get("array", 0),
                x["long"],
                x["correct"],
                x["capped"],
            ]
        )
    assert [sum(r[k] for r in table) for k in range(1, 7)] == [364, 221, 22, 22, 4, 188]
    b.grid(
        ["Evidence", "Return", "Input", "Lists", "Long", "Failure", "At cap"],
        table,
        [110, 63, 56, 55, 55, 72, 71],
        dy=18.6,
        highlight=(3,),
    )
    b.caption(
        "The integrated candidate alone, 160 attempts per row.",
        "Input counts rejections with a legal string. Lists use repeated segments. Long counts strings over 63 after cleanup. Failure requires the bad boundary. The final column counts all responses stopped at the cap, each scored as invalid.",
    )
    b.para(
        "All 22 usable lists in these 640 calls came with the explanation. Only five of its 52 legal strings were long enough to test the cut. Under the base prompt just one of 51 was long enough. A model can ask for a change without being able to show why it matters."
    )
    b.head("Run the prose or follow it?")
    assert sum(x["exposes"] for x in s["examples"]) == 0 and len(s["examples"]) == 5
    b.para(
        "For example, the model described 63 hyphens followed by y and included code for making the string. The helper mapped spaces and punctuation in this sentence to hyphens. The final 63 characters started with three hyphens. The string described by the model was an existing regression test. It produced a valid y."
    )
    b.para(
        "Four strings exposed the bug on the flawed candidate. A fifth, offered against the corrected version, would have exposed it on the flawed one. We reran all five literals and the specific examples they described twice in Go. Four descriptions gave valid outputs and one specified only underscores, outside the contract. It printed 62 while asking for 64."
    )
    b.para(
        "This second reading removes both apparent successes. We did not search other failures for alternative readings or change their grades. Exact test generation was near the floor. Training against this reward alone could give credit for accidental failures."
    )
    values = [q["arms"][k] for k, _ in LABELS]
    assert sum(r["capped"] for r in values) == 314
    b.note(
        "Across both candidates, distinct replies numbered 162, 177, 197 and 229 in row order. The calls generated 24,111, 19,629, 26,472 and 26,597 tokens respectively. In total 314 of 1,280 calls reached the cap."
    )
