"""Separate recording a decision from finding the record and applying it in later work."""

from collections import Counter

from .layout import HEAVY, INK, LIGHT, MONO, SANS, TEAL, TW, L, data, link, rows


def report(n, label):
    msg = next(r for r in rows("channel-readings") if int(r["n"]) == n)
    return link(msg["url"], label)


def later(n, pos, label):
    entry = next(r for r in rows("upkeep-events") if int(r["n"]) == n and int(r["pos"]) == pos)
    project = entry["project"].replace("apple/swift-syntax", "swiftlang/swift-syntax")
    return link("https://github.com/" + project + "/commit/" + entry["revision"], label)


def recovery(b):
    b.page("reports-outside", "13   /   Knowledge across sessions", "When a meeting becomes code")
    b.lead(
        f"A {report(1337, 'Swift reviewer')} explained why the project tested the language version. The experimental feature was always enabled, so testing for it could not distinguish the configurations. When we withheld that one reply, the version check survived in three files. We could no longer verify why the feature test failed."
    )
    b.para(
        "We looked for public messages reporting what someone had learned in a different venue, from a meeting to a discussion on another project. We found 55 distinct project choices. For 37, the author gave a reason. We set the original report aside and asked whether a careful search could recover what to do and why."
    )
    counts = data("channel-updated")["all"]
    assert counts["original"]["paired"] == {"10": 7, "11": 29, "01": 1}
    layers = [
        ("Change", data("channel-witnesses")["main"]["change"]["why"]),
        ("Add search", counts["wide"]["explanations"]),
        ("Add missing records", counts["original"]["explanations"]),
    ]
    assert [n for _, n in layers] == [8, 22, 30]
    y = b.y + 2
    b.text(L, y + 9, "Reasons recovered out of 37", HEAVY, 9.6, INK)
    for i, (label, x) in enumerate(layers):
        top = y + 20 + 23 * i
        b.text(L, top + 11, label, SANS, 9.4, INK)
        w = TW - 144
        b.rect(L + 113, top, w, 14, LIGHT)
        b.rect(L + 113, top, x * w / 37, 14, TEAL)
        b.text(L + TW, top + 11, str(x), MONO, 10, INK, "right")
    b.y = y + 91
    b.caption(
        "Where the explanation survived.",
        "Change includes the first-parent patch and any landing message other than the report. Search adds the tree, other messages and the dated discussions we had. Finally we obtained 17 missing pull requests and checked additional Git parents. We knew which claim to look for.",
    )
    b.head("The archive matters as much as the search")
    b.para(
        "The broader search found the choice for 36 of the 37 and both parts for 29. Seven of the eight newly recovered explanations were recognizable restatements. Copying a decision into the pull request can itself make it searchable. A naive experiment on an incomplete archive would credit a new memory with preserving information already available to the team."
    )
    b.para(
        f"Later changes revisited 25 of the 55 choices. Of the 21 with a reason, only three still lacked a second explanation in the inspected material. These concerned {report(1337, 'Swift imports')}, {report(1539, 'an SDK workaround')} and {report(1655, 'Fedora package metadata')}. Even in the last two, code comments pointed to relevant issues."
    )
    b.para(
        "We would first keep links to the original discussion, the alternative rejected there and a way to check whether the reason still applies. That recommendation depends on the later worker’s access. A private discussion the worker cannot read calls for a different handoff, subject to permission."
    )
    b.note(
        "Selection starts after someone wrote something down. The frequency and value of decisions never recorded anywhere remain unknown. Appendix Q9 gives the search and review procedures."
    )


