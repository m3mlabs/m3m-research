"""Follow the extra lookup results and then equalize the inspection budget."""

from .layout import data, link


def distance(b):
    b.page("distance", "13   /   Public projects", "Would the worker see the evidence?")
    b.lead(
        "A decision can be in the repository and hundreds of lines from the edit. In 144 of 201 jobs supported by files, our initial reads missed every line that we had cited."
    )
    b.para(
        "We replayed 952 openings in 51 projects. Each earlier integration could leave a pointer to its revision and tests. We simulated 1,419 short reads near the eventual edits, in up to three files per job. We reviewed all 1,924 earlier and later pairs reached by a hook, a local lookup or a path index."
    )
    b.para(
        "Of 411 pairs with a decision worth considering, 65 had evidence in the later request, 12 in its discussion and 334 in the checkout. We mapped all 453 cited checkout lines to the original files and measured how far the nearest citation lay from those same reads."
    )
    d = data("distance-results")
    assert d["all"]["only_out"] == 144 and d["all"]["all_visible"]["pairs"] == 43
    columns = ["all", "preserve", "revise", "automatic", "regional"]
    table = []
    for label, band in [
        ("Inside the read", "inside"),
        ("Within 100 more lines", "within100"),
        ("Farther in the file", "farther"),
        ("Other files only", "elsewhere"),
    ]:
        table.append([label] + [d[c]["bands"][band]["pairs"] for c in columns])
    table.append(["Total pairs"] + [d[c]["n"]["pairs"] for c in columns])
    b.grid(
        ["Nearest cited line", "Pairs", "Keep", "Revise", "On read", "On lookup"],
        table,
        [154, 54, 55, 56, 77, 86],
        dy=19.3,
        highlight=(4,),
    )
    b.caption(
        "Evidence available near the edit.",
        "Keep and Revise partition the pairs. The last two columns count earlier pointers returned by the two routes. They overlap. Each read covered up to 21 lines. No participant chose these locations.",
    )
    b.head("A lead can send a worker to another file")
    b.para(
        "Only 43 pairs had all their citations inside the reads. Of the 265 with none in view, the automatic route returned a pointer for 25. Explicit lookup returned 139. These were references. The next comparison asks whether a writer supplied the actual rule."
    )
    b.para(
        "Of 54 pairs with all citations in other files, 46 relied entirely on tests. In "
        + link("https://github.com/JuliaLang/JuliaSyntax.jl/pull/317", "JuliaSyntax 317")
        + " the replay visited three parser files. The "
        + link(
            "https://github.com/JuliaLang/JuliaSyntax.jl/blob/8731bab86f14762cca8cf24224d8c7a6a89c21c5/test/diagnostics.jl#L54-L55",
            "old test",
        )
        + " in a fourth file expected an empty span at a second comma. The link could help locate that expectation. Treating it as a rule to preserve would oppose the new behavior."
    )
    b.head("Distance alone can overstate the need")
    base = "https://github.com/serverless/serverless/"
    snap = base + "blob/ed591ffd3fbe37d813c79fb7493031f1548b2ae0/"
    b.para(
        "In "
        + link(base + "pull/2940", "Serverless 2940")
        + " the engineer had to enable a schedule by default while respecting an explicit choice to disable it. We cited a "
        + link(
            snap + "docs/providers/aws/events/schedule.md#L28-L38",
            "disabled schedule in the documentation",
        )
        + ". The automatic route found the earlier change, but the "
        + link(
            snap + "lib/plugins/aws/deploy/compile/events/schedule/index.js#L34-L54", "local read"
        )
        + " already showed that a false value disabled the rule. A reader could infer the exception without leaving the file."
    )
    b.note(
        "This retrospective measure tracks the citations a single assessor chose, including files, tests and documentation. It cannot establish the shortest search, the sufficiency of a particular line or which alternatives a real reader would notice."
    )


