"""Why a different test grade is weak evidence of a remembered rule."""

from .layout import data, rows


def difference(b):
    b.page("distinctions", "Appendix   /   Earlier commits", "Which constraint decided the repair?")
    a = data("patch-results")
    pairs = rows("patch-pairs")
    assert len(pairs) == 42 and len({r["id"] for r in pairs}) == 21
    b.lead(
        "In 21 jobs at least one Opus answer passed and another failed. We compared every such pair to the particular point identified in the historical source before we inspected these scores. Only one note versus base difference directly turned on that point. The note lost."
    )
    comparisons = ["summary_archive", "summary_source", "source_archive"]

    def cell(key, relation):
        d = [int(r["delta"]) for r in pairs if r["comparison"] == key and r["relation"] == relation]
        assert len(d) == a[key]["relations"].get(relation, 0)
        return f"{d.count(1)}  /  {d.count(-1)}"

    b.grid(
        ["What the code shows", "Note vs base", "Note vs commit", "Commit vs base"],
        [
            [label] + [cell(c, k) for c in comparisons]
            for k, label in [
                ("Different", "Point distinguishes the answers"),
                ("Shared", "Same treatment of the point"),
                ("Separate", "Failure on another behavior"),
                ("Open", "Connection uncertain"),
                ("None", "No earlier point identified"),
                ("Format", "Edit could not be applied"),
            ]
        ],
        [184, 92, 101, 105],
        highlight=(0,),
    )
    b.caption(
        "Gains / losses for the left side.",
        "Each job contributes to two columns. Row 2 requires agreement on the point and a failure elsewhere. Row 3 requires only the latter. The assessment used both edits and test results. The first row refers twice to the same job.",
    )
    b.head("A specific rule was available in the failing condition")
    b.para(
        "In attrs 806, a caller supplies a replacement for a nested value. The request shows a new instance. The test also uses a dictionary. The base answer passes the replacement through. The other two answers make the same failing edit, which still descends into dictionaries. The note discussed exceptions and deprecation but omitted the replacement rule. The raw excerpt showed the earlier behavior, yet that answer failed too."
    )
    b.head("A win in the right area for a different reason")
    b.para(
        "In SymPy 26955 all versions preserved the generator path when the requested series length was unspecified. The note repeated this constraint. The winning answer alone checked for a negative length. Adding this guard to either losing answer made both pass. Giving the note credit for teaching the guard would misstate its contents."
    )
    b.head("Two wins that depend on the input format")
    b.para(
        "With the raw commit, one reader typed line 115 in place of 2115. Another included an edit outside the allowed window and corrected itself later in the answer. Changing only the number in the first and taking only the last correction in the second gave passing patches. Both count against the commit in the middle column."
    )
    b.note(
        "The audit tests a narrow explanation. An extra example could still redirect attention, suggest a productive analogy or distract the reader. The case file preserves each original constraint, the competing edit digests, the failing verdict and the explanation in patch-pairs.csv."
    )


def intervene(b):
    b.page("alter", "Appendix   /   Earlier commits", "Change the code and rerun the tests")
    p = data("patch-results")
    a = rows("patch-tests")
    c = rows("interaction-tests")
    assert len(a) == 54 and len(c) == 10 and p["novel"]["passed"] == 17
    cases = {r["id"] for r in a + c if int(r["resolved"])}
    assert len(cases) == 20 and {r["id"] for r in a} - cases == {"sympy__sympy-22483"}
    b.lead(
        "We changed all 23 distinct failing submissions on the 21 jobs, starting from the observed answers. At least one variation passed twice on 20 jobs. This locates specific reasons for losing a test. The original grades stand."
    )
    b.para(
        "With the passing versions in hand, we specified 27 changes and recorded their digests before testing. Three reproduced a winner exactly by fixing indentation, a keyword or a line number. Of the 24 other changes, 17 passed on 15 jobs. We then tested five more variations on the three jobs where none had passed. Each variation ran twice in fresh directories. All 32 pairs agreed on the verdict."
    )
    b.head("Two edits that work only together")
    b.para(
        "In SymPy 27904, the note repeated an efficiency constraint respected by every answer. The base version conjugated each sparse matrix entry and also checked whether diagonal elements were real. For operator entries these choices interact."
    )
    b.grid(
        ["Submitted code or modification", "With diagonal test", "Without diagonal test"],
        [
            ["Conjugate", "Fail  (base)", "Fail"],
            ["Adjoint", "Fail", "Pass"],
        ],
        [211, 124, 147],
        highlight=(1,),
    )
    b.caption(
        "Local factorial check.",
        "All four iterate over sparse entries. The last three are controlled variations of the base. In SymPy 26780, handling modulus one and retaining one symmetric order also worked in combination only. The note mentioned symmetry in addition to the point we had coded.",
    )
    b.head("An observed loss can hide a working fix")
    b.para(
        "In Hypothesis 4298, a single strategy supplied values for both a random draw and a beta distribution. Two answers removed the upper endpoint from both. Limiting the change to the random draw kept the requested fix and restored the beta endpoint. The earlier excerpt contained imports, offering little guidance on this boundary."
    )
    b.head("Where the diagnosis remains incomplete")
    b.para(
        "In xarray 4248 the base missed a display hook. Calling it with the remaining width passed. Hard-coding 999 failed. The note mentioned width, which the reader could already see. The hook name appeared in none of the packets. We cannot separate its discovery from the use of width in the original gain."
    )
    b.para(
        "Folding an inner expression first resolved SymPy 23987. For 22483, recursively ordering relations and restricting sign changes fixed the target example together but broke two checks. We leave the latter case open."
    )
    b.note(
        "These are post hoc interventions on submitted code. Several merely satisfy the observed checks. They neither estimate unaided model performance nor certify the general correctness of any proposed patch."
    )
