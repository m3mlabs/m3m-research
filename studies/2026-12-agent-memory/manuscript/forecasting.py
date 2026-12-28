"""From a fresh release decision to a particular future read, with the interface audit."""

import json

from .layout import DATA, HEAVY, INK, LINE, MONO, TEAL, WARM, L, R, data, link, rows


def main(b):
    b.page("write-now", "13   /   Public histories", "Would an agent save the right rule?")
    q = data("forecast-results")
    assert q["jobs"] == 952 and q["pairs"] == 19398
    assert q["tokens"] == {"input": 1450845, "output": 14657}
    assert q["stored"] == {"first": 9, "chosen": 9}
    b.lead(
        "At the time of a release, an author does not know which change will matter six months later. We asked Qwen4 to make that decision at 867 integrations. Only nine replies produced a record."
    )
    b.para(
        "We used the same 51 project histories. At each integration with a place to attach a note, a fresh local model saw the request, earlier discussion, a test excerpt and up to eight locations in the merged change. It could pick one and explain it in 65 words or skip. We registered the choices in m3m, then replayed the later jobs without showing them to the author."
    )
    b.head("Where the record disappeared")
    steps = q["keep"]
    table = []
    for name, stage in [
        ("Decision to preserve", steps["identified"]),
        ("Author left a note", steps["authored"]),
        ("Note states the point accurately", steps["supported_point"]),
        ("All material claims supported", steps["strict"]),
        ("Fully supported note on a short read", steps["chosen"]["read"]["strict"]),
    ]:
        table.append([name, stage["authors"], stage["pairs"], stage["jobs"]])
    assert [v[-1] for v in table] == [212, 6, 6, 1, 0]
    b.grid(
        ["Stage", "Releases", "Pairs", "Later jobs"],
        table,
        [235, 87, 71, 89],
        highlight=(0, 4),
        dy=20,
    )
    assert len({r["project"] for r in rows("forecast-cases") if r["kind"] == "preserve"}) == 35
    b.caption(
        "Same calendar, different units.",
        "Each pair joins a release to a later job. Some jobs depend on several releases. The identified rules span 35 projects. Across 1,419 short reads and all 952 jobs, including jobs with no read, we found no further return outside the assessment.",
    )
    b.para(
        "The one fully supported rule covered new state in a recursive testing strategy. A later developer needed to handle nested draws without sharing one test’s state across threads. The record was still attached to the same file. Both the short read and an explicit lookup of those lines missed it. Discussion search placed the earlier release first."
    )
    b.para(
        "The other five matches shared one source. Its note explained a naming convention correctly and overstated which fields were allowed. Even giving credit for its correct core, the chosen line missed all five. Moving the same text to the first changed location reached two of them."
    )
    b.head("A limit on the benefit of better retrieval")
    b.para(
        "Perfect delivery of every original save could reach only six of the 212 known opportunities, even granting full credit for the disputed record. No save covered a rule that later needed revision. In this setup the first obstacle to improvement was the decision to leave a record."
    )
    b.note(
        "We measured what could have reached a later worker. No participant edited code from these new notes. The format check in Appendix J expands the set of saves and tests a wider lookup."
    )


