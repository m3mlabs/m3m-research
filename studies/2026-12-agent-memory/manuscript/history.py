"""Evidence available without looking at experimental agents' outcomes."""

from .layout import HEAVY, INK, MONO, SANS, TEAL, TW, WHITE, L, R, data, link, rows


def public(b):
    b.page("public", "04   /   Public history", "Which decisions travel between tasks?")
    b.lead(
        "A maintainer can see a strong case for saving a rule in hindsight. At the time of the first change, they cannot know which line, caller or assumption a later engineer will revisit."
    )
    b.para(
        "We started from 2,902 merged changes with dated issues in 72 projects. For 1,123, the supplied base or its ancestry had a timestamp or known release at or after the pull request opened. We stepped back along the first parent. In 389 cases the affected files were identical. We excluded the other 734 and used the issue as it stood before opening."
    )
    m = data("population")
    items = []
    for key, label in zip(
        ("opening", "queue", "eligible", "checked", "public", "field"),
        (
            "Dated opening",
            "Screening queue",
            "Eligible for review",
            "Tested for replay",
            "Reproducible repairs",
            "Native portfolio",
        ),
        strict=True,
    ):
        r = m[key]
        items.append(
            [
                label,
                f"{r['n']:,}",
                r["projects"],
                f"{r['revisit']:,}",
                f"{r['witness']:,}",
                f"{r['archive_above128k']:,}",
            ]
        )
    b.grid(
        ["Population", "Tasks", "Repos", "File", "Line", ">128k"],
        items,
        [165, 65, 60, 62, 60, 70],
        highlight=(4,),
    )
    b.caption(
        "Table 1.",
        "A file revisit shares a production path with an earlier change. A line revisit modifies a line attributed to an earlier change at least seven days old. The last column counts earlier discussion archives above 131,072 Qwen tokens at checkout. The rows overlap. Test screening included jobs outside the queue.",
    )
    b.head("Three ways to sample the same history")
    b.para(
        "<b>Relevance.</b> We ordered requests in the screening projects by a fixed hash before checking outcomes. We kept the first 1,000 eligible candidates. Within the 952 reviewable requests we examined every cross-file lead and 100 other cases. This includes changes in languages for which the local test runner was unavailable."
    )
    b.para(
        "<b>Execution.</b> We attempted a replay on 412 tasks from 12 projects. The 167 tasks whose prescribed failing and regression tests reproduced twice span eight Python projects. SymPy contributes 77. Only 59 of the 167 are in the screening queue. Those 59 form the native portfolio. None of the 27 cross-file leads survived into that portfolio."
    )
    b.para(
        "<b>Delivery.</b> We used all 256 line revisits to test how search and directed reads reach earlier changes. This selection deliberately gives a code link a known target. The later edit identifies that target for evaluation. It never selects a successful model run."
    )
    b.note(
        "Source mix for the 167 jobs [4] [5] [6] includes 5 SWE-bench, 3 Verified, 85 SWE-rebench and 74 V2 records after deduplication. These releases supply tasks and tests. Earlier project discussions come from dated GitHub records."
    )


