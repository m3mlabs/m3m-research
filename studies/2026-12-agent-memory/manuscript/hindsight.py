"""The cited item and the particular statement a later reader might need."""

import json

from .layout import DATA, data, link, rows


def listed(k):
    return list(map(json.loads, (DATA / (k + ".jsonl")).read_text().splitlines()))


def work(b):
    r = data("statement-gaps")["all"]["all"]
    assert [r[k] for k in ("n", "first", "direct", "unresolved", "wider")] == [
        197,
        128,
        137,
        60,
        40,
    ]
    b.page("recover", "13   /   Public histories", "How far could ordinary search go?")
    b.lead(
        "An earlier choice can be recorded and still be difficult to find. In the eight hardest cases, a searcher who already knew the answer could retrieve every cited change with two search phrases."
    )
    b.para(
        "We extended the first reading to all 1,430 changes with a qualifying reference in 2021–2025, then included all 653 in the available part of 2026. We kept one reference per later change. There were 986 repairs, revisions and precedents. In 197 the later message relied on or qualified the specific point extracted from the earlier one."
    )
    b.head("Start with those 197. How many are still missing?")
    b.grid(
        ["Access added at review", "Found now", "Still missing"],
        [
            ["First five changes from four Git lists", 128, 69],
            ["Same point in local code or another result", 9, 60],
            ["First 20 combined or five from each list", 40, 20],
            ["First five messages for each search term", 11, 9],
            ["Closer attribution of the removed lines", 1, 8],
            ["Two phrases chosen after seeing the answer", 8, 0],
        ],
        [303, 84, 95],
        dy=23,
        highlight=(1, 5),
    )
    b.caption(
        "Each row adds to all preceding rows.",
        "We hid the author’s citation and used the later patch. The first five give a bounded comparison. The expansions were prompted by observed misses, use overlapping lists and can require hundreds of reads. The last row uses hindsight. We never scored an agent for this table.",
    )
    b.para(
        "The starting set favors recovery. It requires both a surviving claim and a later public acknowledgment of it. In this set, eight hard cases tell us more about finding words than about losing knowledge. Only two edits contained both phrases we tried. The other six needed something beyond copying those phrases from the patch."
    )
    b.para(
        "There was a separate problem with linking. In 34 of the 60 initial gaps the older change shared no path with the later one. None of the eight final cases produced a pointer to the cited change in the stores we could check. A record at the original address is of little help if a later worker starts elsewhere."
    )
    b.note(
        "This is an account of where evidence survived, conditional on an explicit citation. The current edit was available to the searcher. Neither assumption holds for many assignments at the start of a session."
    )


def all_pairs(b):
    d = data("lasting")
    assert (
        d["engineering_chains"]["sources"] == 847 and len(d["engineering_chains"]["middle"]) == 36
    )
    b.page("all-pairs", "Appendix   /   Statements over time", "Did the same claim travel?")
    b.lead(
        "Fixing a regression from a known release does not require repeating the release’s stated rationale. We separated references to work from references that actually carried one of its claims forward."
    )
    b.para(
        "We completed the other 662 pairs from the earlier period. The same assessor agreed on the relationship category for 67 of 67 repeats. Counting both periods gave 986 engineering references and 184 outright reversals. Their 1,018 distinct sources included 597 additional messages to read in isolation."
    )
    table = []
    for label, k, sub, sel in [
        ("First 768", "citation", "engineering", "full"),
        ("Other 662", "reserve", "engineering", "full"),
        ("Available 2026", "advance", "engineering", "full"),
        ("All engineering", "all", "engineering", "full"),
        ("Outside Django", "all", "engineering", "omit"),
        ("Reversals", "all", "reversals", "full"),
    ]:
        t = d[k][sub][sel]
        table.append([label, t["n"], t["claims"], *[t["fates"].get(c, 0) for c in "SQLU"]])
    b.grid(
        ["Readings", "Pairs", "Claim", "Kept", "Qualified", "Unstated", "Unsure"],
        table,
        [136, 48, 54, 53, 66, 69, 56],
        dy=20,
        highlight=(3,),
    )
    b.caption(
        "One earlier statement when available.",
        "Claim counts messages with an explicit explanation or checkable goal. The last four columns partition those claims. The earlier reading of the first 768 stayed fixed. The first three rows count engineering connections only.",
    )
    b.para(
        "Across 45 projects we found 640 repairs, 135 revisions and 211 precedents. The earlier statement resurfaced in 124, 30 and 43 respectively. Of 363 explicit explanations 87 returned. Of 263 behavioral goals 110 returned. The exercise gives every occurrence of the same source the same original claim."
    )
    b.head("The same source can support both directions")
    root = "https://github.com/vyperlang/vyper/commit/"
    b.para(
        f"Of 847 engineering sources, 36 also appeared as later work in the sample. One source was both sustained and qualified in distinct later messages. Vyper {link(root + '56c4c9dbc09d6310bf132cfde3fdbe1431189a9b', 'annotated folded values')} to support type checking. One {link(root + '54616d646e78033cd2b5440aea09097b87235c82', 'follow-up')} protected those checks against an overly broad exception. Another {link(root + '75fb0594ab3011491fd124abe534573dbd9ba052', 'identified expressions')} the checks missed."
    )
    b.note(
        "Multiple uses and successive revisions make these observations dependent. The year groups also have different project mixes. Their counts describe the pinned histories, with no assumption that the frequency of memory use changed over time."
    )


