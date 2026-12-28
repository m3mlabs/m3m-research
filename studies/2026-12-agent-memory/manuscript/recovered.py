"""What can a deep search substitute for on paths selected by the request?"""

from .layout import DIM, HEAVY, INK, LINE, MONO, SANS, TEAL, L, data, link, rows


def compared(b):
    b.page("compared", "13   /   Public histories", "What if we searched further back?")
    b.lead(
        "We read the earlier work returned by either route on the three files chosen from each issue. Explicit lookup found 55 decisions the first history search missed. A file log reaching far enough back contained every one."
    )
    b.para(
        "We now consider every candidate in either list, including work the first review missed. Of those 55 additional leads, five involved a choice that needed revision. None appeared automatically. All 55 also belonged to a simple index of files that earlier writers could have linked."
    )
    b.head("How many assignments gained a lead?")
    chart(b)
    b.caption(
        "After removing initial history hits.",
        "The bars count assignments with a decision in the additional material. The final column counts earlier changes returned, once per job. We ranked Git results by combining discussion and patch ranks. For the caps we ranked regional returns the same way. A method can use fewer records than allowed.",
    )
    b.para(
        "Matching the number of records m3m returned on each job gave 31 jobs with leads from both routes, ten from lookup alone and seven from the log alone. Omitting JuliaSyntax erased that three-job advantage. Allowing any of our recorded judgments on each pair gave a range from one job behind to four ahead."
    )
    b.para(
        "That comparison lets lookup decide where the reader will look. With independent limits of three records per assignment, Git reached 18 more jobs. It also returned 320 more records. The lead stayed between 13 and 19 jobs after dropping each project in turn."
    )
    b.head("What a link buys here")
    b.para(
        "A link can bring an older change into a short reading list. Two of the 55 releases lay more than 100 commits back in the files we searched. A well indexed history can do much of that work too. Neither comparison tells us whether a worker would recognize the rule, need a fact outside the archive or write better code."
    )
    b.note(
        "Retrospective review of 2,522 candidate pairs across 586 of the 952 assignments. A job can already have a different lead from the initial search. Only 20 of the 41 lookup hits were the first decision on that job in this review."
    )


def chart(b):
    u = data("control-results")["additional"]
    b.space(4)
    for x, s in (
        (L, "Limit per job"),
        (L + 111, "Route"),
        (L + 192, "Jobs with a decision"),
        (L + 432, "Records"),
    ):
        b.text(x, b.y + 9, s, HEAVY, 8.5, DIM)
    b.space(16)
    expected = [(41, 38), (25, 35), (35, 53)]
    for i, (key, desc) in enumerate(
        [("regional_budget", "Match lookup"), ("cap1", "At most one"), ("cap3", "At most three")]
    ):
        m = u[key]["methods"]
        b.line(L, b.y, L + 482, b.y, LINE)
        b.text(L, b.y + 23, desc, HEAVY, 9.1, INK)
        for j, (tag, name, ink) in enumerate(
            [("observed", "m3m", TEAL), ("log_combined" if i == 0 else "log", "Ranked Git", INK)]
        ):
            x = m[tag]
            n = int(x["jobs"])
            assert n == expected[i][j]
            y = b.y + 12 + 16 * j
            b.text(L + 111, y + 3, name, SANS, 9.3, ink)
            b.rect(L + 192, y - 4, n * 3.68, 8, ink)
            b.text(L + 200 + n * 3.68, y + 3, n, MONO, 10.1, ink)
            b.text(L + 474, y + 3, int(x["inspected"]), MONO, 10.1, ink, "right")
        b.space(40)
    b.line(L, b.y, L + 482, b.y, INK)
    b.space(4)


