"""Check a historical record independently of whether a file still reveals it."""

import json
from collections import Counter

from .layout import DATA, data, link, rows

LABEL = "Appendix   /   Inspecting a record by name"


def paired():
    def read(stem):
        with (DATA / (stem + "record-state.jsonl")).open() as f:
            for line in f:
                raw = json.loads(line)
                for row in raw["checks"][1:]:
                    yield row["id"], row["sides"]

    def assess(sides):
        retained = [s for s in sides if s["state"] in ("resolved", "moved")]
        stable = [s for s in retained if not s["different"]]
        return [
            any(s["state"] == "moved" for s in retained),
            any(s["different"] for s in retained),
            len(retained) < len(sides),
            bool(stable),
            len(stable) == len(sides),
            all(s["state"] == "resolved" for s in stable) and len(stable) == len(sides),
        ]

    flags = [Counter() for _ in range(6)]
    n = 0
    for (k, old), (j, now) in zip(read("first-"), read(""), strict=True):
        assert k == j and len(old) == len(now)
        if not old:
            continue
        n += 1
        for f, a, b in zip(flags, assess(old), assess(now), strict=True):
            f[a, b] += 1
    assert n == 838 and all(sum(f.values()) == n for f in flags)
    return [
        [
            f[True, True] + f[True, False],
            f[True, True] + f[False, True],
            f[False, True],
            f[True, False],
        ]
        for f in flags
    ]


def correction(b):
    b.page("index-date", LABEL, "When the file list lags behind")
    b.lead(
        "We found three discrepancies when we checked a pointer by its identifier after looking it up by file. The two methods had read the same revision. They had different lists of places to look for a passage that had moved."
    )
    b.para(
        "We used the version option of m3m 0.1.2 to read Git objects without running code from the project. We initially moved the branch on every review but updated the index only when attempting a registration. The tool uses that index to find candidate file names. In the direct check, the list still reflected the original filing. In the larger history, it reflected the most recent filing attempt."
    )
    b.para(
        "Changing the index alone reproduced the discrepancies. We repeated both procedures with the index set to the parent of each review. We checked its tree identity. The following comparison concerns the separate check by identifier, including records no file lookup found."
    )
    names = [
        "At least one move",
        "At least one change to text",
        "At least one unresolved passage",
        "Any unchanged passage",
        "All text unchanged, moves allowed",
        "All unchanged at original paths",
    ]
    matrix = [[name, *v] for name, v in zip(names, paired(), strict=True)]
    assert matrix[0][1:] == [3, 20, 18, 1] and matrix[3][1:] == [739, 750, 11, 0]
    b.grid(
        ["Result by reference", "First", "Dated", "In", "Out"],
        matrix,
        [238, 67, 67, 55, 55],
        dy=21,
        highlight=(0, 3),
    )
    b.caption(
        "838 references with a registered pointer.",
        "In and Out count references meeting the criterion in just the dated or just the initial reading. The 986 reviews cited 847 distinct sources. We tried to file each source and succeeded on 711. Each row allows repeated use of a source.",
    )
    b.head("Why it matters")
    b.para(
        "The first index left seven passages missing and one ambiguous on an "
        + link(
            "https://github.com/pydata/xarray/commit/371fcfb4685457a73c8898d968795e0d0aa5aaef",
            "xarray review",
        )
        + ". With the dated index the tool found five of the seven missing passages in other locations. Four had identical text and one had changed. The one ambiguous match still had too many candidates. The same note could now survive a filter requiring one unchanged passage."
    )
    b.note(
        "These checks assess whether the old text is identifiable. They do not establish that the original decision still holds. A reader needs the identifier to inspect the record this way. We kept these checks out of the retrieval counts."
    )


