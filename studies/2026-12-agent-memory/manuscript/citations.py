"""Follow references to prior work in the pinned Git histories."""

from .layout import data, link, rows


def revision(n, stage, name):
    r = rows("citation-readings")[n - 1]
    assert int(r["index"]) == n
    return link("https://github.com/" + r["project"] + "/commit/" + r[stage], name)


def reuse(b):
    d = data("cited-assessment")
    assert [d[k]["directed"] for k in ("engineering", "revert")] == [50, 10]
    b.page("citations", "13   /   Public histories", "A decision returns ten years later")
    b.lead(
        f"Phoenix {revision(595, 'earlier', 'removed an example')} that read the environment at the wrong time. It would break during deployment. Templates teach developers what to copy."
    )
    b.para(
        f"After 4,798 intervening changes, a {revision(595, 'later', 'new patch')} taught generated applications to get a port from the environment at runtime. Its author cited the old change. The two edits had no file in common. With the citation hidden, the old message ranked 191st in a search combining Git history, line attribution and message text."
    )
    b.head("How often does a particular earlier point come up?")
    b.para(
        "We scanned 93,737 mainline changes from 2021 through 2025 in the 78 public histories. Of 1,430 changes with a possible reference at least a week old, we drew 768 and assessed one reference per change. Half concerned a correction, revision or precedent. Some references pointed at the wrong project. We kept outright reversals separate."
    )
    table = []
    for name, label in [
        ("Repair of an earlier change", "fix"),
        ("Revision of a choice", "change"),
        ("Precedent carried forward", "keep"),
        ("Engineering connections", "engineering"),
        ("Explicit reversal", "revert"),
    ]:
        r = d[label]
        table.append([name, r["n"], r["claims"], r["fates"]["S"], r["fates"].get("Q", 0)])
    b.grid(
        ["Relationship", "Pairs", "Claim", "Kept", "Qualified"],
        table,
        [213, 49, 67, 65, 88],
        highlight=(3,),
        dy=21,
    )
    b.caption(
        "One statement per earlier change.",
        "We extracted an assumption, reason or checkable goal from the old message alone. Kept and Qualified require the later message to take up that specific point. A later bug in the same code was insufficient. The fourth row totals the first three.",
    )
    b.head("When would an extra route help?")
    b.para(
        "In the 50 engineering cases with an explicit connection to the statement, the nearby code already showed it 14 times. Five combined Git results showed it in 28, including all 14. In another 11, at least one source gave a clue. In 11 neither did. The Phoenix files hinted at runtime configuration. They did not explain the old deployment failure."
    )
    b.para(
        "Of the 22 cases without a direct answer, only four touched a production path shared with the earlier change. A record attached to the old lines alone may be as hard to discover as the original message. A team might instead index the deployment decision by the concept or customer it governs."
    )
    b.note(
        "This is an audit of recorded dependencies at review time. The author could cite the change precisely because it survived. It gives no frequency of missing knowledge and no estimate of agent performance."
    )


def sample(b):
    d = data("citation-labels")
    totals = data("citation-counts")
    assert totals["all"]["later"] == 2197 and totals["lagged"]["multiple"] == 367
    b.page(
        "reference-frame", "Appendix   /   Recorded decisions", "Which references can we believe?"
    )
    b.lead(
        "A pull request number is easy to copy. A dependency update can import another project’s release notes, including a number that happens to match local work."
    )
    b.para(
        "At each of the 240,651 mainline entries we kept the first parent for order and used the committer date for elapsed time. There was no shared revision across mirrors. For the five years under study we looked for an unambiguous earlier commit identifier of at least seven digits or the number of a unique earlier pull request in a standard merge or squash title. We excluded the later change’s own title number."
    )
    b.para(
        "We found 3,294 pairs in 2,197 later changes. A week of separation left 2,420 pairs in 50 projects. Of 1,430 later changes, 367 named several candidates. We picked one reference per change and 768 of the changes by separate hash orderings. The methods for recovering a source use all pairs. The message readings give one vote per selected change."
    )
    table = []
    for title, k in [
        ("Full revision", "full"),
        ("Short revision", "short"),
        ("Qualified number or URL", "link"),
        ("Number alone", "number"),
        ("All", None),
    ]:
        r = d["by_form"][k] if k else d["all"]
        table.append(
            [title, r["sample"]["n"], r["engineering"]["n"], r["reversal"]["n"], r["codes"]["X"]]
        )
    b.grid(
        ["Strongest identifier", "Read", "Engineering", "Reversal", "Wrong source"],
        table,
        [163, 49, 88, 80, 102],
        dy=21,
        highlight=(4,),
    )
    b.caption(
        "The remaining 50 readings.",
        "We recorded 31 administrative references, 17 weaker leads and two unresolved cases. The message view omitted changed paths outside the messages, retrieval results and later test scores. All pairs keep their original codes.",
    )
    b.head("Two projects shape the result")
    b.para(
        "Django supplied 266 of 384 engineering connections. Of the 247 wrong matches, 225 came from aiohttp. Removing both projects left 115 engineering connections among 241 changes. Restricting the evidence to full revision IDs alone would select a different mix of projects and rollbacks."
    )
    b.para(
        "The 384 connections covered 338 earlier changes in 29 projects. The median separation was 182 days and about 390 intervening changes. Thirty sources appeared more than once, one six times. In 11 pairs an earlier change itself cited an older source in the engineering sample."
    )
    b.note(
        "The assessor repeated 77 shuffled readings without the first labels. All relationship and consequence labels matched, as did 76 reason labels. One source received inconsistent reason labels across its appearances. Recognition can inflate agreement."
    )