def census(b):
    b.page("all-returns", "Appendix   /   Issue search", "How deep was the useful history?")
    u = data("issue-census")
    all_counts = u["counts"]
    assert u["work"]["lastall"] == 88729
    assert all_counts["issue/additional/lookup"]["decisions"] == 55
    b.lead(
        "At three locations picked from each issue, explicit lookup returned 912 earlier changes across 335 jobs. The line-based review had assessed 488 of those pairs. We completed the rest."
    )
    b.para(
        "We could reuse 22 other assessments and made 402 new ones with ranks and routes hidden. The assessor knew the sample came from regional lookup. Sixty repeats with equal numbers of decisions, pointers and unrelated cases matched exactly 44 times, agreed on the presence of a decision 55 times and retained all four revisions."
    )
    table = []
    for name, k in (
        ("Automatic", "issue/any/read"),
        ("Lookup", "issue/any/lookup"),
        ("First block only", "first/additional/lookup"),
        ("Matched files", "matched/additional/lookup"),
        ("All three", "issue/additional/lookup"),
    ):
        r = all_counts[k]
        table.append(
            [name, r["n"], r["jobs"], r["labels"]["preserve"], r["labels"]["revise"], r["with_any"]]
        )
    b.grid(
        ["Regional returns", "Pairs", "Jobs", "Keep", "Revise", "Jobs with either"],
        table,
        [137, 59, 58, 57, 65, 106],
        dy=20,
        highlight=(1, 4),
    )
    b.caption(
        "Counting pairs once per assignment.",
        "The first two rows include initial history hits. The last three exclude those hits using the history of the files in each row. Matched files mirrors the number of paths used when we knew the eventual edits. Every automatic hit was also available by explicit lookup.",
    )
    b.para(
        "The 55 decisions beyond initial history include 46 with evidence in code, eight in requests and one in a comment. The two largest sources were dataclasses-jsonschema with 19 and JuliaSyntax with 11. A reference to the exact earlier change need not supply new information."
    )
    table = []
    for name, k in (
        ("Last 20 per file", "last20"),
        ("Last 100", "last100"),
        ("Unrestricted", "lastall"),
        ("Last five eligible", "filtered5"),
        ("Admitted path index", "paths"),
    ):
        r = all_counts["missed/" + k]
        table.append([name, f"{u['work'][k]:,}", 55 - r["decisions"], r["decisions"]])
    b.grid(
        ["Search space", "Records", "Reached", "Missed"],
        table,
        [190, 100, 96, 96],
        dy=19,
        highlight=(2,),
    )
    b.caption(
        "Reach within the 55.",
        "We counted all results of each query before removing overlap with the initial search. Eligible restricts history to calendar releases before truncation. The path index matches any location offered to the author.",
    )
    q = [
        x
        for x in rows("issue-census")
        if x["issue_history"] == "0"
        and int(x["depth"] or 0) > 100
        and x["assessment"] in ("preserve", "revise")
    ]
    a, c = sorted(q, key=lambda r: int(r["depth"]))
    assert [int(x["depth"]) for x in [a, c]] == [103, 285]
    b.para(
        "The last two leads were "
        + link(a["earlier_pr"], "parser recovery in JuliaSyntax")
        + " at depth 103 and "
        + link(c["earlier_pr"], "sentinel equality in xarray")
        + " at depth 285. Within the eligible releases they ranked 19th and sixth by recency. An index can shorten the path to a release considerably."
    )
    b.note(
        "We counted commits, without pricing the discovery and ranking steps. The index and logs can point to additional decisions of their own. The next comparison includes those records too."
    )


