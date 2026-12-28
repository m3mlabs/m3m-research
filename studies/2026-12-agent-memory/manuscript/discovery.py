"""Read receipts, paired source assessments, and increasingly strong Git alternatives."""

from .layout import data, link, rows


def relevance(b):
    b.page("relevance", "Appendix   /   Decision audit", "What can an earlier release tell us?")
    b.lead(
        "Of 158 automatic returns with wider links, 53 carried a rule to preserve and 33 a choice to reconsider. Even when a tool finds the right earlier decision, following that decision literally can be a mistake."
    )
    b.para(
        "We examined every marked pair and every return from either linking policy. That gave 232 pairs in 173 jobs and 32 projects. We retained 15 judgments from the earlier review. For the other 217, the assessor saw both issues and changes, with access to the later code. We hid route and rank columns. The counts, several examples and the issues' own citations were already known."
    )
    x = data("exposure-results")
    assert x["all"]["n"] == 232 and x["all"]["confirmed"] == 149
    assert x["all"]["upper"] == 149
    table = []
    for key, name in [
        ("structural", "All marked"),
        ("structural_ranked", "Found by ranking"),
        ("structural_wide", "Found on read"),
        ("structural_wide_extra", "Beyond ranking"),
        ("returned_wide", "All wide returns"),
        ("returned_wide_extra", "Beyond ranking"),
    ]:
        z = x[key]
        table.append(
            [name, z["n"]]
            + [z["labels"][v] for v in ("preserve", "revise", "pointer", "unrelated")]
            + [z["confirmed_jobs"]]
        )
    b.grid(
        ["Subset", "Pairs", "Keep", "Revise", "Pointer", "Unrelated", "Jobs"],
        table,
        [131, 48, 50, 56, 61, 78, 58],
        highlight=(3, 5),
    )
    b.caption(
        "Two overlapping sets.",
        "The first four rows use marked pairs only. The last two include all wider automatic returns. Beyond ranking excludes top-five discussion matches. Jobs counts distinct later jobs with at least one keep or revise judgment within each row.",
    )
    pairs = {int(r["number"]): r for r in rows("exposure-review")}
    assert all(pairs[i]["ranked"] == "0" and pairs[i]["wide"] == "1" for i in (141, 12))
    b.head("Two examples outside the top five")
    b.para(
        link(pairs[141]["earlier_pr"], "xarray 7900")
        + " removed in-place multiplication from weighted polynomial fitting. "
        + link(pairs[141]["pr"], "Change 9974")
        + " later reshaped the weights for higher dimensions. The earlier test explains why using an in-place operation to save an allocation would risk modifying the caller's original array."
    )
    b.para(
        link(pairs[12]["earlier_pr"], "JuliaSyntax 261")
        + " tested a diagnostic that pointed to an empty span at a second comma. "
        + link(pairs[12]["pr"], "Change 317")
        + " revised that expectation to highlight the character itself. An agent treating the earlier test as permanent could undo the correction."
    )
    b.head("What the coding can establish")
    b.para(
        "Of 64 additional returns, 31 in 12 projects met our decision criterion. For 22, the earlier rule was visible in a contemporary file or test. For nine, the request exposed the issue. Neither finding means that a reader would notice it. No case required history alone under this rubric."
    )
    assert x["returned_wide_extra"]["support"] == {"code": 22, "request": 9}
    b.note(
        "A single assessor made these judgments. A repeated design pattern can look like a rule or merely a pointer. Restricting the 31 to marked pairs leaves 11, five of them revisions. The archive supplies 1,855 source references and a reason for each judgment. These labels do not set a coding score."
    )