def older(b):
    b.page("older", "Appendix   /   Relevance", "A thousand older connections")
    d = data("path-review-results")
    assert d["matched"] == 135 and round(d["within"] * 100, 2) == 3.25
    b.lead(
        "The remaining 497 records after ordinary search include 67 decisions across 50 later assignments. Another 528 older records share a path but stayed out of the regional lookup. They include 44 more decisions."
    )
    b.para(
        "These results come from a second review after we saw the strength of Git attribution. We removed earlier changes already visible through ranked discussion, citations, line owners or the five latest changes per file. Then we inspected all 1,025 candidate pairs still available in the original file index, across 272 jobs in 29 projects."
    )
    out = []
    for key, label in [("lookup", "In lookup"), ("others", "Outside lookup"), ("all", "Together")]:
        g = d["groups"][key]
        out.append(
            [
                label,
                f"{g['n']:,}",
                g["decisions"],
                g["labels"].get("revise", 0),
                g["decision_jobs"],
                g["unresolved"],
            ]
        )
    b.grid(
        ["Original paths", "Pairs", "Decisions", "Revise", "Jobs covered", "Unsettled"],
        out,
        [116, 55, 78, 57, 92, 84],
        dy=22,
        highlight=(2,),
    )
    b.caption(
        "Regional lookup.",
        "Coverage counts jobs with at least one candidate decision. Several pairs can concern the same choice. Unsettled counts records with a moved or unlocated attachment. One outside pair remained uncertain. Crediting it would yield 112 decisions across 78 jobs.",
    )
    b.head("A possible reason to keep the older record")
    gh = "https://github.com/JuliaLang/JuliaSyntax.jl/pull/"
    b.para(
        "The parser in JuliaSyntax.jl previously suggested a "
        + link(gh + "47", "closing delimiter")
        + ". A "
        + link(gh + "397", "later change")
        + " pointed out that a programmer writing a list could also have forgotten a comma. A reminder of the first rule could help locate the diagnostic. Following that rule uncritically could preserve the very limitation the programmer was asking to fix."
    )
    b.head("The index is useful even without the summaries")
    b.para(
        "The lookup retained 60% of the 111 decisions in this frame. One in 7.4 returned pairs carried a decision, compared with one in 12 outside. Only 135 jobs had both kinds of candidates. Within those jobs the mean difference in the proportion carrying a decision was +3.25 points, ranging from +2.35 to +4.02 after dropping one project."
    )
    b.para(
        "Of 497 returned records, 496 had at least one passage m3m could not locate. The remaining record had moved. The old release still needed verification. For 100 of the 111 judgments the relevant behavior was already visible in the later code. Nine were supported by the request and two by its discussion."
    )
    b.note(
        "The analysis concerns records left after a specific search. It measures the presence of the decision in the underlying change. A reference to that change might leave the decision itself unstated."
    )


def budgets(b):
    b.page("slots", "Appendix   /   Retrieval", "A fixed allowance for earlier records")
    x = data("inspection-results")
    b.lead(
        "With a record limit for each job, line-linked delivery reached 80 jobs with a relevant decision. Ranking a file index by discussion reached 71. With the larger lookup allowance the differences narrowed."
    )
    b.para(
        "We took the union of every record available through automatic delivery, regional lookup or the recorded paths at the same locations. This gave 1,924 release-job pairs across 496 of 952 calendar jobs. Each alternative could offer as many records per job as that job’s observed route. We counted a job once if any returned release carried a decision."
    )
    table = []
    for key in ["automatic_budget", "regional_budget"]:
        d = x[key]
        methods = d["methods"]
        for name, label in [
            ("observed", "Automatic" if key == "automatic_budget" else "Regional lookup"),
            ("bm25", "Discussion"),
            ("code", "Patch text"),
            ("path_depth", "Most recent"),
            ("combined", "Combined ranks"),
            ("uniform", "Uniform draw"),
            ("hybrid", "Automatic then ranks"),
        ]:
            if name not in methods:
                continue
            z = methods[name]
            table.append(
                [label]
                + [
                    f"{z[c]:.1f}" if name == "uniform" and c != "inspected" else int(z[c])
                    for c in ["inspected", "decisions", "revisions", "jobs", "gained", "lost"]
                ]
            )
    assert table[0][1:] == [158, 86, 33, 80, 0, 0] and table[-1][1:] == [922, 259, 52, 171, 13, 9]
    b.grid(
        ["Method", "Read", "Decisions", "Revise", "Jobs", "Gain", "Lose"],
        table,
        [147, 50, 77, 60, 50, 49, 49],
        dy=17.6,
        highlight=(0, 6),
        accent=4,
        size=8.55,
    )
    b.caption(
        "Observed slots by job.",
        "The first block uses 158 slots on 140 jobs, the second 922 on 359. Eleven release pairs were outside the path index, so a ranking could run out of candidates. Gain and Lose count jobs where coverage appeared or disappeared relative to the shaded row. Uniform draws are expectations without replacement.",
    )
    b.para(
        "Giving priority to the automatic records and filling remaining slots by combined rank added four jobs in aggregate over lookup, gaining 13 and losing nine. Combined rank alone differed from lookup by one job. Omitting one project gave a range of -2 to +4 for that comparison and -13 to -9 against automatic delivery at its smaller allowance."
    )
    b.para(
        "If we count only decisions supported by a request or discussion, automatic delivery and combined rank each reach 27 jobs on the smaller allowance. Many small differences depend on judgments about code."
    )
    b.note(
        "The ranking uses the original search scores among candidates. Visits reflect future edits. Reading one record costs one slot regardless of length, and this comparison does not charge for building the index or finding a file."
    )


