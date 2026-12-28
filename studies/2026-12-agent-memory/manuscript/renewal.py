"""Maintenance cost once there is an actual assertion to correct."""

from .conversations import later, report
from .layout import data, rows


def main(b):
    b.page(
        "renew-overview",
        "07   /   Upkeep on public projects",
        "What if someone clears the warning?",
    )
    b.lead(
        f"A {report(465, 'Helm contributor')} wanted to add a method without breaking the existing interface. We linked that explanation to a comment in the patch. Years later a change in tense set off a warning. The next edit removed the arrangement altogether."
    )
    b.para(
        "Leaving the first warning open would make the second edit easy to overlook. Confirming the new wording would allow a fresh warning when the decision changed. How often would that help?"
    )
    b.para(
        "From 55 public accounts of decisions made elsewhere, we took the 37 choices fully implemented at the time. We wrote a short record for each, linked it to one line where possible and replayed later edits. Seven times the original advice clearly needed to change. In three other instances it was the implementation that needed fixing."
    )
    methods = data("renew-results")["methods"]
    values = []
    for k, label in (
        ("old_new", "Only new warnings"),
        ("old", "Show pending warnings too"),
        ("trigger", "Maintain and show new warnings"),
        ("shown", "Maintain and show pending ones too"),
    ):
        d = methods[k]
        values.append([label, d["displays"], len(d["amends"]), len(d["violates"])])
    b.grid(
        ["Policy at each edit", "Reviews", "Advice / 7", "Code / 3"],
        values,
        [246, 72, 82, 82],
        highlight=(1, 3),
        dy=22,
    )
    b.caption(
        "Each review concerns one record.",
        "Count until the advice first needs revision, including that change, or until the last observed version. Advice and Code count how often the policy asks for review at the event. The third row hides repeats while keeping every maintenance action in the fourth row. It measures which alerts were fresh. It cannot predict what someone who missed a reminder would do.",
    )
    b.head("What it took to reduce 284 reviews to 66")
    b.para(
        "We used hindsight to decide what to clear. We made 32 writes in isolated stores, including 12 changes of location that each needed confirmation. Some decisions remained unresolved over many edits. Neither this replay nor merely counting alerts tells us the time or skill required."
    )
    b.para(
        "Two records account for 165 of the 218 avoided displays. Leaving them out, review volume still fell from 101 to 48. An agent that clears warnings too freely could lose a reminder precisely when it would matter. We would track later errors as well as time spent on review."
    )
    b.note(
        "Four intended registrations failed, including one that would have needed amendment. These are retrospective examples. Appendix I3 gives the cases. Section 13B explains how we found the decisions."
    )