def budget(b):
    b.page("same-files", "Appendix   /   Issue search", "The same files, different lists")
    d = data("control-results")
    e = data("control-coverage")["increment"]
    assert e["prior"] == 165 and e["extra"]["regional"]["first"] == 20
    b.lead(
        "Of 2,522 distinct candidates in the combined file results, 363 carried a decision on 202 assignments. The initial history search already reached at least one on 165 of those assignments."
    )
    b.para(
        "We retained 1,554 judgments and found 49 decisions among the other 968 pairs with routes hidden. Each calendar release counts once per job."
    )
    pool = []
    for name, key in (
        ("Automatic", "automatic"),
        ("Regional", "regional"),
        ("Whole file", "whole_file"),
        ("Path index", "file_index"),
        ("File log", "log"),
        ("Union", "union"),
    ):
        x = d["all"][key]
        y = d["additional"][key]
        pool.append(
            [
                name,
                f"{x['n']:,}",
                x["decisions"],
                x["with_any"],
                f"{y['n']:,}",
                y["decisions"],
                y["with_any"],
                e["extra"][key]["first"] if key != "union" else 202 - 165,
            ]
        )
    b.grid(
        ["Pool", "All", "Hits", "Jobs", "Extra", "Hits", "Jobs", "First"],
        pool,
        [110, 52, 48, 49, 66, 51, 51, 55],
        dy=20,
        highlight=(1, 4),
    )
    b.caption(
        "Taking every eligible return.",
        "Extra excludes the initial history hits. We report records, pairs carrying a decision and jobs with a decision in each set. First counts jobs on which the initial search found no decision within this review.",
    )
    b.head("Match the number of regional results per job")
    records = []
    for name, key in (
        ("Regional", "observed"),
        ("Index, recency", "path_depth"),
        ("Index, discussion", "bm25"),
        ("Index, patch", "code"),
        ("Index, both", "combined"),
        ("Auto then index", "hybrid"),
        ("Log, recency", "log_path_depth"),
        ("Log, both", "log_combined"),
    ):
        x, y = [d[a]["regional_budget"]["methods"][key] for a in ("all", "additional")]
        records.append(
            [name, *[int(v[k]) for v in (x, y) for k in ("inspected", "jobs", "revisions")]]
        )
    b.grid(
        ["Ranking", "All", "Jobs", "Revise", "Extra", "Jobs", "Revise"],
        records,
        [130, 60, 52, 63, 62, 52, 63],
        highlight=(0, 7),
        dy=17,
    )
    b.caption(
        "Matching separate allowances for All and Extra.",
        "Revise counts pairs that call for a change. Both combines the ranks of earlier discussion and patch. Auto preserves automatic hits and fills remaining slots with the fused index. Some jobs lack enough eligible commits.",
    )
    b.para(
        "Ranked logs gained 17 jobs and lost 12 against regional lookup before excluding history hits. At the automatic delivery limit, automatic returns and ranked logs each covered 38 jobs, seven unique to each."
    )
    b.note(
        "The 96 repeats sampled 32 of each main class. We reproduced 75 labels and 85 decisions about presence. Although 93 revision indicators agreed, none of the three original revisions repeated. Two became preservation and one unrelated."
    )


def collected(b):
    d = data("inventory")
    x = d["first"]
    assert (
        x["n"] == 3966 and x["decisions"] == 532 and x["releases"] == 298 and x["repeated"] == 112
    )
    b.page("recurrence", "Appendix   /   Decision audit", "How often did earlier work recur?")
    b.lead(
        "Seven reviews linked 298 earlier changes to decisions on 302 later requests in 39 projects. For 112 changes we identified a consequence on more than one later request. One earlier change appeared in eleven."
    )
    b.para(
        "We joined 4,544 readings from nominations, file and link reviews, warnings and issue searches. The first judgment on each pair covers 3,966 pairs on 712 of 952 assignments. Two selections alone had found 431 decisions on 258 jobs."
    )
    b.head("What would the reader have to find?")
    b.para(
        "We identified 455 earlier choices worth keeping and 77 to revisit. Of these 532 pairs, the request gave a clue in 99, available comments in 19 and code or tests in 414. None required relying only on an old discussion under this rubric. A clue can be partial or hard to find. Decisions made privately may never appear in this sample."
    )
    b.para(
        "The median delay from release to the later request was 186 days. In 166 pairs at least a year passed. Multiple releases can concern the same rule."
    )
    table = []
    for title, key in (
        ("First reading", "first"),
        ("Last reading", "last"),
        ("Agree on presence", "binary_stable"),
        ("Agree on label", "stable"),
        ("In the calendar", "calendar"),
    ):
        r = d[key]
        table.append(
            [
                title,
                f"{r['n']:,}",
                r["labels"]["preserve"],
                r["labels"]["revise"],
                r["releases"],
                r["with_any"],
            ]
        )
    b.grid(
        ["Rule", "Pairs", "Keep", "Revise", "Sources", "Jobs"],
        table,
        [148, 62, 60, 70, 77, 65],
        dy=20,
        highlight=(0,),
    )
    b.caption(
        "How counts change with the treatment of disagreement.",
        "Agreement rows retain singly reviewed pairs. The last row includes only earlier releases on the project calendar. Sources and Jobs count distinct earlier changes and later assignments with at least one decision.",
    )
    b.head("Where repeat readings diverged")
    b.para(
        "Of 578 further readings of 513 pairs, 442 agreed exactly with the first and 504 agreed on decision presence. Forty decisions disappeared and 34 were added. Seventy pairs first appeared as alerts and later as ordinary candidates."
    )
    b.para(
        "In "
        + link("https://github.com/jetstreamapp/soql-parser-js/pull/99", "SOQL 99")
        + ", the title drew attention to a null check. The same change also limited grouped relationship handling to arrays. "
        + link("https://github.com/jetstreamapp/soql-parser-js/pull/114", "Change 114")
        + " fixed single fields. The third reading missed that second change. Both previous readings and the later direct check caught it."
    )
    b.note(
        "One AI assessor carried out all seven reviews. Repeats were uneven and often selected by the earlier label. Agreement measures this reader’s consistency on the selected cases."
    )