def content(b):
    b.page("content", "Appendix   /   Relevance", "A shared line is only a lead")
    b.lead(
        "In 30 of 127 inspected pairs, an earlier decision distinguished plausible responses to the later issue. In seven of those 30, applying the earlier choice unchanged could mislead the next worker."
    )
    b.para(
        "One assessor, the research assistant, examined the earlier issue and patch, the later request and available discussion, and the later change. The ordering favored explicit citations, then cross-file call relationships and lines modified again. It fell back to the top discussion hit. Some nominations use the future patch. We looked at one candidate per task, so better candidates can be missed."
    )
    m = data("content-summary")
    table = []
    for row, name in [
        (m["stratum"]["lead"], "Cross-file leads"),
        (m["stratum"]["audit"], "Other requests"),
        (m["all"], "All inspected"),
    ]:
        table.append(
            [name, row["n"]]
            + [
                row["counts"].get(k, 0)
                for k in ("preserve", "revise", "pointer", "unrelated", "empty")
            ]
        )
    b.grid(
        ["Stratum", "n", "Preserve", "Revise", "Pointer", "Unrelated", "Empty"],
        table,
        [126, 37, 70, 57, 58, 77, 57],
        highlight=(2,),
    )
    b.caption(
        "Content audit.",
        "The 27 cross-file leads were all included. The 100 other requests come from the remaining 925. A pointer identifies a related mechanism without resolving a concrete choice.",
    )
    b.head("Three decisions a reviewer can inspect")
    v = {int(r["number"]): r for r in rows("content-review")}

    def reference(i, name, old, new):
        return f"{name} {link(v[i]['earlier_pr'], old)} and {link(v[i]['pr'], new)}"

    b.para(
        f"<b>Preserve.</b> In {reference(125, 'lintr', '759', '765')}, the name after a dollar sign refers to a member supplied by another object. A local naming rule applied to that member would report spurious violations. The later discussion itself points back to the earlier work."
    )
    b.para(
        f"<b>Revise.</b> In {reference(99, 'Moto', '6444', '8780')}, a snapshot requested during a stop had gone down the automated path. Continuing that choice would hide a user-requested snapshot from the manual listing. A note needs the new exception."
    )
    b.para(
        f"<b>Discard.</b> In {reference(112, 'JuliaSyntax', '76', '323')}, a number in a stack trace looked like a reference to an earlier issue. The earlier change concerns signed dotted literals. It offers no decision about a missing brace."
    )
    b.head("Could a later worker discover the clue?")
    b.para(
        "The request supplied a clue in nine substantive cases, the available discussion in four and the checkout in 17. None required earlier history alone under this rubric. A clue may still be costly to find or insufficient to reconstruct the rationale."
    )
    b.note(
        "Weighting strata by their frame sizes gives 20.5% substantive nominations, with a 13.8% to 28.9% range under simple sampling without replacement in the ordinary stratum. This range excludes nomination and judgment error. It describes one selected candidate per request in this frame."
    )


def protection(b):
    b.page("tests", "Appendix   /   Executable history", "What the tests still remember")
    b.lead(
        "An old test is a competing way to carry a decision forward. We asked whether the test was still present and whether it could still catch someone undoing the change."
    )
    b.para(
        "For each earlier repair with a subsequent assignment, we used the latest eligible opening in that project. We tracked the exact pytest names, including parameter names. This gave 159 earlier repairs across eight destination checkouts, a median 952 days and 852 intervening first-parent steps later."
    )
    m = data("test-results")
    a = m["original"]["later"]
    c = m["python"]["later"]
    labels = [
        ("Passing historical test", a["total"]["pass_any"], TEAL),
        ("Whole reversal applicable", a["total"]["eligible"], INK),
        ("Whole reversal detected", a["total"]["protected"], TEAL),
        ("Python reversal applicable", c["total"]["eligible"], INK),
        ("Python reversal detected", c["total"]["protected"], TEAL),
    ]
    b.space(4)
    for label, n, col in labels:
        b.text(L, b.y + 9, label, SANS, 9.15)
        b.rect(L + 149, b.y + 1, 252, 9, "#E6EEEE")
        b.rect(L + 149, b.y + 1, 252 * n / 159, 9, col)
        b.text(R, b.y + 9, f"{n} / 159", MONO, 10.6, col, "right")
        b.space(18)
    b.caption(
        "Executable continuity.",
        "All 159 original reversals were detected at integration. Detection later requires the same test to pass twice on the unmodified checkout and fail twice after reversal. A conflict leaves the question open.",
    )
    b.head("Reversal is a strong but selective test")
    b.para(
        "Of the 56 complete reversals that still applied, 55 failed the old test as expected. Removing non-Python changes recovered five more detectable reversals. Most evaluable cases came from SymPy. In the other seven projects all 11 applicable Python reversals were detected, out of 83 opportunities."
    )
    b.para(
        "Earlier tests may survive outside the suite chosen for the next ticket. Across 59 portfolio jobs, 1,522 of 1,590 earlier test occurrences passed twice on the task base and once with the official solution. Only 107 fell in files used for the primary check. Forty jobs had additional coverage elsewhere."
    )
    b.head("Why one old test stopped catching the undo")
    repo = "https://github.com/sympy/sympy/"
    b.para(
        f"In {link(repo + 'pull/21602', 'SymPy 21602')}, repeated equations could trigger an error. Removing the patch reproduced that error. Yet across the two adjacent revisions at {link(repo + 'pull/21989', '21989')}, the same undo changed from failing to passing. The new code converted equations to expressions earlier. A {link(repo + 'commit/2b9364ab5fe8353c7b2ee69b4438a7fd54652aee', 'later rewrite')} bypassed the affected helper for this example."
    )
    b.note(
        "This follow-up traced the published example twice in each state. It establishes a change in the route taken by that input. Other callers might still need the guard. A note should preserve the failing example and the intended behavior, with a way to recheck the reason for the fix."
    )