def questions(b):
    b.page(
        "renew-claims",
        "Appendix   /   Keeping advice current",
        "When did the advice need to change?",
    )
    b.lead(
        "A choice can become wrong, acquire an exception or outlive its purpose. We required direct evidence of a change to the guidance. A proposed change or a missing example left the case open."
    )
    changes = [r for r in rows("upkeep-events") if r["action"] == "!"]
    notes = {
        140: ("SUSHI", "Use active pending consultation.", "New rule"),
        465: ("Helm", "Retire the separate interface.", "Retire"),
        773: ("scikit-build-core", "Forced inclusion overrides exclusion.", "Exception"),
        1190: ("ESLint", "Trunk no longer sets the formatter.", "Retire"),
        1337: ("Swift Syntax", "Check Swift 6.0 in place of 5.11.", "New rule"),
        1539: ("Serverless", "Drop the SDK signature workaround.", "New rule"),
        1881: ("SUSHI", "Expansion no longer needs a filter.", "Retire"),
    }
    assert set(notes) == {int(v["n"]) for v in changes}
    cells = []
    for v in sorted(changes, key=lambda x: int(x["days"])):
        project, advice, kind = notes[int(v["n"])]
        cells.append([v["n"], project, v["days"], kind, advice])
    b.grid(
        ["ID", "Project", "Days", "Action", "Result"],
        cells,
        [40, 98, 42, 72, 230],
        align="rlrll",
        dy=20,
    )
    b.caption(
        "Days from integration to the change.",
        "Zero means less than 24 hours. Each ID links the original report to a dated change in upkeep-events.csv. Three more readings are below.",
    )
    b.para(
        f"Restoration matters. The {later(140, 119, 'early reversal')} reinstated active. A {later(140, 650, 'configuration change')} later made draft the fallback. We still count a period when the old instruction could have been harmful."
    )
    b.para(
        f"Scope matters. An {later(773, 597, 'experimental backend')} already complicated the wheel exclusion rule. The {later(773, 1023, 'later exemption')} clearly qualified the published instruction for the standard backend. We count only the latter as a firm amendment."
    )
    b.para(
        f"Responsibility matters. The {later(1190, 8330, 'formatter change')} removed the need to track Trunk’s version. A {later(1881, 458, 'separate deletion')} removed code expansion itself. Neither event implied that version agreement or complete examples had become unimportant."
    )
    b.para(
        f"A workaround needs an expiry condition. The {report(1539, 'Serverless report')} blamed an SDK issue on the accelerated upload path. The {later(1539, 2242, 'later patch')} dropped both the forced version and the issue link. A reader should verify the dependency before restoring the setting. The change by itself cannot establish that the upstream issue was fixed."
    )
    b.para(
        f"Even an explanation that still makes sense can yield an obsolete prescription. A feature check might still be unreliable when the {later(1337, 1830, 'Swift threshold')} changes. Retaining the rejected alternative and checking the version separately could preserve useful guidance."
    )
    b.note(
        "We also marked five possible changes, one of which preceded a firm event on the same record. Taking the earliest possible or firm event gives 11 histories. The underlying judgments and line references are in questions/upkeep.tsv and upkeep-key.md."
    )


def signals(b):
    b.page(
        "renew-watches", "Appendix   /   Keeping advice current", "How early did the alert fire?"
    )
    b.lead(
        "Among the 33 records accepted by the tool, looking for a change in the number of literal copies of the original line gave exactly the same 15 events as looking for new drift. Both caught four amendments."
    )
    d = data("upkeep-results")
    s = d["all"]
    assert (s["cases"], s["projects"], s["recurring"], s["possible"]) == (37, 17, 19, 11)
    cells = []
    for k, title in (
        ("file", "Each file edit"),
        ("literal", "Copy count changes"),
        ("near", "Also within three lines"),
        ("fresh", "New m3m warning"),
        ("drift", "Any m3m warning"),
    ):
        z = s[k]
        cells.append([title, z["gross"], z["returns"], z["through"], z["hit"], z["if_possible"]])
    b.grid(
        ["Trigger", "All", "Returns", "Through", "Firm / 7", "Broad / 11"],
        cells,
        [166, 52, 64, 69, 60, 71],
        dy=21,
        highlight=(3,),
    )
    b.caption(
        "The first two columns cover the whole follow-up.",
        "Returns count known actions on the same point among 56 observed, including seven outside the file. Through stops at the first firm amendment. Firm and Broad count signals at the first qualifying event, using the two readings on the previous page.",
    )
    b.para(
        "We took the first patch reference supporting the choice and used a weaker hint once. One reference had no new line. Three failed even after we widened the range, including the Swift gate that changed at its next edit. A textual comparison can still watch that line. All 33 accepted records used a single line."
    )
    b.para(
        "We asked m3m 0.1.2 to check drift in separate stores across 3,192 record and revision combinations. On 1,910 checked edits, a new warning means drift appeared on the child only. A pending warning can bring the record back on every subsequent edit to the path."
    )
    b.para(
        "A near hit includes a copy count change or an edit within three lines of the unique earlier text. Among accepted records, 32 such prompts found the same four amendments as the 15 new alerts. Including refused links adds a fifth amendment on both simple text checks."
    )
    b.para(
        "Two amendments needed a second look. Before Helm removed the interface we had seen the warning once. Before the wheel exception we had seen it 14 times. Repeating every fifth file edit missed both events."
    )
    b.note(
        "The search kept literal paths, including deletions. Removing the busiest path, with 911 edits, leaves both m3m counts unchanged. A parser failure during assessment revealed at least one alert for the SUSHI default. Removing that case leaves 3 of 6 firm events on new alerts and 5 of 6 on all alerts."
    )