def shifted(b):
    r = data("revisit-results")
    assert r["first"]["action"]["match"] == 134 and r["full"]["with_any"] == 301
    b.page("changed-lines", "Appendix   /   Decision audit", "One patch, two instructions")
    b.lead(
        "The most instructive disagreement was about an optional enum. A later fix preserved the rule that matters to the caller. It changed the test that determines when the rule applies."
    )
    notes = {int(x["number"]): x for x in rows("revisit-checks")}
    z = notes[137]
    assert z["first"] == "preserve" and z["assessment"] == "revise"
    b.para(
        link(z["earlier_pr"], "Change 110")
        + " allowed a decoder to keep an unknown enum value when validation was disabled. "
        + link(z["issue"], "Issue 134")
        + " showed this failed for an optional field. "
        + link(z["pr"], "Change 135")
        + " unwrapped the optional type before checking whether it was an enum. The first reading focused on the behavior to keep. The second focused on the guard to change."
    )
    b.head("Return to the line the later patch removed")
    b.para(
        "We checked 2,902 paths across the reviewed assignments and traced 12,264 removed lines back to their first-parent commits. For every earlier change directly implicated, the same assessor reread the evidence with that passage marked. Ratings and routes were hidden. Some examples were familiar."
    )
    table = []
    labels = [
        ("Preserve", "preserve"),
        ("Revise", "revise"),
        ("Pointer", "pointer"),
        ("Unrelated", "unrelated"),
    ]
    for label, k in labels:
        q = r["first"]["all"]["table"][k]
        table.append([label, *[q.get(v, 0) for _, v in labels], sum(q.values())])
    b.grid(
        ["First reading", "Preserve", "Revise", "Pointer", "Unrelated", "Total"],
        table,
        [117, 81, 68, 69, 88, 59],
        dy=21,
        highlight=(0,),
    )
    b.caption(
        "All 145 pairs where the later patch removed a line owned by the earlier change.",
        "Columns show the new reading. The decision count fell by one. Revision judgments rose by twelve. Substituting only these targeted readings in the full inventory gives 531 decisions on 301 requests and 89 revisions.",
    )
    b.para(
        "Thirteen preservation judgments became revisions and three went the other way. A useful handoff might distinguish the behavior to keep from an assumption that can expire. This review cannot tell how often either instruction would alter a repair."
    )
    b.head("Can a different reading reverse the search comparison?")
    values = [
        v
        for v in rows("decision-stability")
        if v["scope"] == "additional" and v["objective"] == "decision"
    ]
    assert [(int(v["low"]), int(v["high"])) for v in values] == [(-1, 4), (-11, -10), (-21, -17)]
    b.para(
        "We fixed both ranked lists and allowed each pair any of its recorded judgments. A shared pair received one judgment for both methods. Summing the best and worst attainable differences on each assignment gave the possible range of regional jobs minus ranked history jobs after initial search."
    )
    b.para(
        "At matched depth 11 of 781 pairs had disputed relevance. The difference ranged from −1 to +4 jobs. Limiting each route to one record gave −11 to −10, and to three gave −21 to −17. Those caps allow different numbers of records."
    )
    b.note(
        "These ranges hold the candidate sets fixed and condition on one assessor’s readings. They exclude unseen mistakes. Line ownership uses the future patch and cannot guide the worker at opening."
    )
