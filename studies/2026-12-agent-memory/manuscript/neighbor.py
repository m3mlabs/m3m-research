"""Actual registrations and lookups compared with the hypothetical whole-file index."""

from .layout import data, link, rows

LABEL = "Appendix   /   Lookup across files"


def methods(b):
    inputs = data("neighbor-counts")["total"]
    assert (
        inputs["query_tried"],
        inputs["extra_tried"],
        inputs["query_readable"],
        inputs["extra_readable"],
    ) == (1262, 3521, 1240, 1482)
    b.page("neighbor-methods", LABEL, "Filing at the original revision")
    b.lead(
        "The index above assumes that a file carries every record until the file disappears. We repeated the test with the actual m3m client. We used two separate stores for each of the 45 projects with a known engineering reference."
    )
    b.para(
        "In one history the same early score determined whether to save a record. In the other we also tried to save every change later cited by a developer. Even this use of hindsight leaves open several ways for a record to go missing. Both histories stop at the last scheduled review within the project."
    )
    b.para(
        "A saved record names the earlier revision and asks the reader to check it. We tried the first eight eligible production hunks, allowed one correction for a refused selection, then checked and confirmed each registration. No one subsequently maintained the record. Each read used the parent of the new patch and preceded any filing of that patch."
    )
    b.head("One choice of paths, two stores")
    b.para(
        "We started with the paths about to change. We then tried the same additional paths as in the file index. Unlike that index, the live test required ordinary production files with acceptable names and UTF-8 text up to four MiB. We checked up to 80 production paths per change in lexical order. We used a separate Git checkout and local store for each history."
    )
    b.grid(
        ["Read locations per policy", "Considered", "Called", "Omitted"],
        [
            ["Production paths in the new patch", "1,262", "1,240", 22],
            ["Other paths suggested by past edits", "3,521", "1,482", "2,039"],
        ],
        [252, 86, 72, 72],
        dy=23,
    )
    b.caption(
        "No substitutes.",
        "The 22 missing paths were absent at the parent. The other 2,039 omitted paths were outside the production rule. A file can count again in a later review. We issued whole-file lookups with version 0.1.2 and counted each source once per review.",
    )
    b.para(
        "We checked every returned record, including any appearing outside the named locations. Every target we found appeared at a listed site. Ranking by recency is our own choice. The exercise leaves open whether a worker would make these calls or know which result was relevant."
    )
    b.head("Did the changed checkout procedure affect filing?")
    r = data("neighbor-results")["registry"]
    assert (r["same"], r["full"]["same/same"], r["reduced"]["same/same"]) == (3797, 3223, 2425)
    b.para(
        "We reconstructed the same registrations for 3,223 common successes with the full checkout and 2,425 with the earlier reduced procedure. We found no disagreements on comparable registrations. Of 492 offers previously blocked on the full tree, 482 now succeeded. The other three dates outside the full replay also succeeded."
    )