def repeatability(b):
    b.page("repeat", "Appendix   /   Annotation", "How stable were the judgments?")
    b.lead(
        "A single AI assessor reviewed every pair. The answer sometimes changed when a pair reappeared without its earlier grade. The most consequential boundary was between a promising lead and a concrete decision."
    )
    x = data("inspection-results")
    p = data("path-review-results")
    c = x["calendar"]
    assert c["n"] == 1924 and c["decisions"] == 411 and c["with_any"] == 245
    b.para(
        "The calendar and public coding panels gave 2,381 distinct pairs after removing overlaps. We retained the first 1,247 assessments and reviewed the remaining 1,134 with route, rank, prior ratings and participant results hidden. Earlier examples and counts were already known. An assessor could recognize projects and cases."
    )
    b.para(
        "Within the calendar, 411 decisions reached 245 jobs. Of those decisions 347 called for preservation and 64 for revision. Another 639 pairs offered a lead, 873 were unrelated and one was uncertain. Supporting evidence was found in the later code 334 times, in the request 65 times and in the discussion 12 times."
    )
    b.head("Two checks on the same assessor")
    assert p["consistency"]["action"]["match"] == 51 and x["repeats"]["action"]["match"] == 81
    b.grid(
        ["Earlier judgment", "Preserve", "Revise", "Lead", "Unrelated", "Total"],
        [
            ["Preserve", 21, 0, 11, 0, 32],
            ["Lead", 3, 0, 21, 8, 32],
            ["Unrelated", 1, 0, 4, 27, 32],
            ["Total", 25, 0, 36, 35, 96],
        ],
        [143, 79, 61, 50, 88, 61],
        highlight=(3,),
        dy=20,
    )
    b.caption(
        "Second repeat sample.",
        "Rows show the retained original judgment and columns the new judgment. We drew 32 per original class from an earlier review. There were no revisions in this draw. No repeated item was judged uncertain. We kept the original labels in every estimate.",
    )
    b.para(
        "In this balanced check 69 of 96 labels agreed exactly. Collapsing to the presence of a decision gave 81 agreements. Eleven earlier decisions were downgraded to leads. Four items moved the other way into the decision category."
    )
    b.para(
        "An earlier check went in the opposite direction. We mixed 64 earlier pairs into the 1,013 fresh reviews of older path candidates. We obtained 44 exact matches and 51 agreements on decision presence. Eleven moved into the decision category and two moved out."
    )
    b.head("Where to place the greatest weight")
    b.para(
        "These exercises expose instability in the rubric and its application. The evidence files preserve the cited lines and reasons. Independent human review would be especially valuable on the claimed revisions and the small differences between retrieval rankings. The grades from executable tests do not use these labels."
    )
