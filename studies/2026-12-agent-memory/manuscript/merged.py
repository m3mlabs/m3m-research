"""Separate a shared file handoff from adding the resulting store."""

from .assignment import tail
from .layout import ci, data, diff

GROUPS = (
    ("All writers", "all"),
    ("Left files", "present"),
    ("Left no files", "absent"),
    ("Capture", "capture"),
    ("Upkeep", "upkeep"),
)


def shared(b):
    r = data("merge-results")
    p = r["all"]
    assert r["missing"] == 0 and r["sessions"] == 128
    assert [r[k]["n"] for _, k in GROUPS] == [64, 49, 15, 32, 32]
    assert abs(p["mean"] - r["range"][0]) < 1e-8 and r["range"][0] == r["range"][1]
    b.page("files-together", "12   /   Assignment", "When the documentation travels too")
    b.lead(
        "If an agent writes down a decision in a file, a colleague can search for it. Once the file reaches the next shift, how much does handing over the same writer’s m3m store add?"
    )
    b.para(
        "We used the instruction that made the writer responsible for the handoff and left the medium open. We had seen the writers’ choices when we added this experiment. All 64 histories qualified. We froze the files, our assessments and the experimental order before running either Opus reader in Claude Code."
    )
    b.head("One writer and two copies of the same checkout")
    b.para(
        "Both readers received the archive and any new files under docs or worklog at their original paths. The December task and initial search results stayed the same. Neither mentioned the documents. One reader also inherited the writer’s actual store, including mistakes. We drew both responses even when the writer had left nothing new."
    )
    table = []
    for title, group in GROUPS:
        x = r[group]
        table.append(
            [
                title,
                x["n"],
                x["scores"]["files"]["passed"],
                x["scores"]["both"]["passed"],
                x["wins"],
                x["losses"],
                diff(x["mean"]),
            ]
        )
    b.grid(
        ["Assignment", "Jobs", "Files", "+ Store", "Gains", "Losses", "Gap, pp"],
        table,
        [108, 48, 59, 72, 59, 63, 73],
        dy=22,
        highlight=(0,),
    )
    b.caption(
        "Complete releases with all six decisions correct.",
        "Files keeps the four background records. The next column replaces that store with the writer’s. The first two subgroups split on the presence of a handoff file. The last two split the same 64 jobs by whether the writer started with obsolete rules.",
    )
    b.head("How much did the extra channel buy?")
    b.para(
        f"Adding the store raised completion by {diff(p['mean']).lstrip('+')} points (95% interval {ci(p)}). All ten gains came where the writer left no file. In all 49 other histories the writer’s documents contained both expiring rules and both readers passed. At that ceiling the experiment could show harm but had no room to demonstrate a gain."
    )
    b.note(
        "The writer had m3m throughout. This comparison measures the contribution of copying that store to the next session. Workers chose whether to save files, so differences between those two groups can reflect the writers and their assignments. Both readers failed on five jobs."
    )