def git_search(b):
    b.page("git_search", "Appendix   /   Retrieval alternatives", "Can Git find the same releases?")
    b.lead(
        "Yes for all 31 additional decisions, given the same code windows. First-parent blame identifies the earlier integration for each of them. Restricting blame to five candidates per job leaves eight outside that list and the other search results."
    )
    b.para(
        "Across the 1,419 localized reads in L, we checked 28,056 lines against the Git blobs. For each line we recorded the last commit that changed it along the first-parent path, even if the change fell outside our calendar. The median job exposed five distinct commits and the 95th percentile exposed 15."
    )
    d = data("git-route-results")
    groups = d["groups"]
    assert d["costs"]["attributed_lines"]["total"] == 28056
    assert groups["outside"]["reached"]["blame"] == 31
    assert groups["outside"]["extra"]["also_five"] == 8
    tab = []
    for k, title in [
        ("discussions", "Discussion top five"),
        ("also_cited", "Include citations"),
        ("also_five", "Add five blame results"),
        ("also_all", "Include all blame"),
        ("also_recent", "Add recent file history"),
    ]:
        tab.append(
            [
                title,
                groups["structural"]["reached"][k],
                groups["structural_action"]["reached"][k],
                groups["structural_action"]["extra"][k],
                groups["judged"]["extra"][k],
                groups["revise"]["extra"][k],
            ]
        )
    b.grid(
        ["Cumulative search", "Marked", "Rated", "Extra, rated", "Extra, all", "Revisions"],
        tab,
        [150, 62, 53, 80, 67, 70],
        highlight=(2, 3),
    )
    b.caption(
        "Coverage with a fixed location.",
        "Marked counts the 119 pairs with a shared line or prior citation. Rated restricts this to the 103 carrying a decision. Extra counts additional decisions from the automatic read among those 103 and among all 149 assessed decisions. Revisions is part of Extra, all.",
    )
    b.head("What the search had to do")
    b.para(
        "We counted earlier references in the assignment or discussion, then added the five commits that owned the most lines, breaking ties by first appearance. We next added every remaining owner and finally the last five changes per file. The complete Git union offered 10,072 candidate commits across jobs, counting each commit once per assignment."
    )
    b.para(
        "Restricting blame to the catalog of eligible releases left 214 candidates in total. Even a five-result limit on this filtered list gave the same coverage as full blame. A reliable catalog is itself information. It tells an engineer which of many past changes reached the chosen milestones."
    )
    b.head("What would be a fair claim?")
    b.para(
        "In this exercise the hook automatically supplied 158 pointers. Blame alone covered 152 of them. The other six were already in the top discussion results. A worker has to open the right location for either strategy. The line-based marks favor attribution, and our selection of reads used future edits."
    )
    b.note(
        "The upper limit here concerns locating an integration. Opening every diff and understanding its consequences would be additional work. The result does not imply that a record of an agreement absent from Git is reproducible from line ownership."
    )


def depth(b):
    b.page("depth", "Appendix   /   Retrieval alternatives", "An older decision can be buried")
    b.lead(
        "Explicit lookup uncovered 497 pairs outside the combined discussion, citation, attribution and recent-history results. All 497 appear in a complete file history. The median rank was 42 and the most distant was 562."
    )
    d = data("path-history-results")
    x = d["groups"]["residual"]
    assert x["n"] == x["coverage"]["history_all"] == x["coverage"]["file_index"] == 497
    assert x["regional_depth"]["path_depth"]["maximum"] == 562
    b.para(
        "We extended the search to every first-parent change to each of the same files, without following renames. Depth is the best position in any visited file, most recent first. A second version retained only integrations on the eligible calendar before limiting each file's results."
    )
    table = []
    all_rows = d["groups"]["all"]
    for key, name in [
        ("history_5", "5 per path"),
        ("history_20", "20 per path"),
        ("history_100", "100 per path"),
        ("history_all", "Entire log"),
        ("catalog_5", "5 in calendar"),
        ("catalog_20", "20 in calendar"),
        ("catalog_all", "Entire calendar"),
        ("file_index", "Paths on records"),
    ]:
        z = d["jobs"][key]
        table.append(
            [
                name,
                f"{z['total']:,}",
                f"{z['median']:.0f}",
                z["p95"],
                x["coverage"][key],
                all_rows["contrast"][key]["automatic"]["shared"],
                all_rows["contrast"][key]["regional"]["shared"],
            ]
        )
    b.grid(
        ["Rule", "Candidates", "Median", "p95", "Of 497", "Of 158", "Of 922"],
        table,
        [118, 81, 60, 45, 60, 59, 59],
        highlight=(3, 7),
        dy=20.5,
    )
    b.caption(
        "952 assignments.",
        "Candidates counts distinct revisions per job, summed. Median and p95 count candidates per job. The last three columns count the overlap with the 497 additional lookups, the full set of 158 automatic returns, and all 922 regional lookup returns.",
    )
    b.head("A release catalog cuts the list")
    b.para(
        "Unrestricted histories produced a total of 60,990 candidates, reduced to 2,066 on the calendar. For the 497, cataloging reduced the median depth to five and the maximum to 21. A simpler index of the original paths admitted at link time also covered all 497, offering 1,913 candidates across jobs."
    )
    b.para(
        "These 497 span 212 later jobs. Seven met the line or citation criterion. Six of those were judged to carry a choice to preserve and one to revise. The remaining 490 lie outside the original audit. Treating every returned item as valuable would inflate the opportunity."
    )
    b.note(
        "Eleven of the 922 regional returns were absent from the history of the exact path. All eleven surfaced automatically. The combination of discussion search and blame also found them. A worker relying on filenames alone could miss these cases."
    )