def writes(b):
    b.page("renew-writes", "Appendix   /   Keeping advice current", "What a reviewer had to decide")
    b.lead(
        "On 46 of 66 displays we left the warning open. Sometimes the implementation had departed from a good rule. Sometimes we could no longer find evidence strong enough to keep asserting it."
    )
    b.para(
        "We followed the original file until the first firm amendment or the last version. At a change of policy we retired the record. Otherwise we looked for the same evidence, the direct implementation or a usage example, in that order. We required unique text and broke ties by position. We left unresolved cases open."
    )
    s = data("renew-results")
    assert s["writes"] == 32 and s["counts"] == {
        "confirm": 2,
        "replace": 12,
        "retire": 6,
        "open": 46,
    }
    assert s["remaining"] == [183, 1242, 1655, 1856]
    cells = []
    for k, title in [
        (1580, "Sanctuary function name"),
        (1655, "Fedora metadata"),
        (183, "xarray option"),
        (465, "Helm interface"),
        (773, "Wheel exclusions"),
    ]:
        z = s["by_record"][str(k)]
        cells.append([title, z["old"], z["shown"], z["writes"], z["new"]])
    other = [
        sum(v[m] for k, v in s["by_record"].items() if int(k) not in (1580, 1655, 183, 465, 773))
        for m in ["old", "shown", "writes", "new"]
    ]
    cells.append(["All others", *other])
    b.grid(
        ["Decision", "Fixed", "Maintained", "Writes", "New alerts"],
        cells,
        [191, 64, 87, 63, 77],
        dy=19,
    )
    b.caption(
        "Old and new displays on the same edits.",
        "Fixed leaves every record alone. Maintained allows two confirmations, 12 replacements followed by confirmation and six retirements. New alerts include nine after earlier maintenance. Four records still awaited a decision at the end.",
    )
    b.para(
        f"A type change left the {report(1580, 'Sanctuary name')} intact. One confirmation sufficed. The {later(465, 3275, 'Helm wording change')} required a replacement and confirmation. The {later(465, 3310, 'interface removal')} 42 days later then raised a new alert. In the wheel case, showing only new alerts after maintenance would still have missed the exemption."
    )
    b.para(
        f"At xarray, {report(183, 'the option')} still existed at the tip, which our first reading counted as support. A {later(183, 4860, 'closer reading')} showed that rank now checked installation alone. Whether the original reason to keep the switch still held was uncertain. The maintenance ledger keeps that concern open."
    )
    b.note(
        "These choices were recorded after reading the histories and before replaying the writes. We checked the state and reason after each change. A reviewer starting from scratch might make different choices. We priced neither the search for a new location nor the drafting of successor advice."
    )


