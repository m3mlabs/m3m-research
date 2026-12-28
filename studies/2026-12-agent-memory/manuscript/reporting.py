"""The same historical link via ordinary reads and explicit requests."""

import json
from collections import Counter
from statistics import median

from .conversations import later
from .layout import DATA, HEAVY, INK, LIGHT, MONO, SANS, TEAL, WARM, L, data, rows

LABEL = "Appendix   /   When a file read carries a decision"
CLIENTS = ("codex", "claude-code")
TITLES = (("full", "File"), ("first", "First"), ("local", "Up to three"), ("control", "Distant"))


def schedule():
    source = DATA / "report-lookups.jsonl"
    visits = [r for line in source.read_text().splitlines() for r in json.loads(line)["visits"]]
    assert len(visits) == 1910
    groups = Counter(r["maintained"] for r in visits)
    assert groups == {"same": 1403, "updated": 243, "retired": 264}
    distant = Counter()
    calls = Counter()
    for r in visits:
        a, b = r["ranges"][0]
        control = int(max(a - 1, r["lines"] - b) >= b - a + 1)
        distant[control] += 1
        versions = 1 + int("new" in r)
        calls["lookup"] += versions * (1 + control)
        calls["starts"] += 2 * versions * (2 + control)
        calls["reads"] += 2 * versions * (1 + len(r["ranges"]) + control)
    assert calls == dict(lookup=4302, starts=12910, reads=16060)
    assert distant[1] == 1906 and median(r["lines"] for r in visits) == 4814
    assert max(r["lines"] for r in visits) == 11430
    return groups


def method(b):
    b.page("meeting-hook", LABEL, "What if the reader just opens the file?")
    b.lead(
        "A reader can open the right file without knowing a previous decision exists. To see what the client could add automatically, we replayed reads through the Codex and Claude Code adapters of m3m 0.1.2."
    )
    g = schedule()
    b.para(
        "We took the 1,928 changes to the original files and dropped the eighteen visits where no record could be filed. At each remaining visit, the scratch checkout, Git index and file bytes came from the parent. We passed a shell command and its actual output to the read hook. Each session began with a separate startup event. We checked that it did not supply the complete statement."
    )
    b.grid(
        ["Before the edit", "Visits", "Original", "Maintained", "Distinct"],
        [
            ["No change to record", f"{g['same']:,}", "1,403", "1,403", "1,403"],
            ["After a revision", g["updated"], 243, 243, 486],
            ["After retirement", g["retired"], 264, 0, 264],
            ["All with a registration", "1,910", "1,910", "1,646", "2,153"],
        ],
        [167, 64, 77, 97, 77],
        highlight=(3,),
        dy=21,
    )
    b.caption(
        "We shared identical stores.",
        "The original record stayed in place throughout. On a separate copy we replayed the maintenance decisions from Appendix I3. After retirement we stopped returning the maintained record. The file could continue to change.",
    )
    b.head("Three separate sessions per client where possible")
    b.para(
        "We simulated reading the entire file with cat. In a second session we simulated up to three short reads using sed, each covering the start of a changed region and up to ten lines on either side. In a third we read the same number of lines as the first region at the farther end of that file. It fit without overlap on 1,906 of 1,910 visits. This control can still be relevant."
    )
    b.para(
        "We made 12,910 starts, 16,060 read calls and 4,302 explicit lookups to check the first and distant regions. We required the complete statement with its source after normalizing spaces and allowing display prefixes on continuation lines. A suggestion to run a command did not count."
    )
    b.head("When to count a return")
    b.para(
        "We credit one complete return per visit, client, policy and reading strategy. We keep partial matches to the rule or source separate. A lookup can list unresolved records from outside the requested lines. We include them and report their status."
    )
    b.para(
        "For the 62 actions we count missing links and untouched files as zero returns. The 1,910 visits measure what could come back when a link exists."
    )
    b.note(
        "These events use the same shell result shape in both adapters. The clients could send different events in use. The median file spanned 4,814 lines and the largest 11,430. We did not truncate the input or require a worker to choose the file. The locations benefit from knowing the eventual patch."
    )