def retrieval(b):
    b.page("routes", "Appendix   /   Retrieval", "How code and search meet")
    b.lead(
        "A search can return a memory, and an ordinary read can do the same. We first tested the two routes mechanically, without asking an agent to find the right file."
    )
    b.para(
        "For 187 later issues with a line revisit and at least 20 earlier records, we ranked historical discussions and code diffs with paths by BM25 using only the issue. We also combined the rankings by summing 1 / (60 + rank). We checked the first five hits for a change that introduced a line the solution later modified."
    )
    r = data("reach")
    z = r["search"]["lines_large"]
    items = []
    for name, k in [
        ("Most recent", "recent"),
        ("Discussion", "bm25"),
        ("Code and paths", "code"),
        ("Combined", "combined"),
    ]:
        entry = z[k]
        items.append(
            [name]
            + [entry[q] for q in ("first", "five", "ten")]
            + [f"{entry['reciprocal']:.3f}", f"{entry['equal'] * 100:.1f}%"]
        )
    b.grid(
        ["Ranking", "At 1", "At 5", "At 10", "Mean RR", "Equal repos"],
        items,
        [144, 55, 54, 55, 80, 94],
        highlight=(3,),
    )
    b.caption(
        "Retrieval depth.",
        "Mean RR averages reciprocal rank. The last column weights 26 projects equally at depth five. Fusion gained 30 hits and lost 23 against discussion search, a 3.7 point difference (95% interval from -3.9 to 11.4, exact McNemar p = 0.410). Dropping one project at a time gave +1.7 to +6.4 points.",
    )
    b.head("What a link adds after the location is known")
    b.para(
        "In a separate replay we linked the first eight production hunks of an old change, or all hunks when there were fewer. A 21-line read centered on the revisited line could then surface a pointer. The two methods can recover different earlier changes on a request with multiple predecessors."
    )
    split = r["complement"]["original"]["combined_wider_read"]
    group = [
        ("Search only", "left_only", INK),
        ("Both", "both", TEAL),
        ("Read only", "right_only", "#517D85"),
        ("Neither", "neither", "#E5EDED"),
    ]
    x = L
    b.space(3)
    for name, key, color in group:
        n = split[key]
        dx = n * TW / 187
        b.rect(x, b.y, dx - 1, 39, color)
        ink = INK if key == "neither" else WHITE
        b.text(x + dx / 2, b.y + 14, name, SANS, 8.15, ink, "middle", limit=dx - 4)
        b.text(x + dx / 2, b.y + 30, n, HEAVY, 11.4, ink, "middle")
        x += dx
    b.space(43)
    b.caption(
        "Overlap in 187 issues.",
        "The additional 53 are recognition opportunities after a chosen read. Ranking gets the issue alone. The read gets a location identified in hindsight. Neither result measures a coding improvement.",
    )
    b.para(
        "On all 256 revisits, including small archives, discussion search reached 161 and combined search 168. Explicit references favor discussion search. Across 48 requests that cited earlier work, it found a referenced change for 39 versus 29 with fusion. Relevance of a historical decision still needs separate inspection."
    )
    b.note(
        "This is a fixed query against a bounded corpus. An agent can refine it, follow a reference, search Git or inspect the surrounding file. Blaming the exact line is particularly strong because the same history defines the evaluation target."
    )