def isolation(b):
    b.page("isolation", "Appendix   /   Retrieval mechanisms", "What kept records off the screen?")
    b.lead(
        "We repeated each explicit result in a store containing only that record. The automatic hook returned just four more pairs. Most of the difference remained even after removing every competing note."
    )
    v = data("scope-results")
    assert v["pairs"]["outcomes"] == {"both": 158, "solo": 4, "neither": 760}
    b.para(
        "The 922 pairs that returned through regional lookup accounted for 955 record and read combinations. We restored each release at its historical revision, using the same locations. All registrations succeeded. Resolution status matched the original portfolio throughout."
    )
    b.head("At the same location and far away")
    t = []
    metrics = v["occurrences"]
    for key, name in [
        ("settled", "Same addresses"),
        ("unsettled", "Any unsettled"),
        ("all", "All records"),
    ]:
        z = metrics[key]
        t.append([name, z["n"], z["pooled"], z["solo"], z["far"], z["far_read"], z["far_lookup"]])
    b.grid(
        ["Registration state", "Near", "Pooled", "Solo", "Far", "Read far", "Lookup far"],
        t,
        [122, 51, 62, 52, 47, 69, 79],
        highlight=(2,),
    )
    b.caption(
        "Repeated opportunities.",
        "Near is the number of original opportunities. Pooled and Solo count automatic deliveries there. Far counts nonoverlapping comparison windows in the same file. The last two columns concern the isolated record at that other location. A record may have several links.",
    )
    b.para(
        "With only that record present, all 102 cases at the original addresses resurfaced automatically. Of 853 cases with a move or a gap, 69 resurfaced. This includes 67 of 850 where at least one selection could not be located. All of these records had returned on explicit lookup."
    )
    assert metrics["near_omitted"]["n"] == metrics["near_omitted"]["far_lookup"] == 779
    b.para(
        "We moved each eligible window to the farther end of the file, retaining its length. Of 936 comparisons, 779 lacked an automatic return at the original location. In all 779 the distant explicit lookup still found the record. Broad availability can explain much of the apparent retrieval advantage of lookup."
    )
    b.head("The three losses on widening")
    narrow = [r for r in v["contention"] if r["policy"] == "first"]
    wide = [r for r in v["contention"] if r["policy"] == "wider"]
    assert len(narrow) == len(wide) == 6
    assert all(sorted(r["order"]) == sorted(r["read"]) for r in narrow)
    assert all(
        r["read"] == [r["retained"]]
        and r["omitted"]
        and r["recommends"]
        and r["mentions_nearby"]
        and sorted(r["order"]) == sorted(r["lookup"])
        for r in wide
    )
    b.para(
        "Across all pairs, wider linking lost one automatic return each in yamlfmt, JuliaSyntax and dataclasses-jsonschema. Each returned in isolation. We kept only the missing record and its visible neighbor, then reversed registration order. At narrow scope both appeared in all six trials. At wide scope only the neighbor appeared in all six."
    )
    b.para(
        "In each wide trial the hook indicated an omission on the lines read and recommended lookup. The suggested query returned both records. Thus a warning, an explanation on screen and an explanation available on demand are three distinct observations."
    )
    b.note(
        "These probes used the study build of m3m 0.1.2 with local stores. They reproduce behavior without attributing it to a particular implementation limit. A missing location does not establish an outdated statement."
    )
