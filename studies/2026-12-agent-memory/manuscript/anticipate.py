"""Choose before observing a reference. Keep retrieval and use separate."""

import json

from .layout import DATA, data, link, rows


def selection(b):
    v = data("advance-volume")["total"]
    a = data("advance-yield")["late"]
    y = a["choices"]["rule16"]
    assert (v["eligible"], v["rule16"], y["hits"], y["unique"]) == (79011, 5139, 25, 22)
    b.page("offer", "13   /   Public histories", "Could we tell what to save?")
    b.lead(
        "The most promising time to write may be when a maintainer explains a constraint, changes several files and updates the tests. We tried acting on those clues in 78 real histories."
    )
    b.para(
        "Starting in 2020, a simple rule offered to record 5,139 of 79,011 eligible changes. It saw the current commit and the past. Only after locking these choices did we extract references from the available part of 2026. We found 247 later repairs, revisions or precedents with a documented connection at least a week old."
    )
    b.head("Work backward from the 247 later needs")
    p = [r for r in rows("advance-paths") if r["new"] == r["decision"] == "1"]
    assert len(p) == 247
    table = []
    for label, k in [
        ("Cited a related change", None),
        ("Eligible at writing time", "eligible"),
        ("Selected for a record", "rule16"),
        ("Linked and confirmed", "saved"),
        ("Also had a usable later checkout", "ready"),
        ("Returned by m3m review", "raised"),
        ("New since the parent", "fresh"),
    ]:
        t = [r for r in p if k is None or int(r[k])]
        first = sum(0 < int(r["four"]) <= 5 for r in t)
        table.append([label, len(t), first, len(t) - first])
    assert table[2][1:] == [25, 16, 9] and table[-1][1:] == [5, 5, 0]
    b.grid(
        ["Earlier source", "Cases", "In Git’s first 5", "Outside first 5"],
        table,
        [214, 55, 101, 112],
        dy=20,
        highlight=(2, 6),
    )
    b.caption(
        "How opportunities narrow.",
        "Each row is a subset of the preceding row. The reviewer sees the actual patch, with the author’s reference withheld. Git combines recent path history, line attribution, message search and patch search. The store contains pointers to changes.",
    )
    b.para(
        "The rule chose 22 distinct sources cited 25 times. Uniform sampling of the same number of changes per project would average 13.1 uses. Even so, of the 93 sources missing from the first five Git results, only nine were chosen. Two returned at review. Both already had an outstanding warning."
    )
    b.para(
        "The failure to add a new source at five in this replay has several causes. Most sources were never selected. Some reviews were unavailable. And every new warning that identified a target also pointed into the first five results. A check using fewer files added one source."
    )
    b.note(
        "This is a test of one writing rule and one way to surface a link. An author can use prior knowledge without citing it. A citation can also be incidental to completing the work. Neither actual use by an agent nor the prevalence of unrecorded decisions follows from this count."
    )


