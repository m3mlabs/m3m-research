"""A public artifact intervention and a test of the reason a pointer returned."""

from .hindsight import listed
from .layout import link, rows

BASE = "https://github.com/tobymao/sqlglot/"


def pr(n, title):
    return link(BASE + "pull/" + str(n), title)


def precedent(b):
    (old,) = listed("column-evidence")
    (s,) = (
        v
        for v in rows("statement-gaps")
        if v["earlier"] == old["hits"]["message"][0] and v["later"].startswith("6678ee028")
    )
    assert s["rank"] == "60" and s["days"] == "413" and s["generous"] == "0"
    b.page("column-syntax", "Appendix   /   SQLGlot", "What did the precedent mean?")
    b.lead(
        "A column can be invisible in a database table. Two SQLGlot changes handled different ways to say so. The first left behind two conflicting clues about where to implement the second."
    )
    b.head("27 February 2025   /   Change an existing column")
    b.para(
        f"The {pr(4809, 'first contribution')} supported setting or clearing visibility on an existing column. Its author described different ways databases express this operation. The chosen form was specific to MySQL. Yet the code went into the common parser, where every dialect we tried would recognize it."
    )
    b.para(
        "An agent copying the code location might add the next operation to the common parser too. An agent following the distinction in the message might limit it to MySQL. The old change also documented a gap. Column definitions still lacked this support."
    )
    b.head("17 April 2026   /   Define a new column")
    b.para(
        f"After 2,325 intervening changes, {pr(7510, 'the next contribution')} added the keyword INVISIBLE to column definitions. It explicitly credited the earlier work. It registered the new parser entry only for MySQL. Other constraints already showed how to do that. The patch offered a natural word to search for, with no reference to the old pull number on the added or removed lines."
    )
    b.grid(
        ["Route from the later edit", "What the investigator saw"],
        [
            ["Nearby parent code", "A MySQL registration for ZEROFILL"],
            ["Four Git lists combined", "The earlier change at position 60"],
            ["Earlier messages with INVISIBLE", "The same change first of three"],
            ["Projected m3m review", "A pending record among 68"],
        ],
        [212, 270],
        dy=24,
        align="ll",
        highlight=(2,),
    )
    b.caption(
        "The ranking used the later patch.",
        "The local code offered an implementation pattern. We found no direct statement of the earlier distinction there or in the first five messages. The literal word was chosen after reading both revisions.",
    )
    b.para(
        "The question we could answer was narrow. Holding the rest of the later implementation fixed, would choosing a different location change parser behavior even if the published tests passed?"
    )
    b.note(
        "This is an intervention on open source software. We did not ask a model to imitate either author. The study observes a surviving rationale, a later citation and a measurable implementation choice. How the later author found the earlier change remains unknown."
    )