def reconciliation(b):
    b.page("index-recheck", LABEL, "What changed in the replay?")
    a = data("index-changes")
    t = data("index-maintenance")
    assert not a["dated_mismatches"] and not a["changed_target_positions"]
    assert len(a["former_mismatches"]) == 3 and a["changed_records"] == 34
    assert (
        len(a["sides"]) == 71
        and sum(s["former"]["state"] != s["dated"]["state"] for s in a["sides"]) == 40
    )
    (event,) = a["changed_returns"]
    assert event["policy"] == "forward" and not event["target"] and event["change"] == "added"
    b.lead(
        "In 5,444 file lookups the corrected list of candidates added one record on one file in Vyper. It left the ranks of the cited changes intact. All three disagreements with direct inspection disappeared."
    )
    b.para(
        "The correction affected one of the other records on this "
        + link("https://github.com/" + event["project"] + "/commit/" + event["id"], "review")
        + ". The extra record had one changed passage. It raised the forward count of distinct candidates outside Git’s first five from 8,127 to 8,128. All results in this report use the corrected counts unless explicitly labeled as the first reading."
    )
    b.para(
        "When we asked for a record by identifier, the two runs differed on 71 passage checks across 34 references. Forty changed category. Twenty-nine passages previously considered missing or broken were found elsewhere. Ten moved into the ambiguous category from a failure and one from a move. On 31 the category stayed the same but diagnostic details changed."
    )
    assert a["transitions"] == {
        "broken/broken": 25,
        "ambiguous/ambiguous": 6,
        "moved/ambiguous": 1,
        "broken/ambiguous": 3,
        "missing/moved": 20,
        "broken/moved": 9,
        "missing/ambiguous": 7,
    }
    b.head("The earlier maintenance studies")
    out = []
    for name, code in [
        ("Drift checks", "upkeep-drift"),
        ("Maintenance decisions", "renew-operations"),
        ("Pre-edit lookups", "report-lookups"),
        ("SQLGlot history", "visibility-chain"),
    ]:
        g = t[code]
        assert g["before"] == g["after"]
        out.append([name, g["histories"], f"{g['after']:,}", len(g["different"])])
    assert [k[-1] for k in out] == [1, 2, 0, 0]
    b.grid(
        ["Procedure", "Histories", "Observations", "Affected histories"],
        out,
        [180, 78, 99, 125],
        dy=21,
    )
    b.caption(
        "Each row compares two runs.",
        "The last row counts 311 recorded runs in one history across 2,327 revisions. The separate test of automatic delivery on file reads already used the dated list.",
    )
    b.para(
        "In Helm, two late drift checks changed from missing to moved. The recorded alert on one maintenance visit in Helm and one in mkosi changed the same way. Neither the maintenance actions nor their costs changed. The 1,910 pre-edit observations were identical."
    )
    b.note(
        "The original receipts remain in the evidence files alongside the dated checks. See paper/index-replay.md and review/index_replay.py. No model received additional information or a second opportunity as a result of this correction."
    )


def filters(b):
    b.page("record-checks", LABEL, "What survives a text check?")
    h = data("record-filters")
    b.lead(
        "A rule requiring every passage to survive would remove about half the citations recovered by forward filing. Requiring just one unchanged passage would keep 76 of the 77."
    )
    b.para(
        "First we used actual file lookup. For each return of a cited change we then asked whether an analyst who knew its identifier could find the same text. A changed line can still be located. A moved passage can still be identical. A passage the tool cannot find gives us neither assurance."
    )
    out = []
    for arm, tag in [("forward", "Forward"), ("enriched", "Targets")]:
        for group, title in [
            ("all", "all"),
            ("sustained", "sustained"),
            ("qualified", "qualified"),
        ]:
            for profile in ("all", "beyond"):
                result = h[arm][group][profile]
                r = result["returned"]
                row = [
                    tag + "   /   " + title if profile == "all" else "     Outside first five",
                    result["n"],
                    result["filed"]["n"],
                ]
                out.append(row + [r[k] for k in ("n", "any_text", "whole", "here")])
    assert out[0][1:] == [986, 102, 77, 76, 38, 38] and out[6][1:] == [986, 838, 547, 506, 309, 307]
    b.grid(
        ["Filing and later use", "Cases", "Filed", "Found", "Any", "Every", "In place"],
        out,
        [158, 50, 49, 56, 48, 56, 65],
        highlight=(0, 6),
        dy=18.5,
    )
    b.caption(
        "One review per case.",
        "The indented rows omit sources among the first five combined Git results. Targets includes a filing offer for every citation, using hindsight. Found accepts every return. Any and Every require unchanged text, allowing moves. In place also requires each original path.",
    )
    b.para(
        "Among the 197 reviews where the developer carried forward or qualified the earlier point, forward filing returned fifteen sources. All fifteen had some intact text. Seven had all of it. In the larger inventory a strict all-text filter would remove 44 of the 106 sustained citations and eleven of the 27 qualified ones."
    )
    b.note(
        "We know the subsequent use of the citation. We have no equivalent assessment for every competing record. These counts measure what a filter can discard among the targets. They cannot tell us how much irrelevant reading the filter would spare."
    )