def words(b):
    b.page("renew-words", "Appendix   /   Keeping advice current", "Which warnings merit a repeat?")
    b.lead(
        "A simple filter appeared to save most of the repeated reading. The same words had helped us find the events we were trying to predict. This made the result especially vulnerable to selection."
    )
    d = data("renew-screens")
    cells = []
    for k, label in [
        ("fresh", "First warning only"),
        ("edits5", "Every fifth later edit"),
        ("days30", "After 30 days"),
        ("days90", "After 90 days"),
        ("repeat_terms", "Match a search term"),
        ("repeat_words", "Match the written record"),
        ("drift", "Every later edit"),
        ("terms", "Terms at any edit"),
        ("words", "Record words at any edit"),
    ]:
        w = d[k]
        cells.append([label, w["displays"], w["returns"], len(w["amends"]), len(w["violates"])])
    assert sum(bool(r["kind"]) for r in rows("renew-actions")) == 52
    b.grid(
        ["When to review", "Reviews", "Returns / 52", "Advice / 7", "Code / 3"],
        cells,
        [190, 68, 81, 77, 66],
        highlight=(4, 5),
        dy=19,
    )
    b.caption(
        "Fixed stores through first amendment.",
        "The first seven rules always include a new warning. The last two can show the record even if it failed to register. Terms come from the earlier search. Words are identifiers of at least five ASCII characters from the written statement. Match either as a case-insensitive substring of an added or removed line.",
    )
    b.para(
        "We used integration dates for the time filters. The next visit after an interval shows the record again if the alert is still active. No interval ensured that both late changes would reach the reviewer. A match on the words in the record reached six amendments in 160 reviews."
    )
    b.head("Why the extra file checks matter")
    b.para(
        f"The {report(1446, 'permission error policy')} required trying another executable. A {later(1446, 605, 'CMake change')} used the result of an operation that could fail before assignment. The linked line was in the parallel Ninja handler. No alert fired at this event. A record-wide word match on the file would have asked for review."
    )
    b.note(
        "We found the implementation errors incidentally. They include two in the Fedora history. The denominator of three gives no estimate of defect detection. Even the wider file filter can miss relevant changes on other paths."
    )


def transfer(b):
    b.page(
        "renew-calendar", "Appendix   /   Keeping advice current", "A second test of word matching"
    )
    b.lead(
        "Away from the 17 projects used to study individual decisions, Git recovered 40 earlier choices requiring revision. Filtering repeated warnings by the original commit subject recovered 24 for the same number of reviews."
    )
    b.para(
        "We returned to the 952-job calendar in Appendix I. Of its 48 projects, 36 were outside the overlap and 33 supplied pairs. This time the records were pointers. We tried words from the earlier subject or the linked code in place of a written rule. A match could bring back a pending warning. Every new warning still appeared."
    )
    d = data("repeat-results")
    cells = []
    for k, title in (
        ("new", "New warnings"),
        ("alert_subject", "Repeat on subject"),
        ("recent_subject", "Same count, most recent"),
        ("alert_code", "Repeat on code"),
        ("raised", "All warnings"),
        ("git3", "Git, three lines"),
        ("git10", "Git, ten lines"),
        ("union_subject", "Git ten + subject"),
        ("union_code", "Git ten + code"),
    ):
        z = d["separate"][k]
        a = d["all"][k]
        cells.append([title, z["records"], z["original"], z["stable"], a["records"], a["original"]])
    b.grid(
        ["Review list", "Outside", "Of 46", "Of 42", "All", "Of 64"],
        cells,
        [181, 69, 53, 53, 70, 56],
        dy=19,
        highlight=(1, 6),
    )
    b.caption(
        "Reviews and underlying revisions.",
        "Outside and All are volumes. The 42 are outside cases rated the same way twice. The recency row uses the same count per job as the subject filter. Sampling uniformly at that volume would recover 20.6 of 46 in expectation. Both combined lists keep Git results too.",
    )
    b.para(
        "Words from code were more useful but expensive. On the outside projects, combining them with ten lines of Git context recovered all 46 at a cost of 608 additional reviews over Git. That is about 101 more reviews per additional relationship. We cannot infer their value from the count."
    )
    b.para(
        "Under the expanded reading of 2,118 pairs, the outside set has 48 revisions. The subject filter reaches 24, Git with ten lines reaches 41 and adding code matches reaches 47. One case remains outside the shared paths."
    )
    b.note(
        "The expanded reading raises the full count from 64 to 66. We knew the earlier results before specifying these policies. Pairs without an assessment remain unknown. See repeat-words.md and repeat-omit.csv for definitions and project omissions."
    )