def rule(b):
    y = data("advance-yield")
    a = y["late"]
    assert (a["n"], a["sources"], a["eligible"], a["before"]) == (247, 233, 200, 19)
    b.page(
        "offer-rule", "Appendix   /   Writing in advance", "No advance knowledge of the citation"
    )
    b.lead(
        "We froze the source selection before matching references in 2026. We already knew earlier results in these projects and had read individual later changes."
    )
    b.para(
        "We followed first parents through the pinned tip. Of 135,360 changes dated from 2020 on, 79,011 had a parent and touched production code. Award three points for words suggesting a reason, two for a constraint and one each for a message of 160 characters, at least two production paths and a test change. Subtract two for routine update terms."
    )
    b.para(
        "We compared each change with up to 127 previous eligible ones in the same project. At the main budget we offered a record in the top one sixteenth of this window, rounding the number of places down. A hash broke ties. The first 15 changes could never qualify."
    )
    table = []
    for name, key in [
        ("One in 32", "rule32"),
        ("One in 16", "rule16"),
        ("One in 8", "rule8"),
        ("Message features only", "text16"),
        ("Hash alone", "tie16"),
    ]:
        r = a["choices"][key]
        table.append([name, f"{r['offers']:,}", r["unique"], r["hits"], f"{r['uses']['mean']:.1f}"])
    b.grid(
        ["Selection", "Offers", "Sources", "Uses", "Uniform mean"],
        table,
        [173, 73, 71, 57, 108],
        dy=21,
        highlight=(1,),
    )
    b.caption(
        "Which earlier changes got an offer?",
        "Sources counts distinct changes in the 247 connections. Uses includes repeated citations of those changes. The last two rows use the one-in-16 budget. The uniform mean uses each policy’s actual volume per project over the entire eligibility period, including later work. Only the highlighted policy wrote records.",
    )
    b.head("The denominator includes missed opportunities")
    b.para(
        "From 23,979 changes dated 2026, 653 had a qualifying reference. We read one pair per change. Of those, 346 named unrelated work, 31 reversed it and 29 were other or unclear. The 247 connections include 153 repairs, 41 revisions and 53 precedents across 28 projects. Nineteen sources predate 2020, counting one per use."
    )
    b.para(
        "All 25 selected connections had an earlier reason in the broad paired reading. Outside Django we selected 15 of 149, against a uniform expectation of 8.7. Of 85 at least a year apart we selected seven."
    )
    b.note(
        "The same assessor repeated 66 judgments with previous answers hidden. The category agreed on 65. The earlier reason flag agreed on 59, with all seven differences gaining that flag on rereading. We retained the original labels."
    )


def returns(b):
    d = data("advance-results")
    q = data("projected-advance-results")
    a = d["late"]
    assert [a["cost"][k] for k in ("raised", "raised_extra", "fresh", "fresh_extra")] == [
        335,
        304,
        9,
        1,
    ]
    b.page("offer-ranks", "Appendix   /   Writing in advance", "Which record gets a place?")
    b.lead(
        "We compared five messages from Git with five chosen after promoting m3m returns. If a warning moves to the front, a relevant message can fall off the list."
    )
    table = []
    for label, x in [
        ("Original sample", d["early"]),
        ("Later period", a),
        ("Later outside Django", d["late_outside"]),
        ("Later, reduced trees", q["late"]),
    ]:
        five = x["ranks"]["5"]
        v = five["raised_up_diff"]
        table.append(
            [
                label,
                x["n"],
                five["four"],
                five["fresh_up"],
                five["raised_up"],
                v["only_right"],
                v["only_left"],
            ]
        )
    b.grid(
        ["Reviews", "Cases", "Git", "New", "All", "Gained", "Lost"],
        table,
        [159, 61, 43, 52, 49, 65, 53],
        dy=22,
        highlight=(1,),
    )
    b.caption(
        "Found within five.",
        "New prioritizes returns absent from the parent’s pending list. All prioritizes every return. Both keep Git order inside each group. The last columns compare All with Git. The last two rows are alternative readings of the second. The earlier sample has a separate time window.",
    )
    b.head("The cost of a reminder")
    b.para(
        "Prioritizing every return in the later period gained two sources and displaced 17. Appending all returns instead would expand 1,235 reading positions by 304 distinct items across reviews. This found 156 of 247 compared with 154 for Git. Twenty Git results per review found 199."
    )
    b.para(
        "Just nine of the 335 returned items were new. Appending only these added one item across the 247 lists and no target. Reordering them to the front cost two first-place matches in Django. Neither of those sources left the first five."
    )
    b.head("The opportunity to return anything")
    b.para(
        "Full-tree review was possible in 163 later cases. Nine selected cases had an unresolved opportunity at the source or at review. Crediting every one could raise the count of new targets from five to 14. Even a perfect route could only return a source the writer chose."
    )
    b.para(
        "In the earlier 384 cases the rule anticipated 39 uses. Nine of these concerned the 50 specific statements, two among the 22 points missing from code and the initial Git list. Neither of those two records returned. When we had given every future source an opportunity, promoting new returns improved the four-list result from 236 to 239."
    )
    b.note(
        "New means newly visible in this comparison with the parent. It says nothing about the age or accuracy of the assertion. Every entry here is a pointer. Direct searches for records or old decisions could behave differently."
    )