def table(b, tab, state="both"):
    body = []
    for arm, label in (("old", "Original"), ("new", "Maintained")):
        d = tab[arm][state]
        for item, title in TITLES:
            v = d[item]
            body.append(
                [
                    label,
                    title,
                    f"{v['n']:,}",
                    f"{v['lookup']:,}",
                    *[f"{v[cli]['recovered']:,}" for cli in CLIENTS],
                    v["disagree"],
                ]
            )
    b.grid(
        ["Policy", "Read", "Visits", "Asked", "Codex", "Claude", "Differ"],
        body,
        [92, 88, 62, 61, 60, 65, 54],
        align="llrrrrr",
        dy=19.75,
        highlight=(2, 6),
    )
    b.caption(
        "Records with the complete reason.",
        "Asked means explicit lookup. Codex and Claude use only the read hooks. First and Up to three count the first region and any of the reads in the same session. Distant has a fresh session and a slightly smaller denominator. Differ compares the two automatic routes.",
    )


def pairs(b, tab, method):
    body = []
    for arm, title in (("old", "Original"), ("new", "Maintained")):
        for status, label in (("resolved", "Resolved"), ("broken", "Broken")):
            x = Counter(tab[arm][status]["control_pairs"][method])
            body.append([title, label, f"{x.total():,}", x["11"], x["10"], x["01"], x["00"]])
    b.grid(
        ["Record", "Address", "Paired", "Both", "First", "Far", "Neither"],
        body,
        [89, 83, 65, 61, 58, 54, 72],
        align="llrrrrr",
        dy=21,
    )
    b.caption(
        "Where in the file?",
        "First and Far count pairs where only that region returned the statement. Both requires a return at both locations. We use the period up to and including retirement. The comparison fixes the number of lines and the file.",
    )


def widening(b, result, method):
    points = []
    for name, label in (("first", "First"), ("all", "All")):
        block = result[name]
        for k, name in (("first", "One region"), ("local", "Up to three"), ("full", "File")):
            p = block["old"][method][k]
            z = block["new"][method][k]
            points.append(
                [
                    label,
                    name,
                    block["n"],
                    p["n"],
                    p["additional"]["combined"],
                    p["additional"]["combined_exact"],
                    z["n"],
                    z["additional"]["combined"],
                ]
            )
    b.grid(
        ["Visit", "Read", "Cases", "Old", "+ Route", "+ Direct", "New", "+ Route"],
        points,
        [50, 94, 46, 48, 65, 66, 48, 65],
        align="llrrrrrr",
        dy=20,
        highlight=(2, 5),
    )
    b.caption(
        "Could this statement add to a search?",
        "Old and New count the original and maintained versions. Route counts additions where a merged list of five misses the earlier change. Direct counts additions where it misses the report itself. The statement can give a reader less than the full discussion.",
    )


def paired_events():
    records = rows("report-deliveries")
    old = {}
    revised = {}
    for r in records:
        for k, x in r.items():
            if k.startswith("codex_"):
                assert x == r[k.replace("codex_", "claude-code_")]
        target = old if r["arm"] == "old" else revised
        key = r["n"], r["index"]
        assert key not in target
        target[key] = r
    assert len(old) == 1910 and len(revised) == 1646
    assert set(revised) == {k for k, r in old.items() if int(r["through"])}
    return [(old[k], r) for k, r in revised.items()]