def typed(b):
    a = listed("column-replays")
    assert len(a) == 20 and a[:10] == a[10:]
    b.page("column-parser", "Appendix   /   SQLGlot", "Two implementations pass")
    b.lead(
        "Moving one entry into the common parser changed ten outcomes in five other dialects. The corrected MySQL tests accepted both placements."
    )
    b.para(
        "We exported 76 or 177 Python files at each revision and ran Python 3.12.14 without network access. The probes asked the library to parse and reprint two forms for modifying visibility, two for creating or adding an invisible column and one unrelated numeric constraint. We used MySQL, the default dialect, Oracle, Postgres, SQLite and TSQL."
    )
    table = []
    for index, name, tests in [
        (0, "Before the old change", "1 pass"),
        (1, "Old change", "1 pass"),
        (2, "Parent of the new change", "1 pass"),
        (3, "New change", "1 error"),
        (4, "With corrected tests", "2 pass"),
        (7, "Common registration", "2 pass"),
        (8, "Registration removed", "2 errors"),
    ]:
        values = a[index]["result"]["outputs"]

        def count(keys, base):
            return sum(
                int(v["results"][k].get("typed", False))
                for k in keys
                for d, v in values.items()
                if (base is None or (d == "mysql") == base)
            )

        table.append(
            [
                name,
                count(("hide", "show"), None),
                count(("create", "add"), True),
                count(("create", "add"), False),
                count(("control",), None),
                tests,
            ]
        )
    b.grid(
        ["Version", "Old /12", "MySQL /2", "Other /10", "Ctrl /6", "Tests"],
        table,
        [168, 58, 71, 66, 52, 67],
        dy=21,
        highlight=(4, 5),
    )
    b.caption(
        "Structured parses across the six dialects.",
        "Old counts both ways of changing visibility. The next two columns split the new forms by parser. Ctrl counts the ZEROFILL example. Tests are the project’s MySQL definition test and, where available, its new visibility test.",
    )
    b.para(
        f"The new test omitted a required argument. A {pr(7513, 'test correction')} 3,553 seconds later left the library byte for byte unchanged. The corrected test also passed against the earlier library from that hour. Both the missing argument and the two passing placements reproduced in fresh processes."
    )
    b.para(
        "With the new entry absent, creating the table raised a parse error while adding a column could echo the original command as text. Echoing is insufficient if later tools must inspect the column. In the common version all ten additional cases became structured, but only five printed exactly as supplied."
    )
    b.note(
        "A structured parse measures what this version of SQLGlot represents. No database ran. The narrower implementation follows the later author’s stated scope. These probes do not establish which forms a database accepts or whether a more permissive parser is always undesirable."
    )


def warning(b):
    (t,) = listed("visibility-chain")
    assert (len(t["generator"]), len(t["runs"]), t["end"] - t["start"]) == (203, 311, 2326)
    orig, duplicate = listed("visibility-routes")
    assert orig == duplicate
    b.page("column-warning", "Appendix   /   SQLGlot", "Why did a warning return?")
    b.lead(
        "A change to the common generator brought the old record back. The record had already needed review for 190 days. Updating its locations silenced the warning."
    )
    b.para(
        "This was the only return for a missing point among 23 such cases in the reduced 2026 replay. The full checkout was unavailable. Of 365 prior records, 338 needed review before this change. Every one of the 68 that came back was among those 338."
    )
    b.head("Following the same three locations at 2,327 revisions")
    table = []
    for i, age, what, edits in [
        (4643, 413, "Three locations confirmed", 202),
        (5622, 190, "Expression text changed", 107),
        (6574, 49, "Expression file gone", 36),
        (6676, 37, "Parser selection broke", 27),
    ]:
        (r,) = (item for item in t["runs"] if item["pos"] == i)
        table.append([r["head"][:8], age, t["end"] - i, what, edits])
    b.grid(
        ["Change", "Days", "Steps", "First observed state", "Edits left"],
        table,
        [77, 49, 60, 217, 79],
        dy=22,
        align="lrrlr",
        highlight=(1,),
    )
    b.caption(
        "Distance to the later change.",
        "Steps count first-parent transitions. Edits left counts intervening changes to the common generator. It was the one site that still resolved unchanged. The full record includes 311 runs of locations including changes in line numbers.",
    )
    b.para(
        "We isolated the record in a new store and added the two production files missing from the projection. Changing only the generator in the review range was sufficient. Isolating the MySQL parser, the constraint file or the test file produced no return. In every trial the actual code under review stayed fixed."
    )
    b.para(
        "We then confirmed equivalent locations in the parent by hand. The same full change and all four single-file ranges went quiet. A lookup for the generator file still found either version of the record. A lookup at the exact edited line did not. Looking at the earlier generator implementation worked both times."
    )
    b.para(
        "The old unresolved parser selection also returned for an unrelated line at the very top of the parser. The updated one did not. A match at a familiar address alone can overstate how precisely a reminder was attached."
    )
    b.note(
        "The label and prose of the record stayed fixed in the location check. A reminder caused by backlog can happen to be useful. Its disappearance after maintenance does not mean the earlier reason has stopped mattering."
    )
