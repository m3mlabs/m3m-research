"""Retrieve cited revisions at review with and without linked pointers."""

from .citations import revision
from .layout import data


def catalog(b):
    s = data("citation-store")["total"]
    assert s["offered"] == 4535 and s["cited"] == 1816 and s["performed"] == 984
    b.page("enrichment", "Appendix   /   Historical review", "If we knew what would come back")
    b.lead(
        "We gave the store a large advantage. We offered to record every change that would later attract a qualifying reference. We used only the earlier edit to choose its locations."
    )
    b.para(
        "The author’s later message gives us a target to look for. Hide that message and keep the diff against the first parent, including tests. Could a reviewer have found the earlier source by the time the later patch was ready? We count matches even when an author cited the wrong project, then separate the assessed engineering links."
    )
    b.head("One store per project, in mainline order")
    b.para(
        "Alongside the cited revisions we included about one in 64 others, selected by hash. A change could be both a chance to check the store and a new opportunity to record something. We always ran review first. Each record identified one release and suggested checking its tests. It supplied no interpretation of why it might matter."
    )
    table = []
    for label, key in [
        ("Offered a record", ""),
        ("Full tree passed checks", "_safe"),
        ("At least one usable span", "_spans"),
        ("Linked and confirmed", "_registered"),
        ("Of which, after one retry", "_rescued"),
        ("Final linked spans", "_sites"),
    ]:
        x, y = (s[k + key] for k in ("cited", "other"))
        table.append([label, f"{x:,}", f"{y:,}", f"{x + y:,}"])
    b.grid(
        ["At the earlier change", "Cited", "Other", "Total"],
        table,
        [230, 82, 84, 86],
        dy=19.5,
        highlight=(3,),
    )
    b.caption(
        "Where offers stopped.",
        "We selected up to eight substantive changes in production files, in file and line order. A rejected set got one retry with more distinctive endpoints. A release could have several linked spans. The first 80 production paths and a four MiB file limit applied.",
    )
    b.para(
        "We excluded trees with submodules or embedded agent instructions. Of 1,430 later changes in 50 projects, 984 passed at both parent and review. All 1,430 stay in the denominator. The same change can supply several citations, giving 2,420 pairs."
    )
    b.para(
        "A later check used only the files selected for possible links in each affected project. Keeping fewer files can hide competing matches, so we tested both versions at the reviews they had in common."
    )
    c = data("citation-builds")
    assert c["common"] == 1477 and c["complete"] == 5883
    b.note(
        "We used m3m 0.1.2 in isolation. After a debug process timed out in Argo we started over with an optimized build from the same source. All 1,477 overlapping scheduling records agreed. We also handled a plural size refusal in SwiftSyntax under the existing one-retry rule. The archive documents both interruptions."
    )


def queues(b):
    v = data("citation-comparison")["engineering"]
    c = v["coverage"]
    assert (v["checked"], v["unsupported"], v["limit"]) == (373, 12, 299)
    assert [c[k] for k in ("saved", "linked", "returned", "repeat", "fresh")] == [
        315,
        170,
        143,
        74,
        69,
    ]
    b.page(
        "fresh-return", "Appendix   /   Historical review", "Which warnings belong to this edit?"
    )
    b.lead(
        "An m3m review can point to an earlier release even when it was already waiting for attention. We counted a return as new only when it was absent from the parent’s pending list."
    )
    b.para(
        "Take the 384 assessed repairs, revisions and precedents. The cited change had a record in 315. A registered file shared a path with the new edit in 170. Review returned the target in 143, including 74 where it was already pending. Only 69 were new."
    )
    table = []
    for label, key in [
        ("Pending at the parent", "pending"),
        ("Returned by review", "returned"),
        ("New in review", "fresh"),
        ("Pending or returned", "either"),
    ]:
        z = v["effort"][key]["all"]
        table.append([label, f"{z['total']:,}", f"{z['median']:g}", z["p90"], z["maximum"], c[key]])
    b.grid(
        ["List", "Entries", "Median", "90th pct.", "Maximum", "Targets"],
        table,
        [148, 68, 65, 65, 71, 65],
        dy=21,
        highlight=(2,),
    )
    b.caption(
        "List size per later review.",
        "The last column counts reviews containing the cited source. The entry count includes other releases and repeat appearances. Unavailable reviews contribute zero. A pending entry may describe a still valid decision. No one cleared this experimental queue.",
    )
    b.head("How much have we already found?")
    b.para(
        "In 71 reviews a reader would have seen a new return. Of the 73 entries in those lists, 69 were targets. The experiment selected records using knowledge of future citations. This fraction is especially sensitive to that advantage and to choosing reviews with a documented connection."
    )
    b.para(
        "Ten lines of context in Git attribution already located 67 of the 69 new targets. At five places, combining history, attribution and message search located 66. Reading all returns in addition to those five would add 26 targets, at the cost of checking up to 57 entries against the shortlist at a single review."
    )
    b.para(
        "Suppose instead that the first result is all a reviewer will read. The combined Git list led with 99 targets. Promoting new returns to the front in Git order gained 20 and lost none. Of these gains, 17 were already within the first five. The main contribution here was moving a familiar source up the list."
    )
    b.note(
        "We ran 373 of 384 reviews. Twelve target checks could be affected by a skip at review or an incomplete historical input at the source. Counting all possible misses as hits gives at most 155 returns and 81 new returns. Other missing candidates can change the order as well."
    )