def basis(b):
    b.page("write-basis", "Appendix   /   Release decisions", "The cost of being selective")
    b.lead(
        "Of the 239 integrations that later mattered in our review, 172 elicited a plain skip. Another 65 produced an invalid response. Two produced a note in the requested form."
    )
    s = data("forecast-results")
    a = [json.loads(t) for t in (DATA / "forecast.jsonl").read_text().splitlines()]
    assert len(a) == 898 and sum(len(q["menu"]) > 1 for q in a) == 609
    assert len({q["project"] for q in a if q["menu"]}) == 48
    b.para(
        "We included all 898 integrations with a later opening. Thirty-one had no eligible location. That left 867 calls across 48 of 51 projects. We shuffled both the queue and the display order within a release, used a fresh context and ran Qwen4 in direct mode. Each call allowed 192 output tokens. A local program added the release reference and invoked the real CLI."
    )
    table = []
    for key, label in [
        ("save", "Save"),
        ("skip", "Skip"),
        ("format", "Format error"),
        ("capped", "Token limit"),
        ("no_site", "No location"),
    ]:
        row = s["future"][key]
        table.append(
            [
                label,
                row["n"],
                row["decision"],
                f"{row['exposures']['median']:g}",
                round(row["days"]["median"]),
            ]
        )
    assert [v[2] for v in table] == [2, 172, 65, 0, 0]
    b.grid(
        ["Response", "Releases", "Mattered", "Later jobs", "Days"],
        table,
        [150, 80, 81, 91, 80],
        dy=18.6,
        highlight=(0,),
    )
    b.caption(
        "Selection and follow-up.",
        "We counted a release as having mattered if it supplied at least one rule to keep or reconsider. The last two columns give medians for the number of later openings and the delay to the last one. Follow-up ends with the sampled history.",
    )
    b.para(
        "The nine saves preceded 147 later assignments counted with multiplicity. On eight saves there was a choice of location. The writer picked the first displayed option once, compared with 1.63 expected under uniform selection. It picked a different location from the first one in file order seven times."
    )
    b.head("What the evidence supports")
    b.para(
        "We rated every save among the 239 relevant releases and every save in a separate hash sample of 256 releases. Only one sample member produced a save, a supported Phpactor rule about UTF-16 positions. The combined audit had only three notes. The duplicated cards appeared next to their originals. Agreement on all three provides little information about reliability."
    )
    b.para(
        "Both placements accepted all nine notes. The short read alone returned no note at the chosen sites and two at the first sites. Explicit lookup of those regions produced six and eight returns respectively, all from a single release. Four were pointers and two were unrelated. Only the first sites yielded the two returns that conveyed an identified point."
    )
    b.note(
        "Author cost was 1,450,845 input and 14,657 output tokens. The authors received an explicit invitation to save, along with a warning about unnecessary text. This is one combination of instructions, model and response grammar. A different prompt could change both the abstention rate and the accuracy of saved text."
    )


def span(b, x, y, length, width, start, end, label, offset, color):
    lo = x + (start - 1) / length * width
    hi = x + end / length * width
    b.rect(lo, y, max(2.7, hi - lo), 8, color)
    pos = lo + (hi - lo) / 2
    b.line(pos, y + 4, pos, y + offset + (-2 if offset > 0 else 3), color, 0.7)
    b.text(pos, y + offset + (8.8 if offset > 0 else 0), label, HEAVY, 8.25, color, "middle")