def inspected(b):
    b.page("record-misses", LABEL, "Intact but out of reach")
    h = data("record-filters")
    b.lead(
        "When we offered every cited change, lookup missed 291 registered records. Of those, 142 retained every passage at its original path. Repairing broken locations could not by itself close this gap."
    )
    g = h["enriched"]["all"]["all"]
    assert g["missed"]["n"] == 291 and g["missed"]["here"] == 142
    b.para(
        "These checks cover the 838 reviews with a registration in that inventory. A pointer can attach to several passages. The first table counts reviews. A record with eight passages can have one textual change and an unrelated failure at another site."
    )
    groups = [g["returned"], g["missed"], g["filed"]]
    labels = [
        ("Reviewed", "n"),
        ("Any unchanged text", "any_text"),
        ("Every passage unchanged", "whole"),
        ("All intact on original paths", "here"),
        ("At least one change", "different"),
        ("At least one failed location", "has_failure"),
        ("Any movement", "moved_any"),
    ]
    b.grid(
        ["Record at the later parent", "Found", "Missed", "Registered"],
        [[name, *[r[k] for r in groups]] for name, k in labels],
        [215, 83, 83, 101],
        dy=18.5,
        highlight=(0, 3),
    )
    b.head("Separate the passages")
    counts = [
        ("Text unchanged in place", "kept"),
        ("Text unchanged after move", "moved"),
        ("Text changed", "changed"),
        ("Multiple candidates", "ambiguous"),
        ("Broken", "broken"),
        ("Missing", "missing"),
        ("All passages", "sites"),
    ]
    assert all(x["unavailable"] == 0 for x in groups)
    b.grid(
        ["Individual passages", "Found", "Missed", "Registered"],
        [[name, *[f"{r[k]:,}" for r in groups]] for name, k in counts],
        [215, 83, 83, 101],
        dy=18.5,
        highlight=(6,),
    )
    b.caption(
        "Each passage inherits its record’s return status.",
        "Ten of the 302 changed passages had also moved. Counting them only as changes makes the rows additive. The file lookup can still return a record with a missing passage.",
    )
    b.note(
        "In the forward inventory all 25 stored records missed by lookup retained at least one passage intact. Fifteen retained them all on their original paths. The full table in paper/record-filters.json separates age, project, period, shared paths and prior search."
    )


def examples(b):
    b.page("record-cases", LABEL, "The rule and the text can part")
    b.lead(
        "Two Django changes show why text alone cannot certify a memory. In one the old reason survived two edits. In the other a new exception was needed even though the old lines were intact."
    )
    ix = {r["id"][:10]: r for r in rows("record-sides") if r["policy"] == "enriched"}

    def pair(k, verdict, sites, kept, changed, failed, days):
        r = ix[k]
        assert r["hit"] == "1" and r["git"] == "0" and r["fate"] == verdict
        assert [int(r[t]) for t in ("sites", "kept", "changed", "failed", "days")] == [
            sites,
            kept,
            changed,
            failed,
            days,
        ]
        prefix = "https://github.com/" + r["project"] + "/commit/"
        return link(prefix + r["source"], "earlier change"), link(prefix + r["id"], "later review")

    x, y = pair("9b9c805ced", "S", 2, 0, 2, 0, 1251)
    b.head("The same explanation after both passages changed")
    b.para(
        f"An {x} removed unnecessary escapes from patterns in validators. A dash at either end of a character set does not need an escape to prevent a range. The {y} applied the same reasoning in different files 1,251 days later. Both of the originally selected passages had changed. A requirement for even one unchanged passage would have suppressed this citation."
    )
    x, y = pair("73df8b54a2", "Q", 1, 1, 0, 0, 2338)
    b.head("A narrower rule after six years")
    b.para(
        f"The {x} made a database refresh clear a model’s cached relations. The {y} described a regression. Merely accessing a deferred field should leave reverse relations alone. Although 2,338 days had passed, the tool located the one selected passage intact on its original path. A check for text changes would give no warning about this exception."
    )
    x, y = pair("23911445cb", "S", 1, 0, 0, 1, 838)
    b.head("A useful precedent with no surviving match")
    b.para(
        f"In SQLGlot an {x} added a time zone argument to PostgreSQL date truncation. After 838 days the {y} explained that SQL generation knew about this argument while parsing still dropped it. The precedent gave a reason to preserve the argument through a round trip. The tool classified its one passage as broken."
    )
    b.para(
        "All three citations returned on a file lookup when their original filings were guaranteed an attempt. None was among the first five combined Git results. We chose the illustrations after checking the passage states. They show what is possible given a filing decision."
    )
    b.note(
        "The labels sustained and qualified come from the developers’ later descriptions. They concern one nominated reason or goal. They cannot establish that all aspects of the earlier implementation remained correct."
    )