def substitute(b):
    d = data("statement-gaps")["all"]
    x = d["all"]
    assert x["code"]["D"] + x["git"]["D"] == 10 and x["support"] == 9
    b.page(
        "statement-substitutes",
        "Appendix   /   Statements over time",
        "A missing link or a missing fact?",
    )
    b.lead(
        "A search that misses the exact historical source can still answer the question. We read the other leading messages and nearby code for all 69 cases where the first five missed the citation."
    )
    b.para(
        "For each proposition we checked parent code within ten lines of the production edits and the first five messages in the four-list Git ranking. We hid the later message, rank order and use label. A visible implementation can establish a behavior without explaining its purpose. We counted direct evidence for the same point and partial clues separately."
    )
    table = []
    for label, key in [
        ("Explanation", "R"),
        ("Behavioral goal", "G"),
        ("Kept", "S"),
        ("Qualified", "Q"),
        ("All linked statements", "all"),
        ("Outside Django", "other"),
    ]:
        v = d[key]
        table.append(
            [
                label,
                v["n"],
                v["first"],
                v["support"],
                v["direct"],
                v["generous"] - v["direct"],
                v["n"] - v["generous"],
            ]
        )
    b.grid(
        ["Origin or use", "Pairs", "Exact", "Other", "Direct", "Clue only", "Neither"],
        table,
        [146, 48, 50, 51, 54, 71, 62],
        dy=20,
        highlight=(4,),
    )
    b.caption(
        "Earlier point available at review.",
        "Exact credits the full message containing the extracted claim. Other adds different direct support. Direct is their sum. The first two rows split the total by the kind of earlier statement. The next two split it by later treatment.",
    )
    b.para(
        "Nearby code gave six direct answers. Other messages gave four, including one already in code. Twenty of the 69 misses offered no production window to read. Three windows contradicted an old claim. A contradiction can flag a changed commitment or a regression."
    )
    b.para(
        "We kept 60 cases without direct support, including 36 with clues. One had an input limit. We had already examined 20 of the same code windows under the earlier search. Nineteen judgments matched. One partial clue became direct support."
    )
    b.note(
        "We limited each reading to 16,000 characters and knew that the cited source was absent. All results use a single assessor. The outside-Django row removes that project alone. A match does not establish the completeness of a future author’s short note."
    )


def filing(b):
    d = data("statement-routes")
    b.page(
        "source-or-gap", "Appendix   /   Statements over time", "Could a record fill those gaps?"
    )
    b.lead(
        "The 60 hard cases are a useful place to look for a mechanism. The fact that the current edit already defeated a short search makes them a poor basis for estimating an average effect."
    )
    b.para(
        "The first set of histories gave every cited source an opportunity to enter the store. The second made choices before seeing the reference. That forward rule covered the original sample and 2026. We kept the 662 additional earlier pairs outside the forward replay."
    )
    table = []
    for k, title in [("enriched", "All offered"), ("forward", "Forward")]:
        for when, caption in (
            [("early", "Earlier")]
            if k == "enriched"
            else [("citation", "Original"), ("advance", "2026")]
        ):
            for state, name in [("full", "Full"), ("projection", "Reduced")]:
                r = d[k + "-" + state + "-" + when]["gap"]
                table.append(
                    [
                        title,
                        caption,
                        name,
                        *[r[n] for n in ("n", "offered", "saved", "raised", "fresh")],
                    ]
                )
    b.grid(
        ["Rule", "Period", "Trees", "Gaps", "Offer", "Saved", "Back", "New"],
        table,
        [85, 70, 68, 50, 52, 58, 50, 49],
        align="lllrrrrr",
        dy=21,
        highlight=(4, 5),
    )
    b.caption(
        "Of the sources absent from the first five with no direct substitute.",
        "Earlier covers all 37 such gaps in 2021–2025. Original covers the 18 in the initial sample only. Back means the cited source appeared anywhere in the review. New excludes records already pending. The two worktree views cover the same cases.",
    )
    b.head("A return may be buried among other returns")
    b.para(
        "In the 37 earlier gaps, offering every target and using reduced trees yielded 146 returns across reviews. Five pointed to the desired earlier source. Only two of the five were new. All five reached the first five places if we gave all returns priority."
    )
    b.para(
        "That priority can displace useful leads on the other reviews. Across all 111 earlier cases with a specific connection, the same rule gained seven sources at five and displaced seven. Five of the gains concerned missing points. The other two already had an alternative source of direct support."
    )
    b.para(
        "In 2026, the sole return in the reduced worktrees among the 23 gaps was a pending SQLGlot item. This review had 68 returns. The new patch itself contained a search term that could take a reviewer straight to the source."
    )
    b.note(
        "We carried target identities through every step. The store held only release pointers. Interpreting the original message after a return would take additional work."
    )