def locations(b):
    b.page("write-location", "Appendix   /   Following two records", "Right file, wrong lines")
    b.lead(
        "Both notes that stated an earlier decision pointed to code implementing it. Neither selected location returned the explanation during a short read on any of the six later jobs that revisited the point."
    )
    rec = [q for q in rows("forecast-cases") if q["save"] == "1"]
    assert len(rec) == 6 and sum(int(q["first_read"]) for q in rec) == 2
    assert all(q["chosen_read"] == q["chosen_lookup"] == "0" and q["site"] == "direct" for q in rec)
    h = "https://github.com/HypothesisWorks/hypothesis/"
    d = "https://github.com/s-knibbs/dataclasses-jsonschema/"
    b.head("A thread-local limit in Hypothesis")
    b.para(
        "A "
        + link(h + "pull/2783", "January 2021 fix")
        + " kept the limit on recursive draws separate for each thread. The writer warned against putting new mutable state on a shared strategy. In "
        + link(h + "pull/2889", "a later change")
        + " the implementation needed to restore an outer limit after a nested draw. A worker could solve the nesting problem and reintroduce the old race."
    )
    for index, (title, length, one, pick, visit) in enumerate(
        [
            ("recursive.py", 96, (16, 16), (33, 49), (59, 79)),
            ("__init__.py", 340, (175, 177), (282, 282), (171, 191)),
        ]
    ):
        if index:
            b.head("A field name in dataclasses-jsonschema")
            b.para(
                "After "
                + link(d + "pull/86", "a user asked to serialize _id")
                + ", the library reserved two underscores for its own fields. The selected site dealt with excluding private names. The first location changed internal storage itself. That was closer to the new storage introduced for "
                + link(d + "pull/92", "type tags")
                + "."
            )
        y = b.y + 27
        b.text(L, y + 7, title, MONO, 9, INK)
        x = L + 104
        b.line(x, y + 4, R, y + 4, LINE, 1)
        for bounds, label, offset, color in [
            (visit, "Read", 17, TEAL),
            (one, "First", -10, INK),
            (pick, "Chosen", -10, WARM),
        ]:
            left, right = bounds
            where = str(left) if left == right else f"{left}–{right}"
            span(b, x, y, length, R - x, left, right, label + "  " + where, offset, color)
        b.space(67)
    b.caption(
        "Locations at two dates.",
        "Numbers are lines at registration and at the later read. Each diagram has its own scale. A change in between can move a selection. We verified returns with the CLI. Both selections still resolved without reported drift in all six comparisons.",
    )
    b.para(
        "The note overstated the rule by implying every single-underscore field was included and that the prefix was configurable. The input retained a base-field exclusion and showed a fixed prefix. Under the more permissive assessment we counted the accurate naming rule on five later jobs."
    )
    b.para(
        "A first-location link returned this text on jobs 92 and 104. The old release ranked sixth and second respectively in discussion search. Only the former added a source beyond the first five results. The remaining three jobs saw no such return. Removing this project eliminates both examples."
    )
    b.note(
        "No strict return was available to compare by delay or distance. The original calendar included 99 preservation pairs at least a year apart. The sole fully supported match came 30 to 89 days after integration."
    )


def syntax(b):
    b.page("write-syntax", "Appendix   /   Release decisions", "How much did the syntax matter?")
    q = data("syntax-results")
    assert q["support"] == {"supported": 13, "exceeds": 3, "wrong": 4}
    assert q["changed_projects"] == 14 and q["location"] == {"direct": 20}
    assert q["included"] == {"chosen": 29, "first": 29}
    b.lead(
        "The menu said Site 2. The instructions required SAVE 2. We counted a second set of answers that used the label exactly as it appeared in the menu."
    )
    b.para(
        "This check followed inspection of the original results. We accepted SAVE Site 2 with or without a comma after SAVE, retaining the checks on the number and the reason. We used the same replies throughout. Of 180 format errors, 143 began with SKIP and 21 with SAVE. The new rule admitted 20."
    )
    b.head("How much could a perfect delivery system reach?")
    table = []
    for k, label in [
        ("original", "Original saves"),
        ("expanded", "Also accept Site"),
        ("other_failures", "All errors except SKIP replies"),
        ("all_failures", "All errors, including SKIP replies"),
    ]:
        z = q["bounds"][k]
        table.append([label, z["preserve"]["authors"], z["preserve"]["jobs"], z["revise"]["jobs"]])
    assert [r[2] for r in table] == [6, 21, 27, 76]
    b.grid(
        ["Cumulative rule", "Sources", "Keep / 212", "Revisit / 56"],
        table,
        [207, 81, 95, 99],
        highlight=(1,),
        dy=19,
    )
    b.caption(
        "Optimistic ceilings, in later jobs.",
        "The source count covers earlier releases with a rule to keep. We gave each eligible reply full credit for anticipating every relevant point and delivering it to every later job. Errors include one truncated response. The 677 valid skips remain skips throughout.",
    )
    z = q["preserve"]
    assert [z[k]["jobs"] for k in ("authored", "supported_point", "strict")] == [21, 10, 3]
    assert all(
        z[p]["read"]["strict"]["jobs"] == 0 and z[p]["lookup"]["strict"]["jobs"] == 2
        for p in ("first", "chosen")
    )
    b.para(
        "The model chose a directly related location for all 20 extra notes. Thirteen were supported by the supplied evidence, three went beyond it and four made an error. For instance, a record correctly described how the schema library converts Python literal types but turned two known limitations into advice to keep them."
    )
    b.head("The two returns came from the same release")
    url = "https://github.com/DevExpress/devextreme-react/pull/"
    b.para(
        "Across all 29 notes, ten later jobs had an accurate statement of the point to preserve. Requiring support for every claim left three. Short reads still returned none. Explicit regional lookup returned two with either placement. Both came from "
        + link(url + "59", "a DevExtreme React fix")
        + " that routed changed renderers to the widget."
    )
    b.para(
        "That rule mattered when routing properties in "
        + link(url + "181", "one later job")
        + " and suppressing repeated updates in "
        + link(url + "222", "another")
        + ". The latter risked ignoring changes to renderers along with other function properties. Only that job lacked the earlier release among the first five discussion results."
    )
    b.para(
        "Giving credit for a correct point despite errors elsewhere raises explicit returns at the first site from two jobs to six. The chosen site still reached two. Removing the schema project erases this difference."
    )
    b.note(
        "Neither of the two choices to revisit reached the reader. One record asked for a check but misstated the original cause of the problem. This experiment measures available evidence. We did not run repairs with these records."
    )