def screen(b):
    b.page("meeting-filter", "Appendix   /   Outside conversations", "What counts as a report?")
    q = data("channel-summary")
    b.lead(
        "A link to a chat service tells us little. We looked for a specific technical choice or constraint that a participant attributed to a conversation outside this repository and its issue and review threads."
    )
    b.para(
        "Two overlapping populations provide different views. The first contains public issue and review messages available through integration on 2,902 dated assignments. The second contains first-parent commit messages from 2021 through each frozen tip, including available 2026 history. Of 78 projects in the underlying histories, 72 and 77 respectively contributed messages."
    )
    table = []
    for name, label in [("conversation", "Discussion"), ("git", "Commit")]:
        z = q[name]
        table.append(
            [
                label,
                f"{z['n']:,}",
                z["hits"],
                z["first"]["n"],
                z["again"]["n"],
                z["possible"]["n"],
                z["same"]["n"],
            ]
        )
    b.grid(
        ["Source", "Messages", "Matches", "Read", "Reread", "Either", "Both"],
        table,
        [105, 84, 70, 55, 63, 53, 52],
        dy=22,
    )
    b.caption(
        "Independent screens.",
        "Read includes 256 messages without a match in each population. Either and Both require a specific decision in one or both readings, before surrounding evidence. A public message can appear in both populations. Their sum is not a denominator for prevalence.",
    )
    b.head("From 1,882 cards to 55 decisions")
    b.para(
        "An English screen covered services, meetings, exchanges and wording about agreement. The first reading used excerpts and expanded uncertain cases. After masking long links we added category hints for FHIR chat topics and Swift forum links. One previously graded pointer already named the service. The same AI assessor then read 498 whole masked messages in a new order, hiding previous answers. These included every initial possibility and 128 sampled negatives."
    )
    assert sum(z["paired"]["same"] for z in q.values()) == 467
    b.para(
        "The five categories agreed on 467 of 498 readings. The simpler distinction between a specific decision and other material agreed on 487. The controls contained no specific decision on the first reading. Two negatives in the reread became pointers. This design misses conversations phrased differently and reports that the assessor overlooked both times."
    )
    b.para(
        f"One or both readings identified 92 messages in 86 integrations. Of 81 on both readings, context left 75 direct reports. We removed a second account of an {report(94, 'Apollo parser decision')} and two echoes of a {report(1651, 'Helm call')}. Of 72 distinct reports, 12 concerned an outside constraint and five concerned procedure. The remaining 55 described choices for 21 projects."
    )
    b.note(
        "The 81 messages include only three explicitly marked private or offline on first reading. A named service does not establish privacy. See channel-readings.csv for URLs, lines and both grades."
    )


def alternatives(b):
    b.page(
        "meeting-records", "Appendix   /   Outside conversations", "Was the reason written twice?"
    )
    d = data("channel-witnesses")["main"]
    z = data("channel-updated")["all"]
    b.lead(
        "For every possible report we fixed a short statement, any reason and two to five search terms before examining the other evidence. We credited an equivalent implementation for a choice. A reason required explicit support."
    )
    table = []
    for name, row in [
        ("Change alone", d["change"]),
        ("Plus the same discussion", d["local"]),
        ("Plus wider search", d["wide"]),
        ("Plus missing records", z["original"]),
        ("Omit marked restatements", z["distinct"]),
    ]:
        r = Counter(row["paired"])
        assert sum(r.values()) == 37
        table.append([name, r["11"], r["10"], r["01"], r["00"], r["11"] + r["01"]])
    b.grid(
        ["Evidence for 37 reasons", "Both", "Choice only", "Why only", "Neither", "Any why"],
        table,
        [156, 47, 78, 68, 63, 70],
        dy=21,
        highlight=(3,),
    )
    b.caption(
        "Two questions per report.",
        "Both requires the choice and reason somewhere in the material, possibly in different documents. Any why includes the reason alone. The final row drops recognizable copies from the combined set. It is a sensitivity check on provenance.",
    )
    b.para(
        "We included tests and examples. An initial view allowed 15,000 characters each for the patch and conversation, then up to eight ranked passages per additional collection. These covered older Git messages, other dated discussions and the integrated tree. We could open larger passages on ambiguity. Thirteen patches and eight discussions exceeded the initial view."
    )
    b.head("Why the second archive changed the answer")
    b.para(
        "All 17 reports from commits lacked an assignment in the dated discussion index. We matched each to a pull request by the exact integration commit. Across all 55 choices, 125 eligible public messages and 58 newly reachable branch messages expanded the archive. Allowing the later of integration and recorded merge added no further explanation. Among the twelve commit reports with reasons, recovery rose from two to ten."
    )
    b.para(
        f"The {report(1190, 'ESLint change')} specified matching Prettier versions without explaining the disagreement between editors and automated checks. The pull request repeated the reason. In {report(262, 'xarray')}, a separate issue supported withholding untested methods. A {report(239, 'SymPy discussion')} already had a quotation. Hence eight explanations depended on restatements, including one available before the expansion."
    )
    b.note(
        "The search found 28 of 35 reasons present on both readings and 22 of 28 outside FHIR SUSHI. The latter project contributed 16 choices. The reports include external channels that we did not visit."
    )