def price(b):
    t = data("literal-search")["all"]
    r = t["engineering"]
    w = r["edit"]
    assert [w[k] for k in ("words", "any_new", "trade_gain", "loss", "mid")] == [
        52329,
        151678,
        28,
        32,
        132,
    ]
    b.page("term-search", "Appendix   /   Statements over time", "How much history would we read?")
    b.lead(
        "Across the 986 engineering references, continuing down the same list found 102 additional citations. A fresh keyword search at the same reading limit added 40."
    )
    b.para(
        "We took words from lines added or removed, including edits to tests and documentation. We dropped numbers, short words and likely object names in Git. A whole word had to match an earlier message. We favored uncommon words repeated in the patch, with ties broken alphabetically. For each word we started at the most recent matching change."
    )
    table = []
    for label, total, gap in [
        ("Ordinary first five", r["hit"], t["gap"]["hit"]),
        ("Trade place five for a new match", w["trade"], t["gap"]["edit"]["trade"]),
        ("Add five for the first word", r["hit"] + w["one_gain"], t["gap"]["edit"]["one"]),
        ("Add one unseen per word, up to five", w["diverse"], t["gap"]["edit"]["extra"]),
        ("Continue the original list to ten", r["ten"], t["gap"]["ten"]),
        ("Add five per word for five words", r["hit"] + w["five_gain"], t["gap"]["edit"]["five"]),
        ("Add five per word for every word", r["hit"] + w["any_gain"], t["gap"]["edit"]["any"]),
    ]:
        table.append([label, total, f"{total - r['hit']:+}", gap])
    b.grid(
        ["Approach", "Of 986", "Change", "Of 60 gaps"],
        table,
        [254, 76, 68, 84],
        dy=21,
        highlight=(0, 4),
    )
    b.caption(
        "Cited change found.",
        "The last column starts with 60 specific points without direct coverage. Each row uses the original first five as its starting point. An extra five is a maximum. A trade keeps the original list when there is no new match.",
    )
    b.para(
        "Trading one slot recovered 28 sources and lost 32. Taking the first word returned 3,691 messages across the reviews, 3,407 new. Taking one distinct result at a time added 4,801. Reading five per word over all 52,329 choices with matches meant 240,113 results. Even removing duplicates left 151,678 extra messages, a median of 132 per review."
    )
    b.para(
        "Of the 60 gaps, trying every edit word found 42. The first word found six and the first five words found 20. Adding both vocabularies, including paths from the separate production query, to the wider Git lists recovered 11 of the 20 still missing after those lists."
    )
    b.note(
        "We tried these word searches after seeing SQLGlot. A single lucky word can make one example easy. The cost of trying every word describes this procedure alone. An agent could stop earlier, try phrases or change direction as it reads."
    )