def compare(b):
    d = data("citation-patch-summary")
    g = d["engineering"]
    assert [d["corpus"][k] for k in ("revisions", "shortened", "short_queries")] == [
        176602,
        1260,
        7,
    ]
    assert g["changes"]["four"] == dict(both=187, neither=146, only_left=2, only_right=49)
    b.page("patch-search", "Appendix   /   Historical review", "Search inside the earlier patch")
    b.lead(
        "A developer can describe a change without naming the setting it affects. Searching the diff gives the reviewer a second chance to find the setting, including examples in tests."
    )
    b.para(
        "Our first search combined the recent history of changed paths, first-parent blame within ten lines of changed production code, and BM25 on prior messages. Queries used the changed paths and added and removed production lines. For each candidate we added 1 / (60 + rank) across lists. More recent changes won ties."
    )
    b.para(
        "After reading the first results, we added a fourth list. We searched the text of earlier patches with the text of this patch, including tests and documentation. Both text searches used up to 32 distinctive terms, weighted by frequency and rarity in the preceding history. The query and collection both changed."
    )
    table = []
    for title, k in [
        ("Three Git lists", "fusion"),
        ("Three, new returns first", "priority"),
        ("Patch search alone", "patch"),
        ("Four Git lists", "four"),
        ("Four, new returns first", "four_up"),
        ("First of each list, then combined", "first"),
        ("First of each, new returns first", "first_up"),
    ]:
        x = g["ranked"][k]
        table.append([title, x["1"], x["5"], x["20"], d["engineering_outside"]["ranked"][k]["5"]])
    b.grid(
        ["Policy", "First", "Top 5", "Top 20", "Outside Django"],
        table,
        [208, 50, 52, 66, 106],
        dy=19,
        highlight=(3, 4),
    )
    b.caption(
        "Cited revision found in 384 engineering cases.",
        "The final column shows top five in the other 118. Reading all four lists to depth five, a median of 15 distinct candidates, found 291 of 384. The first 20 from a single combined list found 297.",
    )
    b.para(
        "Adding patch search at five gained 49 sources and displaced two. Promoting new returns then gained three and lost none. At one place the same promotion gained 17 and lost one. All three additional hits at five came from Django."
    )
    b.note(
        "Caps affected 1,260 of 176,602 indexed changes and seven of 1,430 queries. We took the first 256 KiB of each diff. With neither a store input warning nor a shortened query, 84 engineering cases remained. Four lists found 47 at five, with or without promotion. This subset changes the mix of projects."
    )


def specific(b):
    d = data("citation-patch-summary")
    a = data("cited-access")["engineering"]
    assert a["returned"]["extra"] == [654, 561, 514] and a["fresh"]["extra"] == []
    b.page("claimed-returns", "Appendix   /   Historical review", "Finding a particular reason")
    b.lead(
        "A reviewer who knows a method changed still needs to know why. We separated the 50 engineering cases where the later author engaged with one specific earlier statement."
    )
    b.para(
        "A reading of local code and the first five Git messages found the statement in 28. Across these 50, 40 older sources had an m3m record. Review returned 21 of them, 11 newly. All 11 were already among the first five Git results."
    )
    table = []
    for name, k in [
        ("All engineering", "engineering"),
        ("Specific statement", "engineering_claims"),
        ("Point initially missing", "engineering_gaps"),
        ("Explicit reversal", "undo"),
        ("All candidate pairs", "pairs"),
    ]:
        q = d[k]
        table.append(
            [
                name,
                f"{q['n']:,}",
                *[q["ranked"][policy]["5"] for policy in ("fusion", "priority", "four", "four_up")],
                q["sets"]["all5"],
            ]
        )
    b.grid(
        ["Group", "Pairs", "Three", "Promote", "Four", "Promote", "Union"],
        table,
        [153, 52, 54, 60, 49, 60, 54],
        dy=20,
        highlight=(1,),
    )
    b.caption(
        "Sources found among five.",
        "Each promotion puts new m3m returns first within the preceding ranking. Union reads up to 20, the top five in each separate Git list. Groups overlap. These rows count source identities. Later we credit the same information coming from a different source.",
    )
    b.head("What did the extra results contain?")
    b.para(
        f"With the four lists, one new return put a specific statement back in reach. Django had decided that {revision(417, 'earlier', 'refreshing a model should clear cached relations')}. The {revision(417, 'later', 'later exception')} protected reverse relations during access to deferred fields. Searching inside patches had moved this source from fifth to seventh."
    )
    b.para(
        f"Reading every repeated warning alongside the original five would have found three additional sources. They concerned {revision(654, 'earlier', 'overlapping assignments in Vyper')}, {revision(561, 'earlier', 'a Unicode limitation in Black')} and {revision(514, 'earlier', 'argument quoting in Django')}. In Black, patch search alone found the source fifth. The combined search put it seventh."
    )
    b.para(
        "None of these three was newly raised. A system that suppresses old warnings would miss those reminders. Leaving the whole queue open imposes a different cost. In these 50 reviews the parent lists contained 9,649 pending entries in total."
    )
    b.note(
        "Across the 50, review returned 255 entries, 12 new. Twenty-two missing points were identified with the first search, so a gain there favors any different search. The four-list ranking gained three of the 22. Reading five in each list found 13. Finding a source does not settle whether it is still good advice."
    )