def volume(b):
    a = data("advance-store")
    p = data("projected-advance-review")
    assert (a["total"]["saved"], p["total"]["saved"]) == (4248, 4913)
    b.page("offer-traffic", "Appendix   /   Writing in advance", "What reaches an ordinary review?")
    b.lead(
        "Sampling only changes with a reference hides how often a reviewer would see other records. An independent hash sampled 1,520 changes in 63 projects from the 2026 histories."
    )
    b.para(
        "We combined this sample with the 768 earlier and 653 later citation reviews. Thirty-three changes belonged to both the traffic and later citation samples. We replayed each review once per setup, giving 2,908 distinct reviews. Through the last scheduled review in each of 67 projects, the writer made 5,032 offers."
    )
    b.para(
        "Full checkouts permitted 4,248 confirmed records and 1,548 reviews. For the 29 projects where some trees failed the checks, we replayed the history with a smaller worktree. The alternative series kept the original results everywhere else. It gave 4,913 confirmed records and covered all reviews."
    )
    table = []
    for key, label in [("all", "All sampled"), ("no_week", "No week-old match")]:
        for tag, d in [("Full", a), ("Reduced", p)]:
            q = d["traffic"][key]
            table.append(
                [
                    label,
                    tag,
                    q["checked"],
                    f"{q['raised']['total']:,}",
                    q["raised"]["any"],
                    q["fresh"]["total"],
                    q["fresh"]["any"],
                ]
            )
    b.grid(
        ["Group", "Trees", "Checked", "Entries", "Lists", "New", "Lists"],
        table,
        [128, 66, 64, 60, 52, 58, 54],
        dy=23,
        align="llrrrrr",
        highlight=(1,),
    )
    b.caption(
        "How many lists contained at least one item?",
        "Entries counts all returned records, followed by the number of nonempty reviews. The last two columns repeat the count for new items only. The first two rows cover 1,520 scheduled reviews. The last two cover 1,487 without a matching reference at least a week old.",
    )
    b.head("Old warnings dominate")
    b.para(
        "Of 6,803 entries in the alternative series, 6,762 already occurred on the parent’s pending list. The longest return had 179 entries. Looking only at new items left at most two, with a nonempty list in 35 of 1,520 reviews. Of these 35, only one had a matching citation at least a week old."
    )
    b.para(
        "A reviewer might care about an uncited decision. A system might clear a warning, suppress repeats or show nothing. We counted opportunities to inspect a source. We left all prior warnings open and did not measure interruptions in anyone’s workflow."
    )
    b.note(
        "With a full checkout we could check 813 of the 1,520. We know very little about the missing reviews without assumptions. The reduced worktree provides a second measurement with different opportunities for matching."
    )