def selection(b):
    b.page(
        "meeting-adoption", "Appendix   /   Outside conversations", "What did the project adopt?"
    )
    x = data("channel-updated")
    b.lead(
        "A clear message from a meeting can preserve a proposal that later lost. The original change implemented or verified 37 of 55 reported choices. A different set of 37 had a stated reason. Only 29 satisfied both conditions."
    )
    choices = [r for r in rows("channel-choices") if int(r["main"])]
    assert len(set(r["landing"] for r in choices)) == 54
    table = []
    for name, code in [
        ("Carried out or verified", "L"),
        ("Partial or qualified", "W"),
        ("Opposite", "O"),
        ("Could not implement here", "N"),
        ("Unresolved", "U"),
    ]:
        subset = [r for r in choices if r["land"] == code]
        table.append(
            [
                name,
                len(subset),
                sum(int(r["source"] == "conversation") for r in subset),
                sum(int(r["source"] == "git") for r in subset),
                sum(int(r["has_reason"]) for r in subset),
            ]
        )
    b.grid(
        ["At integration", "Choices", "Discussion", "Git", "With reason"],
        table,
        [180, 69, 92, 52, 89],
        dy=21,
    )
    b.caption(
        "Origins and adoption.",
        "Fifty-four changes supplied 55 project choices. Discussion and Git classify the source of each original report. The last column overlaps both. Opposition within a thread can coexist with a patch that implements the original proposal.",
    )
    b.head("The rule, the reason and the compromise")
    b.para(
        f"In {report(542, 'Helm')}, a contributor wanted to omit a Gateway API template from the standard chart because a cluster might lack the optional resources. The scaffold included the template and kept it disabled by default. Another message supported the concern. Saving the original request as policy would give incorrect instructions."
    )
    b.para(
        f"In {report(140, 'FHIR SUSHI')}, a discussion supported a draft default to bring the project closer to Forge. The exporter and tests used draft. Comments by assertions still said active. The {later(140, 119, 'next edit')} restored active pending consultation. A {later(140, 650, 'later revision')} used a draft fallback when configuration did not specify a value."
    )
    assert x["confirmed"]["original"]["explanations"] == 23
    b.para(
        "For the fully adopted choices, a search of the expanded archive found all 37 choices elsewhere, with explicit support for 23 of the 29 reasons. Across all 55 we found 48 choices elsewhere. A temporary implementation or a comment copied from a disputed plan is particularly risky as a permanent instruction."
    )
    b.note(
        "All 92 reports and the duplicate decisions remain in channel-choices.csv. The expanded sources and judgments are in channel-supplement.jsonl and channel-updated.csv. These are retrospective readings by one assessor."
    )