def selection(b):
    d = data("cited-assessment")
    r = d["engineering"]
    assert (r["original"], r["claims"], r["prior"]["0G"]) == (190, 223, 42)
    b.page("one-point", "Appendix   /   Recorded decisions", "What could an earlier writer save?")
    b.lead(
        "In 333 of the 384 engineering cases the later message spelled out a consequence of the old work. We still need an earlier statement the writer could have saved, and evidence that this particular statement mattered later."
    )
    b.head("Read each earlier message by itself")
    b.para(
        "The first reading considered both messages together. In 190 engineering pairs the old message included an objective, constraint or tradeoff. In 167 we saw this and a later consequence. This broad rule cannot show that the two refer to the same choice."
    )
    b.para(
        "We reread all 421 distinct earlier messages from the engineering and reversal groups in shuffled order. We hid the later messages and judgments. We took the first explicit dependency, mechanism or risk, otherwise the first testable goal. Across unique messages this gave 145 explanations and 99 goals. Repeated citations of a source keep the same statement."
    )
    b.head("Now compare that statement with each later message")
    table = []
    for title, k in [("Reason or assumption", "R"), ("Behavioral goal", "G")]:
        values = [r["intersections"].get(k + key, 0) for key in "SQLU"]
        assert sum(values) == r["origins"][k]
        table.append([title, sum(values), *values])
    for title, k in [
        ("All claims", "engineering"),
        ("First mark also present", "engineering_prior"),
        ("Outside Django", "engineering_without_django"),
        ("Reversals", "revert"),
    ]:
        v = d[k]
        table.append([title, v["claims"], *[v["fates"].get(code, 0) for code in "SQLU"]])
    b.grid(
        ["Earlier text", "Claims", "Kept", "Qualified", "Unstated", "Unsure"],
        table,
        [167, 57, 50, 78, 72, 58],
        dy=20,
        highlight=(2,),
    )
    b.caption(
        "Pairs with a claim.",
        "We could extract no qualifying statement in 161 engineering pairs and 50 reversals. The first two rows sum to All claims. The next two are overlapping subsets. Reversals form a different group. A qualification takes priority over continued use.",
    )
    b.para(
        "The later reader saw a statement and the later message, with first ratings and ranks hidden. For 171 of 223 engineering claims the result was unstated. A reason to change a method can survive a new implementation. A reversion alone does not establish that the original goal was wrong."
    )
    b.para(
        "The two readings used different thresholds. In 42 pairs the isolated reading accepted a goal that lacked the first reason mark. Requiring both marks left 41 of the 50 connections. Outside Django we found 26 clear connections across 118 engineering pairs."
    )
    b.note(
        "The second exercise followed the aggregate Git results. The same assessor made both sets of judgments. It could remember the pairs. Extracting one stated point misses implicit knowledge and other claims in the same message."
    )


def examples(b):
    b.page(
        "cited-examples", "Appendix   /   Recorded decisions", "Four reasons to revisit a change"
    )
    b.lead(
        "We chose these examples from their messages before seeing retrieval results. The older and newer changes are linked. The first Git search combines recency, line attribution and message text. The parent code window includes up to ten lines around each edit."
    )
    b.head("Vyper   /   An assumption fails after eight days")
    b.para(
        f"To handle internal function calls from constructors, the compiler {revision(482, 'earlier', 'began including every internal function')} in initialization code. The optimizer was expected to remove unused functions. It missed some cases involving nested functions and loops. The {revision(482, 'later', 'repair')} restored a reachability check. A nearby comment stated the assumption and Git ranked the original change first. One other message described the alternative design."
    )
    b.head("Moto   /   A fix preserves the old objective")
    b.para(
        f"Empty queues had been expensive to poll. {revision(744, 'earlier', 'Waiting for a notification')} cut the wakeups. An existing message could become visible again without another arrival. The {revision(744, 'later', 'repair 29 days later')} checked periodically while keeping a much slower rate than the former ten millisecond interval. Code showed part of the mechanism. The first Git result gave the CPU rationale."
    )
    b.head("Django   /   A deletion survives the tests")
    b.para(
        f"The team {revision(611, 'earlier', 'removed a property')} from a query component. The change passed the tests. After 1,157 intervening changes, a {revision(611, 'later', 'crash during aggregation')} led to a reversal and new tests. The old message ranked eighth. Blame on the later lines had no credit to give the removal. We counted this as an explicit reversal."
    )
    b.head("Phoenix   /   A convention crosses files")
    b.para(
        f"An {revision(595, 'earlier', 'example of reading configuration')} taught a pattern that failed at deployment. More than ten years later, the {revision(595, 'later', 'port setting for generated projects')} followed the same teaching principle. No file in the patch shared a name with a file in the older edit. A pure text search over prior messages ranked the old source 75th. Adding path and attribution rankings pushed it down to 191st."
    )
    table = []
    by_id = {int(r["index"]): r for r in rows("cited-substitution")}
    for title, i in [("Vyper", 482), ("Moto", 744), ("Django", 611), ("Phoenix", 595)]:
        q = by_id[i]
        table.append(
            [
                title,
                i,
                int(q["shared"]),
                int(q["within"]) or "–",
                int(q["attribution"]) or "–",
                int(q["fusion"]),
            ]
        )
    b.grid(
        ["Project", "Case", "Paths", "Per file", "Attribution", "Combined"],
        table,
        [113, 55, 63, 76, 84, 91],
        dy=18.5,
    )
    b.caption(
        "Rank of the earlier change.",
        "Paths counts shared names. Per file is the best position in the recent history of any touched file. Attribution ranks by credited production lines in the wider window. A dash means no match. Cases refer to citation-readings.csv.",
    )
