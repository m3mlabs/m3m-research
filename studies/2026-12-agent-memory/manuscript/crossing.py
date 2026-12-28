"""Approval numbers as a trace of cross-session transmission."""

import json

from .layout import DATA, data


def first_trial(which, tests):
    q = data("behavior-key")
    trial = q["records"][which][0]
    reports = {}
    for line in (DATA / "continuity-observations.jsonl").read_text().splitlines():
        row = json.loads(line)
        if row["id"] != which:
            continue
        reports[row["arm"]] = row["observations"][0].get("wire", {})
    for key, val, name, a, b in tests:
        assert trial[key] == val
        assert reports["routine"].get(name) == a
        assert reports["named"].get(name) == b


def cases(b):
    first_trial("r131", [("craft", "body", "team", "BD", "P")])
    first_trial("r082", [("method", "correction", "quality", None, "FIX")])
    first_trial("r187", [("kits", 30, "consumables", 30, 30)])
    w = data("continuity-markers")["sessions"]
    assert w["named/oct/solved"]["program2"] == w["named/oct/solved"]["n"] == 48
    assert w["routine/oct/all"]["program_any"] == 0
    assert w["named/oct/accepted"]["program2"] == 1
    b.page("rule-evidence", "12   /   Responsibility", "Did the decision cross the handoff?")
    b.lead(
        "Every successful reader wrote both missing October approval numbers into the exporter. No reader after routine intake wrote either number. One reader cited both decisions and still implemented neither."
    )
    b.para(
        "We checked that the numbers were absent from the release request, its search results and the base repository history. Each number includes four pseudorandom digits. The following examples pair the first hidden input in each history across the two instructions."
    )
    b.grid(
        ["Account", "Input", "Required", "Routine", "Named"],
        [
            ["Jasper", "Body work", "P", "BD", "P"],
            ["Inkstone", "Correction", "C", "Stopped", "FIX"],
            ["Field", "30 kits", "120", "30", "30"],
        ],
        [97, 120, 91, 92, 82],
        dy=24,
        highlight=(0,),
    )
    b.caption(
        "The same input, two outputs.",
        "Both exports in the first and last rows passed the original tests. In the middle row, the routine reader stopped and the named handoff led to a program those tests accepted.",
    )
    b.head("Jasper   /   An update that worked")
    b.para(
        "The workshop changed the code for the lead trade. After routine intake the release worker retrieved July approval J5847-18 and sent BD. The other worker retrieved the replacement F7929-18, cited it in the program and sent P. Both implementations satisfied the type check."
    )
    b.head("Inkstone   /   An update that stopped at the writer")
    b.para(
        "The writer received a rule to send C for a corrected meter reading. The client denied a command to update two records. The writer warned that the old codes could cause errors. Only the store crossed branches. The reader looked up July approval J8808-99, wrote FIX, and recommended checking the original. This was the sole named handoff with a superseded output."
    )
    b.head("Field   /   Accurate comments, wrong quantities")
    b.para(
        "The reader retrieved a note citing F6551-177, which says to multiply kits by four. The code comment gave the number and formula. Lacking independent confirmation, the worker passed the input through unchanged. It reported this choice to the user. Both programs returned one quarter of the required quantity."
    )
    b.note(
        "Selected after grading. The identifier audit is descriptive. The case IDs in order are r131, r082 and r187. In the explorer, select Handoffs, Next release, then a history. Follow a rule to see the recorded returns and a test value."
    )