def competition(b):
    x = data("competing-results")["disputes"]
    assert x["lost"] + x["added"] + x["content"] == 28
    b.page("competing-paths", "Appendix   /   Writing in advance", "A destination can look unique")
    b.lead(
        "In a reduced checkout, one surviving line looked like the only match for a recorded location. The line was ‘import math’. In the full tree there were ten matches."
    )
    b.para(
        "We retained the complete Git objects and the diff. For the alternative series we placed only ordinary production files previously or currently proposed for links on disk. The paths were cumulative. Each was checked against the matching Git blob. No symlinks, submodules or project instructions were materialized."
    )
    table = []
    for name, key in [
        ("Offers using future citations", "citation"),
        ("Offers in mainline order", "advance"),
    ]:
        a = data("projected-" + key + "-review")["total"]
        table.append([name, a["affected"], a["common"], f"{a['items']:,}", a["discrepancies"]])
    b.grid(
        ["Replay", "Projects", "Reviews", "Checks", "Differences"],
        table,
        [186, 68, 72, 73, 83],
        dy=23,
    )
    b.caption(
        "Only projects replayed both ways.",
        "A check pairs one common review with a record written in both histories. A difference can change a flag or whether the record appeared. The earlier series had one flag change in Xarray. Adding the file where the code moved restored the full-tree result.",
    )
    b.head("Resolving 28 differences in the second series")
    b.para(
        "Across 18 reviews of 18 distinct sources in eight projects, the smaller checkout lost 15 returns, added nine and changed four flags. All 28 were pending in both histories. None was a citation target for the review in question."
    )
    b.para(
        "We isolated each record and compared the parent and review separately. Querying the committed revision directly with m3m show --at reproduced the full working tree in every case. At review, supplying the omitted production destinations restored all location states for 15 cases."
    )
    b.para(
        "For the other 13, we also restored omitted paths such as templates, tests and stubs, and files with competing copies of a selected line. In eight of the 13, multiple matches mattered. Every location then agreed with the full tree, as did every return."
    )
    b.note(
        "The overlap tests a failure mode where full trees are available. It cannot certify trees that were never opened. A change to what is visible on disk can alter an apparent gain or loss even when no repository evidence has changed."
    )


def default(b):
    (record,) = map(json.loads, (DATA / "competing-hit.jsonl").read_text().splitlines())
    x = data("competing-results")["hit"]
    assert x == dict(unchanged=True, spaces=False, parentheses=False, restore=True)
    base = "https://github.com/pydata/xarray/"
    refs = [base + "commit/" + t["head"] for t in record["result"]]

    def excerpt(n, title):
        row = record["statements"][n]
        return link(base + f"blob/{row['head']}/{row['path']}#L{row['start']}-L{row['end']}", title)

    b.page("offer-xarray", "Appendix   /   Writing in advance", "A reminder from a repeated line")
    b.lead(
        "With the reduced worktree, the sole new top-five source in the 247 later cases came from Xarray. The source was relevant. Removing two spaces made the reminder disappear."
    )
    b.para(
        f"An {link(refs[0], 'earlier change')} made keeping attributes the default. After 368 days and 390 intervening changes a {link(refs[2], 'later extension')} addressed which attributes idxmin and idxmax should retain. It cited the earlier change. The four Git lists ranked that source seventh. A new m3m return promoted it to second."
    )
    b.para(
        f"The {excerpt(0, 'release notes')} and {excerpt(1, 'a test')} in the parent already established the default. The {excerpt(2, 'old implementation')} copied attributes from the index result. The {excerpt(3, 'new implementation')} took them from the coordinate whose labels it returned. A {excerpt(4, 'new test')} distinguished the two. Remembering the default alone would leave this choice open."
    )
    b.head("What made the notice appear?")
    b.para(
        "The record had eight selections. One followed a call to the default setting in the function where(), from line 729 to line 794. At review the original call was on line 789. A second, identically written call on line 1001 made the old selection ambiguous."
    )
    table = []
    for label, who in [
        ("Original assignment", "unchanged"),
        ("No spaces around the assignment sign", "spaces"),
        ("Parentheses around the same value", "parentheses"),
        ("Original bytes restored", "restore"),
    ]:
        table.append([label, "Ambiguous" if x[who] else "Line 789", "Yes" if x[who] else "No"])
    b.grid(
        ["Spelling of the new line", "Old selection", "Returned"],
        table,
        [271, 117, 94],
        dy=21,
        highlight=(
            0,
            3,
        ),
    )
    b.caption(
        "Two independent registrations produced the same four results.",
        "Only the new line varied in the file read by review. We held the actual commit range and Git ranking fixed. Python syntax trees were equal after omitting source positions. The other seven selections resolved in every variant.",
    )
    b.para(
        "A record came back for a genuine dependency through a fragile route. The change in its rank is real. This example gives no evidence that the reviewer lacked the underlying rule, or that a different spelling of the same repair is less safe."
    )
    b.note(
        "The full checkout failed the original screen. We used a reduced worktree. For the unmodified parent and review, every selection matched the committed view of that same record."
    )