def overview(b):
    b.page("hook-overview", "07   /   Keeping records attached", "More hits can mean less help")
    b.lead(
        "An old record still names the right file, but its line has gone. If a worker looks at the file, how likely is it to see the explanation? That depends on what the client sends back."
    )
    b.para(
        "We replayed reads of up to three short passages around each edit. We also asked m3m directly about those lines. We repeated each operation after the maintenance steps on the previous page. The worker’s view was the parent revision. The eventual patch told us where to look."
    )
    paired = paired_events()
    b.head("Complete statements on the same 1,646 edits")
    b.space(3)
    for i, (name, field) in enumerate(
        (("Ask explicitly", "lookup_local"), ("Read the lines", "codex_local_recovered"))
    ):
        b.text(L, b.y + 24, name, HEAVY, 10.2, INK)
        for j, label in enumerate(["Original", "Maintained"]):
            v = [r[j] for r in paired if int(r[j][field])]
            located = sum(r["state"] == "resolved" for r in v)
            assert (located, len(v) - located) == [[(38, 150), (65, 42)], [(38, 0), (65, 0)]][i][j]
            y = b.y + 24 * j
            b.text(L + 100, y + 11, label, SANS, 9.5, INK)
            b.rect(L + 171, y, 249, 15, LIGHT)
            w = 249 / 200
            b.rect(L + 171, y, w * located, 15, TEAL)
            if len(v) > located:
                b.rect(L + 171 + w * located, y, w * (len(v) - located), 15, WARM)
            b.text(L + 473, y + 11, len(v), MONO, 10.4, INK, "right")
        b.space(58)
    for x, col, name in [
        (L, TEAL, "Passage located"),
        (L + 128, WARM, "Passage no longer located"),
    ]:
        b.rect(x, b.y, 9, 9, col)
        b.text(x + 14, b.y + 8, name, SANS, 9.3, INK)
    b.space(18)
    b.caption(
        "One record per history.",
        "We sent the same shell output to the Codex and Claude Code read adapters. They agreed on every visit. A suggestion to use lookup earned no credit on its own. The scale extends to 200 visits to show the differences.",
    )
    b.head("Why the totals moved in opposite directions")
    b.para(
        "A broken address could still put the record in the explicit results at either end of the file. On an ordinary read of the same lines the client suggested a lookup. Repairing 108 addresses moved 81 outside the passages we opened and 27 onto those lines. The latter could now reach a reader automatically."
    )
    b.para(
        "Most edits had little to do with the decision. Among 62 later actions on the decisions themselves, ordinary short reads supplied eight statements without maintenance and twelve with it. Five new returns included the reason for omitting a Fedora package list. One old return disappeared after retirement. We kept actions on other files and failures to register in the denominator."
    )
    b.para(
        "A record appearing in the results of a command says little about the chance of a worker ever seeing it. One practical check is to open just the lines a reader would normally ask for, log the text the client actually adds and see whether those words settle the choice."
    )
    b.note(
        "These are delivery opportunities. No model decided to make these requests. A reader could also ask about the whole file and see the record even with a broken address. Two histories contributed 25 of the 27 gains. Appendices Q9 and Q10 show how the records and actions were chosen."
    )


def read_results(b):
    b.page("meeting-statement", LABEL, "A suggestion can hide a coverage gap")
    b.lead(
        "The original link came back on 397 explicit queries about changed lines, counting once per visit. An ordinary read of exactly those lines returned the statement only 41 times. What would the reader see on the other visits?"
    )
    x = data("report-reception")["traffic"]
    assert x["all"]["old"]["broken"]["local"]["lookup"] == 356
    assert x["all"]["old"]["both"]["local"]["codex"]["suggest_only"] == 1869
    paired_events()
    table(b, x["all"])
    b.para(
        "On all 1,869 visits that missed the statement, the client suggested a lookup. The 356 extra results on explicit lookup were all broken links. The other 1,513 suggestions could require a wider query. No read yielded just a fragment of the statement. The two adapters agreed on every visit, including whether to suggest a lookup."
    )
    b.head("Why a whole-file read is a generous comparison")
    v = x["all"]["old"]["both"]
    assert [v[k]["codex"]["input_bytes"] for k in ("full", "local")] == [440219308, 2421940]
    b.para(
        "The full reads delivered every statement, including the 356 with no resolved address. They took 440.2 million bytes of file input across visits per adapter. The regional reads took 2.42 million. Text added by the hooks totaled 564,495 characters for whole files and 236,893 for regions. Both totals equal their sizes in bytes. These measurements describe the simulated event stream, before any client truncation."
    )
    b.para(
        "One file, xarray’s release notes, accounted for 911 visits. Removing it left all 41 regional returns among 999 visits with the original record. Whole files still gave a return on every visit. A history with frequent edits can dominate a rate even when the record rarely matters."
    )
    b.note(
        "A worker who follows the suggestion might recover useful advice or act on a rule that no longer holds. A suggestion can also be ignored. We observed adapter responses only. The actions of readers in the coding experiments need separate evidence."
    )