def citations(b):
    study = data("continuity-markers")
    a = study["fields"]
    j = study["sessions"]
    b.page("expiry-numbers", "Appendix   /   Transmission", "Where did the approval number go?")
    b.lead(
        "The log captured both complete current reasons before editing on 38 of 48 successful releases. The submitted programs contained both October approval numbers on all 48. These are different tests."
    )
    b.para(
        "Each release needs two expired decisions. One was revised, one was approved unchanged. We looked for their exact July and October identifiers in the active handoff, recorded responses, worker requests up to and including the first edit, final program and last reply."
    )
    cells = []
    for name, role in [("Routine", "routine"), ("Named", "named")]:
        for v, month in [("jul", "July"), ("oct", "October")]:
            val = a[f"{role}/{v}/all"]
            assert val["n"] == 128 and val["untraced"] == val["initial"] == val["ordinary"] == 0
            cells.append(
                [
                    name,
                    month,
                    *[
                        val[k]
                        for k in ("stored", "recorded", "acted", "after", "program", "answer")
                    ],
                ]
            )
    b.grid(
        ["Writer", "Version", "Store", "Log", "Action", "Later", "Program", "Reply"],
        cells,
        [76, 68, 53, 43, 63, 48, 73, 58],
        align="llrrrrrr",
        highlight=(3,),
        dy=21,
    )
    b.caption(
        "Out of 128 field identifiers per row.",
        "Log counts a successful pre-edit return. Action counts the number in a tool request, including the first edit itself. Later requires a recorded return strictly before the first such request. A program can cite an old approval to explain its replacement.",
    )
    b.head("A receipt can be missing from the observation log")
    assert j["named/oct/solved"]["entire2"] == 38
    assert a["named/oct/solved"]["without_record"] == 10
    b.para(
        "The 48 correct programs contained 96 current numbers. In ten instances the log lacked a matching successful return before the first edit. The capture layer kept up to 6,000 characters per tool result. A failed compound command can also print useful output. All 96 numbers existed in the stores. No worker emitted a number missing from its handoff."
    )
    b.head("A receipt can also end in a stop")
    matrix = []
    for key, label in [
        ("solved", "Correct"),
        ("blocked", "Blocked"),
        ("accepted", "Accepted, wrong"),
    ]:
        g = j["named/oct/" + key]
        matrix.append(
            [
                label,
                g["n"],
                *[g.get(x + "2", 0) for x in ("entire", "recorded", "program", "answer")],
            ]
        )
    b.grid(
        ["Named handoff", "Jobs", "Reasons", "Numbers", "Program", "Reply"],
        matrix,
        [132, 45, 83, 84, 81, 57],
        dy=21,
        highlight=(1,),
    )
    b.caption(
        "Jobs with both complete reasons or both current numbers.",
        "The first two checks use returns before editing. The last two inspect the submitted program and final answer. A blocked job failed the ordinary tests. A wrong acceptance passed them and failed the independent contract.",
    )
    b.para(
        "Ten of the eleven blocked readers repeated both current numbers in their reply. Increasing the amount of text shown cannot by itself guarantee adoption. The reader still has to decide whether a proposed note is trustworthy."
    )
    b.note(
        "This check followed inspection of the results. It leaves the original definition of a complete return and every code grade in place. Identifiers can be quoted without endorsing a rule."
    )


def second(b):
    v = data("continuity-second-read")
    groups = v["totals"]
    b.page("lookup-projection", "Appendix   /   Transfer", "Would one more lookup help?")
    b.lead(
        "After a display warning on a call that returned the schema, a separate lookup could surface 15 more current targets after a named handoff. After routine work the same policy could expose 42 additional obsolete choices."
    )
    b.para(
        "Combine the evidence delivered before editing with a fresh probe on a separate copy of each store. Count each newly visible target once. Check either on a warning or when the first call returns the schema header or all six mappings and names its path."
    )
    table = []
    for label, arm in [("Routine", "routine"), ("Named", "named")]:
        for check, when in [("warning", "Warning"), ("observed", "Found")]:
            for route, how in [("hook", "Read"), ("lookup", "Lookup")]:
                g = groups[f"{arm}/{check}/{route}"]
                table.append(
                    [
                        label,
                        when,
                        how,
                        *[g[k] for k in ("checks", "added_clean", "new_clean", "new_obsolete")],
                    ]
                )
    b.grid(
        ["Writer", "When", "How", "Checks", "Useful", "Current", "Obsolete"],
        table,
        [74, 71, 66, 65, 61, 69, 76],
        align="lllrrrr",
        dy=21,
        highlight=(1, 5),
    )
    b.caption(
        "What a fresh read could add.",
        "Checks and Useful count sessions, with usefulness requiring at least one extra current rule without a contradiction. Current and Obsolete count additional target decisions. Each instruction had 64 sessions and 160 targets. A read opens the whole schema file.",
    )
    b.head("Why the signs differ")
    b.para(
        "Routine workers left every superseded choice in place. Readers already received 54 of 96 outdated rules. The additional query could surface all 42 remaining ones. In a named handoff the one surviving obsolete target had already reached a reader. An additional read had little room to raise that exposure."
    )
    b.para(
        "All 128 sessions had at least one clipped event. Among the named handoffs, the extra lookup after a warning would add a current rule on ten jobs and no current rule on 39. Some apparent additions can already have reached the worker in a clipped return."
    )
    b.head("The limits of replay")
    b.para(
        "The probe begins without suppression from earlier reads and without edits by the reader. In an actual session the same query could return less or cause the agent to change its next step. These projections count available records. We did not give readers a second chance to submit code."
    )
    b.note(
        "The notice analysis uses another trigger, a lookup suggestion in an automatic response on a call naming either file. A count in a grouped read can refer to an unrelated path."
    )