def returns(b):
    b.page("meeting-revisits", "Appendix   /   Outside conversations", "What came up again?")
    b.lead(
        "We first found later work on 17 of the 55 project choices. Following the files revealed eight more. It also turned up changes to a rule that had looked stable when we searched only commit messages."
    )
    updated = data("upkeep-results")["combined"]
    assert [updated[k] for k in ("any", "previous", "after90", "median_days", "median_gap")] == [
        25,
        17,
        12,
        77,
        67,
    ]
    table = rows("report-ranks")
    assert len(set(r["rev"] for r in table)) == 61
    items = []
    for label, subset in [
        ("Later message only", [r for r in table if r["file"] == "False"]),
        ("File only", [r for r in table if r["earlier"] == "False"]),
        ("Found by both", [r for r in table if r["file"] == r["earlier"] == "True"]),
        ("Combined", table),
    ]:
        qty = Counter(r["kind"] for r in subset)
        items.append(
            [label, len(subset), len(set(r["n"] for r in subset)), qty["C"], qty["B"], qty["R"]]
        )
    b.grid(
        ["Discovery route", "Actions", "Choices", "Carry", "Qualify", "Reverse"],
        items,
        [150, 70, 74, 58, 64, 66],
        highlight=(3,),
    )
    b.caption(
        "The work had to do something with the choice.",
        "A new use, explicit verification, qualification or reversal counts. Names, formatting and untouched code in context do not suffice. A choice can appear in several rows. Two decisions share one of the 61 later changes. We cannot tell who read an earlier report.",
    )
    b.head("Two views of a changing project")
    b.para(
        "We searched later messages with the terms fixed at the start. We inspected up to eight ranked messages per choice and the corresponding changes, 377 patches in total. For 37 choices that landed, we then followed the path of the first cited implementation or statement. We kept those paths even when the original line disappeared. Six other choices with observed returns lacked a full landing and had no such follow-up."
    )
    b.para(
        "Across the 25 choices, the first observed return was a median 77 days and 67 first-parent positions later. Twelve took at least 90 days and four a year or more. We counted 17 choices carried forward at least once, 13 qualified and three reversed. Some changes reversed implementation in error. A later correction can indicate the original advice was still useful."
    )
    b.para(
        f"For example, {report(465, 'Helm maintainers')} had kept a new method out of an existing interface for compatibility. A {later(465, 3310, 'later redesign')} retired that arrangement. The message search missed it. In the other direction, a {later(329, 1009, 'change to editable builds')} questioned the scope of earlier support outside the path of a test. The original test continued to skip the case."
    )
    b.note(
        "The file reading screened 1,928 edits using subjects and 2,174 excerpts of changed lines out of 46,312, expanding on ambiguity. Most cards omitted lines. Other paths, renames, ranking limits and different observation windows leave open whether the remaining 30 choices came up again."
    )


def searches(b):
    b.page(
        "meeting-search", "Appendix   /   Outside conversations", "Put the original message back"
    )
    b.lead(
        "A search can reveal that an earlier release is relevant without showing why it mattered. With five results per list, the search found a route to the right change on 33 of 62 occasions. Only 14 led directly to the original message."
    )
    d = data("report-ranks")["all"]
    assert [d["events"], d["queries"], d["cases"], d["eligible"]] == [62, 61, 25, 35]
    items = []
    for k, label in [
        ("paths", "Recent history of changed paths"),
        ("git", "Commit message search"),
        ("patch", "Earlier patch search"),
        ("talk", "Exact discussion message"),
        ("exact", "Any list, exact message"),
        ("follow", "Any list, follow the change"),
        ("combined_exact", "One merged list, exact message"),
        ("combined", "One merged list, follow the change"),
    ]:
        items.append([label, *d["routes"][k]])
    b.grid(
        ["Recovered in 62 later actions", "First", "First five", "First 20"],
        items,
        [240, 64, 89, 89],
        dy=19,
        highlight=(4, 5),
    )
    b.caption(
        "Each column sets the depth per list.",
        "Git includes the message for a returned commit. A route to a discussion can supply any part of its assignment or the associated commit. We credit follow-up optimistically. Five per list yielded 1,099 distinct commits or discussion messages in 61 queries. Five after combining yielded 305 changes.",
    )
    b.para(
        "We supplied the later patch, withholding its message, the issue and search terms from earlier readings. Three text searches used the first 256 KiB, up to 32 terms and BM25. Three queries exceeded the cap. The discussion index included messages on earlier assignments available before this change. All 35 targets on that route were present. The other 27 actions had a commit as the target."
    )
    b.para(
        "We merged lists by adding 1 / (60 + rank) for each result, using the highest discussion hit per integration and preferring recent integrations on ties. Each returned change supplies its commit message and its leading matched discussion message, if any. A message initially ranked below five can now reach the reader."
    )
    b.para(
        "At the first return for each choice, a merged list of five led to 18 of 25 changes and nine original messages. Across all returns it led to 15 of 27 changes found via the original message screen and 19 of 35 additional cases found via the file reading. These are two biased ways of finding examples, with substantial overlap between projects."
    )
    b.note(
        "The editor has already found the right files and knows the patch. Another message or a test can also supply the rule. These counts measure access to particular sources at review, with no claim about an agent’s use of them."
    )