def spelling(b):
    b.page("prefix-near", LABEL, "A missing sentence in a user guide")
    name = "scikit-build/scikit-build-core"
    origin = "fb51937db82b7e23b0d8c08b4912321339b9ebed"
    base = "216aa14ea60ee90ba4cc9f8260cbd3ab1b1e782f"
    query = "7b97ff2b37282cfef08fc39ff707511e78637c71"
    home = "https://github.com/" + name + "/"
    code = "/src/scikit_build_core/settings/skbuild_read_settings.py"
    hit = next(r for r in rows("file-routes") if r["id"] == query)
    assert hit["older"] == origin and hit["read_rank"] == "6" and hit["shared"] == "0"
    b.lead(
        f"On November 29, 2023, scikit-build-core {link(home + 'commit/' + origin, 'added a second spelling')} for a configuration option. Where X worked, skbuild.X would work too. When the project {link(home + 'commit/' + query, 'documented the option')} 175 days later, the writer cited the original change."
    )
    b.para(
        f"The later patch touched only docs/configuration.md. The earlier one changed the {link(home + 'blob/' + origin + code + '#L182-L191', 'settings reader')} and its tests. A reader starting in the guide has no shared path. Our Git list ranked the earlier commit 149th. Patch text ranked it 43rd."
    )
    b.para(
        "The forward filing rule selected the earlier change. A projection using all file types placed the record sixth when the reviewer could check up to five extra files. We selected this case because the projection made the earlier source reachable but missed a five-item cutoff."
    )
    b.head("What happened on the actual lookup?")
    outcomes = {r["policy"]: r for r in rows("neighbor-jobs") if r["id"] == query}
    cells = []
    for k, title in (("forward", "Forward"), ("enriched", "Targets added")):
        r = outcomes[k]
        assert r["opted"] == "1" and r["primary_calls"] == "0" and r["extra_calls"] == "3"
        assert r["all_rank"] == "6" and r["all_unchanged"] == "1"
        cells.append(
            [
                title,
                "Yes" if int(r["saved"]) else "No",
                r["primary_calls"],
                r["extra_calls"],
                r["all_distinct"],
                r["all_rank"] if int(r["all_hit"]) else "Absent",
            ]
        )
    b.grid(
        ["Filing", "Saved", "Direct calls", "Extra calls", "Candidates", "Rank"],
        cells,
        [110, 61, 84, 80, 83, 64],
        dy=23,
    )
    b.caption(
        "Two inventories.",
        "Only production code qualified. The record still matched its text in both histories. Both put the change in sixth place by time of integration, just beyond a five-item list.",
    )
    b.para(
        "Earlier edits to the guide suggested the settings model, the settings reader and the wheel builder. The other suggestions were a schema file and the README. Our ordinary production filter excluded both. The third suggested file was the exact reader that changed in November."
    )
    b.head("What an ordinary read could settle")
    b.para(
        f"The {link(home + 'blob/' + base + code + '#L291-L299', 'version on the eve of the documentation change')} still separated prefixed from unprefixed options. The original lines had shifted from the 180s to the 290s. A worker who followed the file relationship might recover the behavior even without finding the integration."
    )
    b.note(
        "We cannot tell how that developer found the earlier work or whether another reader would have needed it. This example illustrates the distinction between reaching a file, seeing a particular source and recovering the answer."
    )


POLICIES = (("Forward", "forward"), ("Targets added", "enriched"))


def return_path(b):
    q = data("neighbor-results")
    b.page("neighbor-stages", LABEL, "Where does a reference go missing?")
    b.lead(
        "For every 100 reviews with a known source, our forward rule chose that source about eleven times. Almost every chosen source could be filed. Looking in the changed files and their neighbors brought back about eight of the eleven."
    )
    b.para(
        "The 986 reviews cited 847 distinct earlier revisions. The forward rule offered 3,797 changes through the last scheduled reviews in these projects. Of 3,727 with an eligible selection, 3,708 could be confirmed. The inventory with hindsight made 4,568 offers and confirmed 4,345. Results on all common offers agreed."
    )
    body = []
    samples = (
        ("All", "both", "all"),
        ("Earlier", "past", "all"),
        ("Later", "recent", "all"),
        ("Outside Django", "both", "other"),
        ("Sustained or qualified", "both", "used"),
        ("Separate paths", "both", "separate"),
    )
    for label, arm in POLICIES:
        for group, period, subset in samples:
            x = q[arm][period][subset]
            body.append(
                [
                    ("F" if arm == "forward" else "T") + "   " + group,
                    x["n"],
                    x["opted"],
                    x["saved"],
                    x["primary"]["hit"],
                    x["all"]["hit"],
                    x["all"]["five"],
                ]
            )
    b.grid(
        ["Reviews", "All", "Offer", "Saved", "Paths", "More", "At five"],
        body,
        [183, 47, 46, 53, 51, 48, 54],
        dy=17.5,
        highlight=(0, 6),
    )
    b.caption(
        "The same review can enter several rows.",
        "F uses the forward rule. T also offers every target. Paths counts a return on a changed path. More allows up to five related paths. At five keeps only the latest five of those returns. Every column after All counts the cited revision at most once per review.",
    )
    b.para(
        "All 77 forward targets with a registration on a queried path came back. In the expanded inventory the same held for 543 of 543. A further four came back without such a match, in Django, Phoenix, Black and xarray. We tracked each change by its revision identifier."
    )
    b.para(
        "The extra files supplied 19 additional forward targets. They brought eleven into the first five by recency and pushed five out. On the expanded inventory 98 more returned, with 67 gains and 49 losses at five."
    )