def removals(b):
    d = data("removed-lines")["all"]["engineering"]
    assert (d["left"], d["rescued"]) == (86, 1)
    (q,) = listed("moto-queue")
    (moto,) = (t for t in rows("removed-lines") if t["later"] == q["snapshots"][-1]["head"])
    b.page("old-sleep", "Appendix   /   Statements over time", "Why did the queue wait?")
    b.lead(
        "One new warning led to a real engineering goal beyond the wider lists and the keyword searches. The crucial clue was a line of code the developer was about to remove."
    )
    root = "https://github.com/getmoto/moto/"

    def src(which, line, label):
        return link(
            root + "blob/" + q["snapshots"][which]["head"] + "/" + q["file"] + "#L" + str(line),
            label,
        )

    b.para(
        f"In March 2017, Moto introduced a {src(1, 294, 'one millisecond pause')} while polling an empty queue. In December 2018 it increased the wait to {src(3, 537, 'ten milliseconds')}. The goal was to reduce CPU use. In November 2022, 1,407 days later, a developer {link(root + 'pull/1903', 'cited both changes')} when replacing the {src(4, 939, 'sleep')} with a {src(5, 945, 'wait for messages')}. The means changed and the goal survived."
    )
    b.para(
        "The later edit ranked the 2018 source 42nd. The parent showed the sleep without the reason. A record in the reduced replay that had offered every target pointed back to that change. This prompted us to try a narrower attribution."
    )
    b.head("Which changes last touched the removed lines?")
    table = []
    for n, name in [
        (0, "Just the lines"),
        (3, "Three lines either side"),
        (10, "Ten lines either side"),
    ]:
        table.append(
            [
                name,
                moto["rank" + str(n)],
                d["read" + str(n)],
                d["new" + str(n)],
                d["gain" + str(n)],
            ]
        )
    b.grid(
        ["Scope", "Moto rank", "Read", "New", "More found"],
        table,
        [182, 80, 65, 64, 91],
        dy=23,
        highlight=(0,),
    )
    b.caption(
        "Adding a list of up to five per review.",
        "Read and New sum results and distinct additions to the ordinary first five across the 986 references. More found counts additional citations. Moto rank is within that attribution alone.",
    )
    b.para(
        "One line was enough. Its last modification identified the reason. Searching this file for changes to the count of the precise ten millisecond call also isolated the 2018 revision. Looking for the introduction of sleep in general went back to 2017."
    )
    b.para(
        "Across the full set the wider lists covered 828 of 986. The two word searches left 87 outside. All three attributions together brought that to 86. Among 56 of those 86 covered by the forward rule it selected none. Offering all 67 eligible in the earlier period brought eight back, seven already pending. The new one lacked a qualifying statement."
    )
    b.note(
        "We diagnosed a successful reminder with hindsight. The same source is readily available by other means if a reviewer starts with the removed call. No one was timed or charged for this investigation."
    )


def eight(b):
    q = listed("eight-queries")
    sites = {r["before"]: r for r in listed("eight-sites")}
    assert len(q) == len(sites) == 8
    b.page("informed", "Appendix   /   Statements over time", "Knowing which words to try")
    b.lead(
        "We wrote down one pair of phrases for each of the eight remaining references. We knew the earlier messages. Seven sources came first and one came third."
    )
    b.para(
        "Starting at the parent of the later change, we searched the full first-parent messages. Both phrases had to appear in the same message, ignoring case and permitting partial words. We used no file filter, issue number or hash. We checked the results by a second scan and looked for both phrases on the changed lines."
    )
    table = []
    for t in q:
        name = {"mkosi": "mkosi"}.get(
            t["project"].split("/")[-1], t["project"].split("/")[-1].title()
        )
        mark = sites[t["before"]]["code"]
        table.append(
            [
                name,
                t["earlier"][:7],
                "  +  ".join(t["terms"]),
                sum(t["present"]),
                t["position"],
                {"D": "Direct", "P": "Partial", "C": "Contrary"}[mark],
            ]
        )
    b.grid(
        ["Project", "Source", "Terms tried together", "In edit", "Rank", "Parent"],
        table,
        [57, 59, 198, 51, 43, 74],
        align="lllrrl",
        dy=20,
        size=9,
        highlight=(2, 4),
    )
    b.caption(
        "Two queries used no phrases present in the edit.",
        "In edit counts the two strings separately. Parent describes the evidence we found after opening code, tests and documentation outside the local windows. The source column gives the first seven characters of each Git identifier.",
    )

    def place(i, j, label):
        t = q[i]
        loc = sites[t["before"]]["points"][j]
        return link(
            "https://github.com/"
            + t["project"]
            + "/blob/"
            + t["before"]
            + "/"
            + loc["path"]
            + f"#L{loc['first']}-L{loc['last']}",
            label,
        )

    b.para(
        f"In Django, the {place(2, 0, 'shared schema editor')} explained why an already interpolated query had to bypass further escaping. The new changes touched individual backends. In mkosi the {place(4, 0, 'rule on underscores')} was written as a code comment. Five parents gave direct evidence when we went beyond the original windows."
    )
    b.para(
        f"The remaining three show why an old message can help and also mislead. The {place(3, 0, 'Phoenix guide')} gave practical advice without the earlier teaching rationale. In Django the reader would have to connect two deprecations. The {place(7, 0, 'Helm implementation')} conflicted with the old decision against warnings."
    )
    b.note(
        "All eight histories preserved an answer to an informed question. This says little about the chance of asking it spontaneously. The evidence archive identifies each source range, file and version for independent review."
    )