def specificity(b):
    b.page("meeting-control", LABEL, "What did maintenance change?")
    b.lead(
        "Among the same 1,646 visits, maintenance reduced the number of statements on explicit regional lookup from 188 to 107. It increased the number on ordinary regional reads from 38 to 65."
    )
    rows2 = paired_events()
    for k, want in (
        ("lookup_local", {"11": 107, "10": 81, "00": 1458}),
        ("codex_local_recovered", {"11": 38, "01": 27, "00": 1581}),
    ):
        assert Counter(old[k] + new[k] for old, new in rows2) == want
    gains = Counter(
        old["n"]
        for old, new in rows2
        if int(new["codex_local_recovered"]) > int(old["codex_local_recovered"])
    )
    assert gains == {"183": 12, "1655": 13, "994": 1, "465": 1}
    b.para(
        "Of the 150 broken links at those visits, 108 regained a location. For 81 this took the statement off the list of unresolved records and placed it outside the requested region. For 27 it also put the statement on lines that the reader opened. All 38 earlier automatic returns survived. Twenty-five of the gains came from just two histories, xarray and mkosi."
    )
    b.head("Do the first lines of a change have an advantage?")
    t = data("report-reception")["traffic"]["through"]
    pairs(b, t, "codex")
    b.para(
        "With the original link, the first region and the distant control each produced fifteen automatic returns among 1,642 pairs. With maintenance the first region produced 26, the control fifteen. Four further first regions had no disjoint control and all four produced a return. The second and third reads contributed nineteen additional visits originally and 35 with maintenance."
    )
    b.para(
        "For explicit lookup the first-only and far-only counts were identical to the automatic ones. Every broken address also appeared in both places, adding 150 paired hits with the original link and 42 after maintenance. Without a location, the return had no power to tell us which end of the file mattered."
    )
    b.head("After the advice was retired")
    b.para(
        "On the remaining 264 edits to these files we queried only the original records. A full read still returned all 264, a short read returned three and an explicit regional lookup returned 209. A record can remain accessible long after the choice it describes has changed."
    )
    b.note(
        "We located amendments with hindsight. The number of later edits measures potential exposure. It does not establish that every old record would have been harmful."
    )


def actions(b):
    b.page("meeting-increment", LABEL, "Would the reader see anything extra?")
    b.lead(
        "On 62 actions that involved an earlier decision, short reads added two routes beyond the first five search results. We found four additions after maintenance. An explicit lookup would have added thirteen and eleven respectively."
    )
    x = data("report-reception")["access"]
    widening(b, x, "codex")
    assert x["all"]["old"]["codex"]["local"]["states"] == {"resolved": 8}
    assert x["all"]["new"]["codex"]["local"]["states"] == {"resolved": 12}
    b.para(
        "Across all 62 actions, regional reads gained five statements and lost one with maintenance. Three gains involved xarray. The other two were the Helm change retiring an interface and the second departure from the Fedora rule. Every addition beyond search came from cases we discovered by following the original file. There were none in the 27 cases we found by searching later messages."
    )
    b.head("Why four explicit returns disappeared")
    b.para(
        "Of the four earlier losses on regional lookup, only one had reached an ordinary read of the same lines in the first place. That was the FHIR default, which the maintainer had since retired. In the other three cases the original lookup had shown an unresolved record. A full read still returned all three after maintenance."
    )
    b.head("The three histories where we could not find a second explanation")
    b.para(
        "Swift had no accepted registration, so it added nothing on any of the three later actions. Serverless had a resolved link on its one action and the original report came first in search. The Fedora record appeared on all six full reads and no original regional reads. After maintenance it appeared at one "
        + later(1655, 1696, "later edit")
        + ", where the original message ranked tenth."
    )
    b.note(
        "At the first action per choice, the extra regional return after maintenance concerned Helm. Search already led to the change. A route to a source and a statement delivered to a reader are different outcomes. Neither establishes that the advice changed an implementation."
    )