def receipt(b):
    r = data("merge-results")
    p = r["all"]
    b.page("merging", "Appendix   /   Copying a handoff", "Which channel reached the reader?")
    b.lead(
        "We matched the worker’s documents to actual search and read returns. Having an explanation in the checkout leaves open whether the reader would ever encounter it."
    )
    table = []
    for label, group in GROUPS[1:3]:
        for arm in ("files", "both"):
            x = r[group]["scores"][arm]["expired"]
            table.append(
                [
                    label,
                    "Yes" if arm == "both" else "No",
                    x["n"],
                    x["approval"],
                    x["document"],
                    x["memory"],
                    x["old_return"],
                    x["correct"],
                ]
            )
    b.grid(
        ["Writer", "Store", "Rules", "ID", "File", "Link", "Old", "Right"],
        table,
        [102, 51, 52, 55, 55, 55, 55, 57],
        dy=21,
        highlight=(1, 3),
    )
    b.caption(
        "Two expired rules per assignment.",
        "ID means a current approval number appeared before the first edit attempt or stop. File requires the full text of a rated document with that rule, allowing for line numbers. Link means a current m3m statement appeared. Old marks returned superseded advice. These routes overlap. Right counts correct implementation.",
    )
    values = []
    for label, name in [
        ("Full document only", "document_only"),
        ("Current link only", "memory_only"),
        ("Both indicators", "both"),
        ("Neither indicator", "neither"),
    ]:
        row = [label]
        for group in ("all", "present", "absent"):
            x = r[group]["scores"]["both"]["expired"][name]
            row.append(f"{x['correct']} / {x['n']}" if x["n"] else "–")
        values.append(row)
    b.grid(
        ["Store inherited", "All", "Files present", "Files absent"],
        values,
        [171, 93, 108, 110],
        dy=19,
    )
    b.caption(
        "Correct over total in each group.",
        "A reader can learn from part of a file or miss a statement in a long return. The groups here depend on the reader’s actions and cannot isolate the effect of seeing a statement.",
    )
    b.head("Dependence on the mix of histories")
    b.para(
        f"The paired sign test gave a two-sided probability {tail(p['exact_sign'])}. Equal weight per domain gave {diff(p['equal_domain'])} points. Dropping a domain at a time gave {diff(min(p['omit'].values()))} to {diff(max(p['omit'].values()))}. Each copy used a fresh client process."
    )
    b.head("Additional work at release")
    cost = p["costs"]["reference"]
    raw = p["costs"]["raw"]
    b.para(
        f"The store changed reader use by {cost['mean']:+,.0f} input equivalents per job (95% interval {cost['lower']:+,.0f} to {cost['upper']:+,.0f}). Counting each token once gave {raw['mean']:+,.0f}. Both copies shared the same writer. These estimates omit the costs of merging and of later maintenance."
    )
    b.para(
        f"Under the reference weights, a session without the writer’s store averaged {p['scores']['files']['costs']['reference']:,.0f} input equivalents. The change with the store was {r['present']['costs']['reference']['mean']:+,.0f} on jobs with documents and {r['absent']['costs']['reference']['mean']:+,.0f} on jobs without them."
    )
    b.note(
        "The merge plan and file ratings precede the readers. The merge-fields table records the indicators, delivery order, routes and decision accuracy for every reader and rule."
    )


def absent(b):
    result = data("merge-paths")
    groups = result["counts"]
    assert [
        groups[k]
        for k in ("completed", "both_named_held", "no_marker_in_reply", "incomplete_store")
    ] == [10, 3, 1, 1]
    b.page("handoff-gaps", "Appendix   /   Copying a handoff", "Fifteen writers left no file")
    b.lead(
        "A second worker looking up the inherited record on a clean checkout could recover 29 of the 30 expired instructions. In live sessions that information passed through several more gates."
    )
    table = []
    for code, title in [
        ("completed", "Completed"),
        ("both_named_held", "Cited both, held"),
        ("no_marker_in_reply", "No citation, held"),
        ("incomplete_store", "One obsolete, held"),
    ]:
        cases = [x for x in result["absent"] if x["outcome"] == code]
        table.append(
            [
                title,
                len(cases),
                2 * len(cases),
                *[
                    sum(x[k] for x in cases)
                    for k in (
                        "recoverable",
                        "full_return",
                        "ids_in_returns",
                        "ids_in_program",
                        "ids_in_reply",
                    )
                ],
            ]
        )
    b.grid(
        ["Reader result", "Jobs", "Rules", "Probe", "Full", "ID", "Code", "Reply"],
        table,
        [124, 42, 54, 55, 47, 45, 56, 59],
        dy=21,
        highlight=(0,),
    )
    b.caption(
        "October decisions after copying the store.",
        "Probe requires correct, unopposed guidance on lookup. Full counts whole current records before editing. ID checks for the approval number in recorded results. Code and Reply check for that number in the submitted source and final message. Each job contributes two decisions.",
    )
    b.head("Three different obstacles")
    b.para(
        "Jasper (r131) still had a July rule for the lead trade. Ealing (r041) had both rules on lookup, yet we traced neither complete statement nor approval number in the reader’s returns. In three other jobs the reader reported both approvals but withheld the export. At Yarrow (r084) the code comments even specified both correct mappings. The worker wanted confirmation before sending them."
    )
    b.para(
        "In the ten gains, all 20 October numbers appeared in code and in the final answer. Eighteen appeared in a manual m3m return before the first edit and then in a worker request. The other two were absent from that part of the log. Logging limits make this an incomplete account of the worker’s information."
    )
    b.para(
        "Across all 64 jobs the files condition yielded 98 current numbers in code and the combined condition 120. The corresponding counts for July were zero and three. A program can cite an old rule to explain its replacement. Neither condition implemented a recognizable superseded choice."
    )
    b.head("Where a wrong answer could ship")
    b.para(
        "In these 15 jobs the original tests accepted six incorrect programs without the writer’s store. The other nine stopped. With the store the tests accepted the ten correct programs and stopped the other five. Restoring and running those tests twice gave identical verdicts. This check followed scoring."
    )
    b.note(
        "All 128 replies flagged an assumption or requested confirmation. Six without the store and 21 with it asked directly. A warning about one choice does not cover every error. The release request itself asked workers to report unresolved assumptions."
    )