def anchors(b):
    b.page("anchors", "Appendix   /   Delivery", "A returned record can be far away")
    b.lead(
        "Wider links helped when the next reader opened the right lines. A search scoped to one file also returned a note when its only match was hundreds of lines away."
    )
    b.para(
        "For each of 256 later changes, we chose one earlier change and line using stable ID, path and line order. We replayed real m3m writes and reads in sparse worktrees at the two revisions. Each route got a fresh session. A hit requires the text of the pointer. A warning alone does not count."
    )
    r = data("reach")
    table = []
    for version, tag in [("original", ""), ("repaired", " + retry")]:
        for key, title in [
            ("first", "First hunk"),
            ("wider", "Up to eight"),
            ("oracle", "Known line"),
        ]:
            d = r[version][key]
            table.append(
                [title + tag, d["refused"], f"{d['spans']:,}", d["drifted"]]
                + [d["delivered"][k] for k in ["read", "lookup", "file", "tree"]]
            )
    b.grid(
        ["Locations", "Failed", "Spans", "Drift", "Read", "Lookup", "File", "Tree"],
        table,
        [136, 52, 54, 43, 47, 57, 47, 46],
        highlight=(1, 4),
    )
    b.caption(
        "Pointer delivery.",
        "Each row has 256 opportunities including failures. Spans count stored selections and Drift counts cases with drift. Read covers 21 lines. Lookup targets the exact line. File and Tree search for an identifier on that line in one file or a directory. The known line is available only in hindsight.",
    )
    b.head("A small change at write time")
    b.para(
        "Linking up to eight hunks instead of one gained 66 reads and lost 14 (+20.3 points, paired 95% interval 13.9 to 26.7). Many selections had ambiguous endpoints. After observing refusals, we tried once more with unique nearby lines up to eight lines away or inside each interval. We recovered 76 of 77 failed batches, dropping 26 spans. Total selected lines rose from 5,317 to 8,050."
    )
    b.para(
        "In the 187 larger archives, this retry left 66 requests reached by both routes, 45 by combined search alone, 60 by an assisted read alone and 16 by neither. This exploratory result uses the same requests that exposed the problem."
    )
    b.head("A check on selectivity")
    b.para(
        "For the single known line, 20 writes failed and eight files lacked a suitable distant control. In 228 cases a unique identifier elsewhere in the file had one hit at least 30 lines away (median 409.5). All 228 file searches returned the record. None of the 228 reads around the distant hit did. Distance alone says little about relevance. It shows why counting hook deliveries can overstate useful recall."
    )


def specification(b):
    b.page("requirements", "Appendix   /   Evaluation", "When was the answer knowable?")
    b.lead(
        "One hidden check required a naming choice we could not find in the available past. A memory of earlier work cannot quote a decision that has yet to be made."
    )
    b.para(
        "We inspected all 167 public assignments for a narrow form of missing information. We looked for names bound on added production lines and used on added test lines. We included public Python identifiers of at least four characters. All files in scope parsed. We then eliminated any spelling found as a substring regardless of case."
    )
    b.grid(
        ["Surviving evidence filter", "Tasks", "Name-task pairs"],
        [
            ["Appears in both sides of the future change", 41, 57],
            ["Also absent from dated issue, discussion and archive", 7, 9],
            ["Also absent from all current paths and files", 1, 2],
            ["Also absent from reachable Git objects", 1, 2],
        ],
        [310, 62, 110],
        highlight=(3,),
    )
    b.caption(
        "A conservative filter.",
        "This supplementary probe followed inspection of historical handoffs. It can miss new meanings attached to familiar words. A match anywhere, even in unrelated documentation, removes a candidate.",
    )
    b.head("Changing only the spelling")
    repo = "https://github.com/sympy/sympy/"
    b.para(
        f"For {link(repo + 'issues/22626', 'SymPy issue 22626')}, the {link(repo + 'pull/23580', 'accepted change')} introduced <i>forcing_kin</i> and <i>mass_matrix_kin</i>. They were absent even after checking 355,818 reachable objects. We gave both names a different prefix throughout the changed production files. We then repeated the same operation including the new test code."
    )
    b.grid(
        ["Names changed in", "Earlier checks", "Required new checks"],
        [
            ["Production only", "6/6 passed", "0/2 passed"],
            ["Production and tests", "6/6 passed", "2/2 passed"],
        ],
        [207, 123, 152],
    )
    b.caption(
        "Two independent executions per state.",
        "The same two selectors flipped on both repetitions. The intervention tests the pair together. It does not establish the effect of each name alone.",
    )
    b.para(
        "An engineer could still infer those names, ask for them, remember public code from training or know a decision made elsewhere. Conversely, the remaining 166 jobs may have other unspecified requirements. A failing test can measure disagreement with a future choice as well as failure to preserve a past one."
    )
    b.note(
        "No job was removed. The experiment is recorded in novel-interfaces.md. The three interface data files list the filters, surviving names, reachable object count and exact test outcomes."
    )