def compare(b):
    d = data("neighbor-results")
    x = d["forward"]["both"]["all"]
    assert (x["search"]["git"]["memory_only"], x["all"]["distinct"], x["search"]["git"]["new"]) == (
        16,
        8372,
        8128,
    )
    b.page("neighbor-compare", LABEL, "The cost of appending every result")
    b.lead(
        "After deduplication the forward store supplied 8,372 results across 986 reviews. The first five combined Git results already included 244 of them. Reading all 8,128 others would have added sixteen cited changes."
    )
    columns = (
        ("Combined", "git"),
        ("Paths", "history"),
        ("Nearby lines", "nearby"),
        ("Log text", "text"),
        ("Patch text", "patch"),
        ("Reserved patch", "reserve"),
        ("All four lists", "union"),
    )
    body = []
    for title, k in columns:
        left, right = [d[arm]["both"]["all"]["search"][k] for _, arm in POLICIES]
        assert left["git"] == right["git"]
        body.append(
            [
                title,
                left["git"],
                left["both"],
                left["memory_only"],
                f"{left['new']:,}",
                right["both"],
                right["memory_only"],
                f"{right['new']:,}",
            ]
        )
    b.grid(
        ["Starting list", "Hit", "F both", "F new", "F reads", "T both", "T new", "T reads"],
        body,
        [114, 37, 54, 51, 61, 52, 52, 61],
        dy=20,
        highlight=(0,),
    )
    b.caption(
        "Compare each row separately.",
        "Hit counts the cited change already in the starting list. Both counts a hit on both routes, new counts the additional hits after lookup and reads counts all additional candidates. F files forward. T adds targets using hindsight. We deduplicate within a review. All four lists can contain as many as twenty changes.",
    )
    b.head("What if the number of places stays fixed?")
    b.para(
        "We replaced the fifth combined Git result with the latest extra pointer wherever one was available. This changed 609 lists under forward filing. One gained the citation and 23 lost it. With target filing 679 lists changed, with 28 gains and 24 losses. Among the 197 earlier points sustained or qualified, the exchanges were zero for six and six for six."
    )
    b.para(
        "Without neighboring files we would have spent 3,816 extra readings to add eleven citations with the forward store. With the neighbors, ten of the sixteen additions were in Django. Twelve came from the earlier period and four from the later. Seven of the sixteen were already in the union of the four Git lists."
    )
    b.note(
        "An uncited result may be equally useful. Candidate counts describe potential inspection effort. We did not pay a model to read these lists. There is no estimate here of time saved, likelihood of an interruption or value of a repair."
    )