def file_scope(b):
    b.page("write-file", "Appendix   /   Release decisions", "What a whole-file lookup buys")
    z = data("file-scope")
    assert all(r["lost"]["total"]["pairs"] == 0 for r in z.values())
    b.lead(
        "Looking up entire files recovered the missing Hypothesis rule. This also brought back records with little bearing on the job and two from releases with decisions to revisit."
    )
    b.para(
        "After the first results we repeated the project histories with saves. We checked the narrow results against the previous runs, then compared looking up the same lines with looking up the entire file. We kept jobs without a save or a read. No earlier return was lost."
    )
    table = []
    for mode, total in [("original", 9), ("expanded", 29)]:
        for site, name in [("chosen", "Chosen"), ("first", "First")]:
            u = z[mode + "_" + site]
            for breadth, label in [("region", "Lines"), ("file", "File")]:
                r = u[breadth]
                table.append(
                    [
                        total,
                        name,
                        label,
                        r["total"]["pairs"],
                        r["strict"]["jobs"],
                        r["point"]["jobs"],
                        f"{r['chars']:,}",
                    ]
                )
    assert [r[4] for r in table] == [0, 1, 0, 1, 2, 3, 2, 3]
    b.grid(
        ["Notes", "Site", "Scope", "Pairs", "Full", "Core", "Characters"],
        table,
        [54, 66, 59, 65, 62, 70, 106],
        dy=18.3,
        highlight=(1, 5),
    )
    b.caption(
        "Explicit requests in the same 952 jobs.",
        "Pairs are distinct combinations of a returned release and a later job. Full counts jobs with a fully supported record of a rule to preserve. Core allows overstatement elsewhere in the same note. We counted characters in the reasons each time they appeared, including release references but excluding interface text.",
    )
    b.para(
        "At the selected sites, the nine original notes led to 181 requests per scope across 124 jobs with a prior save and a read. The expanded set produced 373 requests across 252 jobs. A job could trigger several requests. The longest response in the expanded set contained 1,147 characters of reasons."
    )
    q = z["expanded_chosen"]
    assert q["file"]["chars"] == 20305 and q["region"]["chars"] == 4395
    assert q["more"]["by_kind"] == dict(outside=1, pointer=14, preserve=19, revise=2, unrelated=7)
    b.head("The additional 43 returns")
    b.para(
        "Nineteen concerned an earlier change with some rule to keep. Only one added a fully supported account of the rule, in a job where ordinary discussion search already ranked the source first. Two concerned a decision to revisit. Fourteen were leads, seven were unrelated and one fell outside the initial assessment."
    )
    b.para(
        "That last pair joined JuliaSyntax releases 317 and 566. Even crediting it in full raises coverage to at most four of 952 jobs. With only three observed hits, this experiment offers little guidance on placement skill. It does show exactly which misses a broader request could fix."
    )
    b.note(
        "At the writer’s chosen sites the wider query returned 4.62 times as much text for the 29 notes. The 15,910 extra characters are a measure of material returned. They do not measure attention, token charges or time saved."
    )