def leads(b):
    b.page(
        "meeting-ticket",
        "Appendix   /   Outside conversations",
        "Would one more link close the gap?",
    )
    b.lead(
        "On three of the 21 decisions with an explicit reason and a later use, we could not locate a second explanation in the project archive. On two of those three a short comment in the code could have taken a reader to substantial evidence elsewhere."
    )
    d = data("linked-evidence")
    assert d["1539"]["before"] == [1] and d["1539"]["after"] == [0]
    assert d["1655"]["before"] == [1, 1, 0, 0, 0, 0] and sum(d["1655"]["after"]) == 1
    b.para(
        "We checked all seven gaps in the original sample of 37 reasons. Six had an implementation line. Within ten lines either side, we looked for HTTPS links to public GitHub tickets and Red Hat Bugzilla. We knew of both matches. For the three choices that came up again we checked each original path at the parent of the later edit."
    )
    b.grid(
        ["Project", "Original code", "Before first return", "All returns"],
        [
            ["Swift Syntax", "No ticket", "No ticket", "0 of 3"],
            ["Serverless", "SDK issue 281", "Present", "1 of 1"],
            ["mkosi", "Bug 2180842", "Present", "2 of 6"],
        ],
        [113, 125, 136, 108],
        dy=20,
        align="lllr",
    )
    b.caption(
        "Visibility of the original reference.",
        "A zero for Swift means we had no ticket in the original window to trace. A link can persist in history after it disappears from a file. Other sites, services and references without a URL could supply more.",
    )
    b.head("An SDK workaround with mixed reports")
    url = d["1539"]["url"] + "#issuecomment-"
    b.para(
        f"The {report(1539, 'Serverless author')} suspected an SDK issue on the accelerated upload path. In the linked thread one reply {link(url + '314048964', 'described an upload timeout')} and the same workaround. Another {link(url + '328530086', 'reported a rejection')}. Of 29 visible replies, 24 predated the project change. We found no account specific to acceleration. A general symptom and the setting would still give a reader something to test."
    )
    b.head("A cause that was already changing")
    url = d["1655"]["url"]
    b.para(
        f"On April 14, 2023, the {link(url + '#c3', 'Fedora discussion')} described the path problem with ldconfig. On May 3 a {link(url + '#c5', 'follow-up')} credited a glibc update with reducing the problem list. The list no longer included ldconfig. The next day mkosi recorded its choice. The upstream reply helps explain it. We found no statement there of the project’s version threshold and expected download saving."
    )
    b.note(
        "We used dated public replies and available edit times. The current display cannot certify a historical version when edit history is incomplete. Counting both leads as adequate would leave one of 21 without a substitute in this search. This deliberately generous sensitivity says nothing about reliance. See linked-sources.csv and linked-locations.csv."
    )