def space(b):
    d = data("extra-counts")
    b.page("neighbor-places", LABEL, "Spend the same number of places")
    b.lead(
        "Handing a reviewer sixteen additional citations costs many more than sixteen readings. What if the team spends the same number of additional places going deeper into Git? We asked after seeing the preceding results."
    )
    b.para(
        "Keep the original five. For each review, count how many other sources lookup returned up to the limit shown. Give each strategy exactly that many more places on that review. The number can be zero. Under each inventory the comparisons are paired. The two inventories can have different costs."
    )
    body = []
    for label, arm in POLICIES:
        for how in (1, 5, 15):
            x = d[f"{arm}_all_{how}_matched"]["all"]
            y = x["vs_git"]["prioritized"]
            body.append(
                [
                    label,
                    how,
                    f"{x['places']:,}",
                    *[x["hits"][k] for k in ("git", "pool", "recent", "prioritized")],
                    y["gains"]["n"],
                    y["losses"]["n"],
                ]
            )
    b.grid(
        ["Filing", "Cap", "Extra", "Git", "Pool", "New", "Ranked", "Win", "Loss"],
        body,
        [109, 43, 56, 44, 44, 44, 60, 40, 42],
        dy=21,
        highlight=(1, 4),
    )
    b.caption(
        "Total citations found out of 986.",
        "Git continues in combined order. Pool alternates through the four lists and fills from Git. New uses the most recent additional pointers. Ranked first takes the pointers found in Git’s top twenty, in Git order, then falls back to recency. Win and Loss compare Ranked with Git. Extra is the total number of additional candidates per strategy.",
    )
    b.head("The importance of knowing what to save")
    b.para(
        "With up to five more places and the forward rule, all three wins for Ranked came from Django. The 42 losses came from sixteen projects. Among the 197 earlier points that returned, Git found 139 citations to Ranked’s 128. The extra pointers added no citations in this subset under that limit."
    )
    b.para(
        "Offering every cited source changed the result. At the same limit Ranked won 54 and lost 21 across all reviews. Among the 197 points, it found 147 citations, to Git’s 139 and Pool’s 148. In that subset, simply asking for results from each component of the Git search did as well as filing with hindsight."
    )


def fixed(b):
    d = data("extra-counts")
    b.page("neighbor-ten", LABEL, "If everyone gets ten candidates")
    b.lead(
        "We can also give every review five more places. Fill any slots left after lookup from the combined Git ranking. Now both inventories compete at exactly ten distinct candidates per review."
    )
    z = d["forward_all_5_full"]["all"]
    assert (z["places"], z["hits"]["prioritized"]) == (4930, 679)
    matrix = []
    for key, title in (
        ("all", "All"),
        ("past", "Earlier"),
        ("recent", "Later"),
        ("outside", "Outside Django"),
        ("separate", "Separate files"),
        ("used", "Old point"),
    ):
        x, y = [d[policy + "_all_5_full"][key] for _, policy in POLICIES]
        assert x["hits"]["git"] == y["hits"]["git"]
        matrix.append(
            [
                title,
                x["n"],
                x["first"],
                x["hits"]["git"],
                x["hits"]["pool"],
                x["hits"]["prioritized"],
                y["hits"]["prioritized"],
            ]
        )
    b.grid(
        ["Reviews", "Cases", "Five", "Git", "Pool", "Forward", "Targets added"],
        matrix,
        [109, 51, 48, 48, 48, 76, 102],
        dy=20,
        highlight=(0, 5),
    )
    b.caption(
        "Every policy after Five has ten places.",
        "The final two columns prioritize pointers in Git order as above. Earlier covers 2021–2025. Later covers the available part of 2026. Old point requires a statement sustained or qualified. A proposal at the old revision used the same hunks in either inventory.",
    )
    b.para(
        "Pool takes one rank at a time from each of the four lists of five. We considered patch text, log messages, paths and nearby lines in that order, skipping duplicates. The 24 possible tie orders recovered between 704 and 717 of the 986 citations at ten places. The default order reached 714."
    )
    b.para(
        "We also removed the neighboring files. Using just the paths about to change brought back 693 citations for Forward and 732 for Targets added at ten places. Expanding the search can hurt when it replaces a better candidate that was already within reach."
    )
    b.para(
        "These are comparisons of ways to spend the reader’s attention. The inventories differ both in the number of pointers and in their selection. The results do not isolate a gain from writer skill. A selection policy trained on all these labels would need a new test period."
    )
    b.head("Three sources outside the original five")
    examples = [
        r for r in rows("extra-places") if r["policy"] == "forward" and r["extra_point"] == "1"
    ]
    assert sorted((int(r["rank"]), int(r["all_recent"])) for r in examples) == [
        (26, 6),
        (60, 32),
        (149, 6),
    ]
    b.para(
        "Three of the sixteen extra forward hits pointed to a statement that the later developer sustained. Prior readings credited neither the nearby code nor the first five Git results with stating the point. The Django evidence hinted at the danger of interpolating a constraint twice. The SQLGlot evidence omitted a dialect restriction. The third concerned a spelling accepted by a build system."
    )
    b.para(
        "Their ranks in Git were 26, 60 and 149. Among pointers outside the first five they came sixth, 32nd and sixth. Ranking pointers that appeared in the first twenty Git results ahead of other pointers did not change any of these positions."
    )