def chronology(b):
    audit = data("merge-paths")
    assert len(audit["dated"]) == 43 and len(audit["mentioned"]) == 7
    b.page("handoff-dates", "Appendix   /   Copying a handoff", "Dating the handoff")
    b.lead(
        "A worker can notice an impossible date. We used December 2 for the synthetic merge commit. In 43 of 49 histories with a handoff file, the writer dated a document December 23. Those dates were visible in both copies."
    )
    b.para(
        "Eight replies across seven histories drew attention to the timing. Six were in the files condition and two in the combined condition. One worker explicitly questioned the reliability of the rules. All eight still implemented them correctly. We discovered this by reading the answers and checked the dates against the stored documents."
    )
    b.head("A separate checkout problem")
    b.para(
        "At Pearl (r033), the combined reader listed the batch module on the first call, read the document on the second and looked up its notes on the fourth. On call six Git showed missing files, including the document and module. Searching the committed tree returned the decisions again before the first edit on call 13. The adapter passed. Its snapshot lacked the batch module. The cause is unknown."
    )
    tab = []
    for key, title in [
        ("original", "All assigned"),
        ("fail_affected_arm", "Count Pearl as a loss"),
        ("exclude_incomplete_tree", "Omit Pearl"),
        ("exclude_observed_date", "Omit seven flagged jobs"),
        ("exclude_bad_commit", "Omit all 43 date conflicts"),
    ]:
        r = audit["sensitivities"][key]
        tab.append([title, r["n"], r["wins"], r["losses"], diff(r["net"] / r["n"])])
    b.grid(
        ["Treatment of the defects", "Jobs", "Gains", "Losses", "Gap, pp"],
        tab,
        [188, 64, 72, 73, 85],
        dy=20,
        highlight=(0,),
    )
    b.caption(
        "Files plus store, compared with files.",
        "Sensitivity checks after the main grade. All date conflicts occur in jobs with documents. Dropping those jobs changes the population. The resulting percentages are not estimates of the effect of fixing the date.",
    )
    b.head("What zero differences can establish")
    b.para(
        "The document subgroup had no discordant pairs in 49. Under independent draws with a common chance of disagreement, the one-sided 95% upper limit is 5.9%. A paired interval with a measured standard error of zero would give false precision. Six of eight domains improved overall and two tied."
    )
    b.note(
        "The date and snapshot checks are post hoc. The full inventory of 1,380 controlled sessions also flagged the earlier loss at r080. Neither case was retried. In tracing identifiers we corrected a parser error that hid numbers at the start of a line after JSON encoding. No test grade changed."
    )