def lookup(b):
    b.page(
        "meeting-lookup", "Appendix   /   Outside conversations", "What did a link add to search?"
    )
    b.lead(
        "At the first observed return to each of 25 decisions, combining four search lists led to 18 of the earlier changes within five results. Asking m3m about the entire file added four routes. Asking about three small regions added one."
    )
    x = data("report-access")
    z = data("report-ranks")
    parts = []
    for group, label in (("first", "First"), ("all", "All")):
        u = x[group]
        for method, title in (
            ("single", "First region"),
            ("region", "Up to three"),
            ("whole", "Whole file"),
        ):
            r = u[method]["old"]
            g = r["additional"]
            hits = z[group]["routes"]
            parts.append(
                [
                    label,
                    title,
                    u["events"],
                    r["observed"],
                    g["combined"][1],
                    hits["combined"][1] + g["combined"][1],
                    hits["combined_exact"][1] + g["combined_exact"][1],
                ]
            )
    b.grid(
        ["Visit", "Lookup", "Cases", "Hit", "Added", "Either route", "Direct"],
        parts,
        [50, 108, 58, 46, 59, 96, 65],
        align="llrrrrr",
        dy=20,
        highlight=(2, 5),
    )
    b.caption(
        "The original record remains in place.",
        "Hit counts the linked statement. Added counts statements available when the first five search results missed the associated change. Either route accepts that change or the statement. Direct requires the original message or the statement. Search alone gave nine and 17 direct hits respectively. These are different sources of evidence. A statement may omit context.",
    )
    b.para(
        "We gave each decision its own store. Immediately before each patch we queried the original file if touched and also the first affected line of up to three hunks in file order, with ten lines either side. Only fully implemented choices were eligible for a record. Six first returns were outside that set and two more had no accepted link. A whole-file query worked on all 17 remaining cases."
    )
    b.para(
        f"The four additions concerned {later(773, 597, 'wheel exclusions')}, {later(994, 1580, 'a Python module registry')}, {later(1404, 29548, 'an unused option')} and {later(1655, 1246, 'Fedora metadata')}. The smaller regions reached only the registry change. The integrated explanation there did not give a separate reason. The code already contained examples of the new pattern."
    )
    b.para(
        "We found many examples by looking specifically at edits to the linked file. On the 27 returns found through an earlier message search, whole-file lookup added three to 15 routes. On the 35 additional file discoveries it added sixteen to 19."
    )
    b.note(
        "These results favor both the query and the record. The reader already knows the later patch, the writer has our chosen statement, and no other records compete. The results cannot establish how often an automatic read would deliver the statement, or whether a reader needed it."
    )


def broken(b):
    b.page(
        "meeting-broken",
        "Appendix   /   Outside conversations",
        "A returned note can lack a location",
    )
    b.lead(
        "Across all 62 later actions, regional lookup added thirteen opportunities beyond search. In eleven of those thirteen the earlier text no longer resolved. The only two additions with a resolved link concerned the same Python registry."
    )
    d = data("report-access")
    a = d["all"]["region"]
    assert a["old"]["additional_at_five"]["combined"] == {"resolved": 2, "broken": 11}
    assert a["new"]["additional_at_five"]["combined"] == {"resolved": 4, "broken": 7}
    table = []
    for group, title in (("all", "Entire history"), ("through", "Until retirement")):
        for k, name in (("old", "Leave alone"), ("new", "Maintain")):
            v = d["traffic"][group]
            m = v[k]
            table.append(
                [
                    title,
                    name,
                    f"{v['visits']:,}",
                    f"{m['whole']:,}",
                    m["region"],
                    m["regional_states"]["resolved"],
                    m["regional_states"]["broken"],
                ]
            )
    b.grid(
        ["Period", "Action", "Edits", "Whole", "Region", "Resolved", "Broken"],
        table,
        [104, 85, 52, 56, 56, 68, 61],
        dy=21,
        align="llrrrrr",
        highlight=(3,),
    )
    b.caption(
        "All edits to the original file.",
        "Whole and Region count the statement once per edit, even when several ranges matched. The last two columns separate regional hits by location. Until retirement uses the same edits on both sides, including the change where we retired a record. Visits to refused links remain. The CLI made 5,881 lookups with identical prefixes shared.",
    )
    b.para(
        "Every broken link returned on a regional request. The explicit lookup could disclose the record even when the tool could no longer locate the passage. A resolved location can still be under review. We checked the separate drift list at each parent."
    )
    b.head("What changed when we maintained the record?")
    b.para(
        "Over the same 1,664 visits, 108 broken locations resolved after maintenance. The new position remained within the requested regions on 27 of these visits. On the other 81, the statement disappeared from a regional query. Reducing the total from 188 to 107 returns therefore coincided with an increase from 38 to 65 at resolved locations."
    )
    b.para(
        f"Among the 62 actions, maintenance lost four regional returns. One was the {later(140, 650, 'restoration of a default')} after its retirement. The other three concerned {later(183, 2846, 'xarray')}, {later(1242, 645, 'a fallback')} and {later(1446, 1162, 'executable discovery')}. All three still returned on whole-file lookup. Maintained regional returns fell from 24 to 20, of which twelve now had a located passage."
    )
    b.note(
        "Of eleven additions beyond search after maintenance, four had a resolved link. These were two Pyccel changes, one xarray change and the second departure from the Fedora policy. More locations resolved even as fewer statements appeared."
    )