def summary(b):
    x = data("neighbor-results")
    t = data("extra-counts")
    y = x["forward"]["both"]["all"]["search"]["git"]
    assert (y["git"], y["either"], y["gains"], y["losses"], y["new"]) == (606, 622, 1, 23, 8128)
    b.page("neighbor-main", "13   /   Public histories", "A place on the reading list")
    b.lead(
        "Adding every pointer to the five Git results brought sixteen more of the developers’ sources within reach. A reader would have to sift through 8,128 additional candidates to see them all."
    )
    b.para(
        "We replayed 986 reviews with the m3m command line. For each selected release we tried to link up to eight passages of production code when it landed. Just before the later change we looked up the affected files and up to five related files. Of the 199 changes with no common path, one found its source this way. It ranked sixth."
    )
    b.para(
        "Could a team simply give the newest extra pointer a place in the first five? We tried the fifth place. In 609 cases a new pointer took that position. One review gained the citation and 23 lost it. We then gave every review five more places and asked how to fill them."
    )
    body = []
    labels = [
        ("First five Git results", "first"),
        ("Continue to ten in Git", "git"),
        ("Alternate the four Git lists", "pool"),
        ("Prioritize forward pointers", "prioritized"),
        ("Also file known targets", "target"),
    ]
    for title, method in labels:
        arm = "enriched" if method == "target" else "forward"
        row = t[arm + "_all_5_full"]

        def score(k):
            return (
                row[k]["first"]
                if method == "first"
                else row[k]["hits"]["prioritized" if method == "target" else method]
            )

        body.append([title, *[score(k) for k in ("all", "recent", "outside", "separate", "used")]])
    b.grid(
        ["Retrieval rule", "All", "2026", "Other", "Apart", "Used"],
        body,
        [199, 51, 53, 58, 59, 62],
        dy=22,
        highlight=(2, 3),
    )
    b.caption(
        "Cited changes found.",
        "All counts 986 reviews. The remaining columns show 247 from 2026, 393 outside Django, 199 with no common path and 197 sustaining or qualifying an earlier point. The groups overlap. In the last two rows a pointer also in Git’s top twenty goes first in Git order. Then we take the newest other pointers and fill the rest from Git.",
    )
    b.para(
        "In the last row we knew in advance which additional integrations would attract a citation. That advantage lifted the overall count above ten Git results. On the subset carrying a stated point across time, alternating among the four Git lists still found two more. The test measures discovery with assigned search locations. Each pointer asked the worker to check the source."
    )
    b.head("Where the forward policy failed")
    b.para(
        "It chose the cited release in 104 reviews. A registration succeeded for 102, and the files we tried led back to 77. Every time the reader looked up a file with a registered target the client returned it. Of the 77, Git had already found 61 in its first five. Here the largest loss came before the reader started."
    )
    b.note(
        "These are exploratory comparisons. A developer’s reference is one known match. We cannot score the usefulness of other entries, whether the reader would open them or how seeing a particular change would affect a repair."
    )
