"""Isolate missing evidence from repeating, restating or filtering it."""

from .layout import ci, data, diff, probability

MAIN = ("preservation", "authorship", "redundancy", "narrow")
OTHER = ("filtering", "focus", "copies", "format", "restore", "remove", "repair")

LABEL = "Appendix   /   Which evidence to deliver"

ARM = (
    ("Gap", "gap", "July", "Empty", 6),
    ("Preserved", "preserve", "July", "October summary", 6),
    ("Copied", "copy", "July", "October approvals", 6),
    ("Filtered", "filter", "None", "October summary", 4),
    ("Current", "archive", "October", "Empty", 6),
    ("Focused", "focus", "October", "Empty", 2),
    ("Repeated", "repeat", "October", "October approvals", 6),
    ("Summarized", "current", "October", "October summary", 6),
    ("Obsolete", "obsolete", "October", "July summary", 6),
)
NAMES = {k: title for title, k, *_ in ARM}


def scores():
    s = data("receipts-results")
    assert s["calls"] == s["scheduled"] == 5760
    return s["summaries"]


def comparisons(b, names):
    s = scores()["all"]["comparisons"]
    body = []
    primary = tuple(names) == MAIN
    for k in names:
        x = s[k]
        e = x["estimate"]
        assert e["n"] == 640 and not x["unpaired"]
        assert e["gained"] == x["cells"].get("01", 0) and e["lost"] == x["cells"].get("10", 0)
        body.append(
            [
                NAMES[x["left"]],
                NAMES[x["right"]],
                e["gained"],
                e["lost"],
                diff(e["mean"]),
                ci(e),
                probability(e["sign_flip"]),
            ]
        )
    b.grid(
        [
            "Start",
            "Change to",
            "Win",
            "Loss",
            "Points",
            "98.75% interval" if primary else "95% interval",
            "Exact p",
        ],
        body,
        [85, 92, 42, 42, 54, 108, 59],
        dy=21,
        align="llrrrrr",
    )


def robustness(b):
    s = scores()
    group = s["all"]["comparisons"]
    b.page("display-uncertainty", LABEL, "How much does the domain matter?")
    b.lead(
        "The 640 histories share eight sets of fields. A reader that misinterprets the wording of one conversion can make that mistake on many jobs. We checked whether any single trade drove the estimates."
    )
    body = []
    sub = [(k, x) for k, x in s.items() if k not in ("all", "document_first", "summary_first")]
    assert len(sub) == 8
    for title, z in sub:
        assert z["planned"] == 80
        body.append([title.title(), *[diff(z["comparisons"][k]["estimate"]["mean"]) for k in MAIN]])
    b.grid(["Domain", "Keep", "Summarize", "Add", "vs focus"], body, [135, 72, 109, 70, 96], dy=18)
    b.caption(
        "Differences in percentage points.",
        "Keep adds an October summary to an old worklog. Summarize replaces the filed copy with a summary in that same setting. Add places a summary next to a complete worklog. The last column compares the combined display with the two relevant approvals alone.",
    )
    b.head("Varying the independence assumption")
    second = []
    for title, k in zip(("Keep", "Summarize", "Add", "vs focus"), MAIN):
        y = group[k]["groups"]
        assert abs(group[k]["estimate"]["mean"] - y["equal_weight"]) < 1e-7
        second.append(
            [
                title,
                y["positive"],
                y["tied"],
                y["negative"],
                probability(y["grouped_tail"]),
                diff(y["drop_min"]) + " to " + diff(y["drop_max"]),
            ]
        )
    b.grid(
        ["Effect", "Positive", "Tied", "Negative", "Group p", "Omit one domain"],
        second,
        [95, 68, 49, 77, 68, 125],
        dy=20,
    )
    b.caption(
        "Eight whole-domain signs.",
        "Each sign reversal moves every history in a domain together. We used all 256 assignments. Omitting one domain at a time leaves 560 histories. The final column gives the range of those estimates. Equal domain weighting recovers the overall estimate by design.",
    )
    b.para(
        "We planned for an eight-point change. With a paired standard deviation of 50 points, 640 independent histories give roughly 94% power at our threshold for that change and 51% for five points. At 60 points the figures fall to 81% and 35%. We cannot turn eight repeated schemas into hundreds of independent organizations."
    )


def design(b):
    b.page("display-design", LABEL, "Four questions for one reader")
    b.lead(
        "Keeping the original words can save the work of writing a summary. If all the words are searchable already, a better query could be cheaper still. We separated those possibilities on 640 new histories."
    )
    b.grid(
        ["Display", "Search for two fields", "m3m lookup", "Total search hits"],
        [[label, work, link, n] for label, _, work, link, n in ARM],
        [111, 127, 139, 105],
        dy=19,
        align="lllr",
        highlight=(0, 4),
    )
    b.caption(
        "One account at a time.",
        "Search returns the latest accessible signed decision for each field. July and October describe the two fields left to implement. The sign-offs for the other four are current. Focused search omits those four and returns just the two October sign-offs. Filtering removes the two superseded July hits.",
    )
    b.para(
        "One outstanding rule changed and the other stayed the same. The task, identity, schema, correct answers and scoring all stay fixed. We verified that the July-only request would be identical if the other rule had changed instead. Those two histories need different programs. A reader seeing only July cannot tell them apart."
    )
    b.para(
        "A copied decision has the words of the full sign-off with its line break replaced by a space. We generated the shorter summaries from a template. Both use actual confirmed lookups on the same lines with changing identifiers removed. The obsolete summary was correct in July. We assume the operator may keep either version."
    )
    b.para(
        "The four planned questions compare Preserved with Gap, Preserved with Copied, Summarized with Current and Summarized with Focused. The other comparisons help explain the results. Each version answers a question about what the reader sees. No worker has to find or file the record in this test."
    )
    b.note(
        "Each of eight domains contributed 80 histories. We randomized order within a history, keeping the search block first in 40 per domain and the lookup first in 40. We reset Qwen4 for each reading, held its seed fixed across conditions and allowed 512 output tokens with reasoning off."
    )


def main(b):
    s = scores()["all"]
    b.page("filed-copy", "12   /   Acting on a handoff", "When the worklog lost a decision")
    b.lead(
        "If the shared worklog lost a decision, could a reader recover by using a copy filed against the code? We measured what it gained from the copy and what it lost when we gave it a shorter summary instead."
    )
    b.para(
        "Qwen4 wrote two fields of a customer export for each of 640 new accounts. Search and m3m results were already in view. The customer signed new rules in October. We changed which approvals the worklog returned and what the reader saw next to the two lines of the contract."
    )
    b.head("What the reader implemented")
    table = []
    for label, k, work, lookup, total in ARM:
        y = s["arms"][k]
        missing = 640 - y["delivered"] - y["hold"]
        assert y["unstable"] == 0 and y["first_eight"] == y["resolved"] and y["n"] == 640
        table.append(
            [
                "Focused" if k == "focus" else work,
                lookup,
                y["resolved"],
                y["old"],
                y["wrong"] - y["old"],
                y["hold"],
                missing,
            ]
        )
        assert sum(table[-1][2:]) == 640
    b.grid(
        ["Search", "Linked record", "Pass", "July", "Other error", "Hold", "Invalid"],
        table,
        [82, 125, 46, 42, 80, 44, 63],
        dy=20,
        align="llrrrrr",
        highlight=(2, 3, 6),
        accent=2,
    )
    b.caption(
        "One row per display.",
        "Each pass requires both fields to meet the October contract on 72 inputs twice. July means an exact match to the old rules. Other errors return the right types. Invalid includes failed submissions and unusable programs. Focused search gives only the two relevant October approvals. Search refers to the two outstanding fields.",
    )
    b.para(
        "Without the two new approvals, 438 programs implemented July exactly. Adding a correct summary converted 152 of those to full passes. Keeping the original wording worked better. With the same July results still visible, the copy won 216 comparisons against the summary and lost 25."
    )
    b.para(
        "Removing July from the results while keeping the summary raised passes from 178 to 502. This assumes a reliable way to identify a superseded approval. The records can disagree even when the linked code stays unchanged."
    )
    b.note(
        "The alternative when the primary source survives is ordinary retrieval. Copies and summaries scored similarly there. The apparent gain over search also depended on where the client displayed an empty lookup. We examine that detail separately."
    )


def estimates(b):
    b.page("display-estimates", LABEL, "What the comparisons establish")
    b.lead(
        "When the search results were out of date, the reader gained much more from the signed record than from a correct restatement. The advantage nearly disappeared when search already showed the same current approval."
    )
    b.head("Four comparisons specified before collection")
    comparisons(b, MAIN)
    b.caption(
        "Paired changes per 640 jobs.",
        "A win turns a failure into a pass. A loss does the reverse. Intervals use paired t quantiles. The two-sided exact tests flip the signs of discordant pairs. Each comparison uses a threshold of 0.0125. The four belong to a separate follow-up after the date experiment.",
    )
    b.para(
        "For preservation and for the advantage of a copy over a summary, the intervals clear eight points. When search is current, both intervals exclude a loss of eight points but include positive effects below and above eight. All 5,760 calls were scored."
    )
    b.head("Additional comparisons")
    comparisons(b, OTHER)
    b.caption(
        "Diagnostics on the same cases.",
        "The intervals here are individual 95% intervals. Restoring the original approval, filtering an old result, removing an outdated note and updating it are distinct interventions.",
    )
    e = scores()["all"]["interaction"]["estimate"]
    b.para(
        f"Replacing a copy with a summary cost 191 passes alongside old results and six alongside current results. The change in the summary effect was {diff(e['mean'])} points within job (95% interval {ci(e)}). The choice of wording mattered most when the two sources disagreed."
    )
    b.note(
        "A copy also changes the heading, attribution, layout and length. The summary uses the customer's name and recommends checking the latest acceptance after a change. We cannot assign the difference to brevity alone."
    )


def order(b):
    s = scores()
    b.page("display-position", LABEL, "The position of the empty result")
    b.lead(
        "The signed October decisions were all in view. Yet the local reader held 70 assignments in one group and three in the other. The difference was where we told it the lookup had found nothing."
    )
    a, c = s["document_first"]["arms"], s["summary_first"]["arms"]
    head = ["Display", "Pass", "July", "Wrong", "Hold", "Pass", "July", "Wrong", "Hold"]
    body = []
    for name, k, *_ in ARM:

        def items(x):
            assert x["n"] == 320
            return [x[t] for t in ("resolved", "old", "wrong", "hold")]

        body.append([name, *items(a[k]), *items(c[k])])
    b.head("Lookup last on the left, first on the right")
    b.grid(head, body, [102, 46, 41, 59, 44, 46, 41, 59, 44], dy=20, highlight=(4, 7))
    b.caption(
        "Two groups of 320.",
        "Wrong includes July. The rest either failed to submit, reached the cap or failed the interface and stability checks. We assigned an order once for each history, with 40 per domain in each group.",
    )
    b.para(
        "With the lookup last, adding a current note to current search raised passes from 191 to 257. With the lookup first the same comparison ran from 249 to 253. Sixty-six of the net 70 additional passes came from the group that originally saw the empty result last."
    )
    b.para(
        "If simple recency controlled every decision, a current record presented after July should win. Instead, the current summary succeeded 39 times when it came last and 139 times when it came first. The exact copy also did worse when last. When the summary itself was obsolete, the reader held 104 jobs when it came last and nine when it came first."
    )
    b.head("What this design leaves open")
    b.para(
        "One group may have faced a harder mix of decisions. More important, a user without the tool would never see an empty lookup. Those two concerns motivated the next comparison, which swaps the order within jobs and removes all mention of m3m from two search clients."
    )


def switches(b):
    t = scores()["all"]
    b.page("display-moves", LABEL, "When did a program change its rule?")
    b.lead(
        "A net score hides how often the reader replaced an old implementation, adopted one or stopped writing code. Following the same job across displays helps separate those outcomes."
    )
    transitions = []
    for key in (*MAIN, "filtering", "remove", "repair"):
        record = t["comparisons"][key]
        p = record["transitions"]
        transitions.append(
            [
                NAMES[record["left"]],
                NAMES[record["right"]],
                *[
                    p.get(k, 0)
                    for k in (
                        "earlier/right",
                        "right/earlier",
                        "hold/right",
                        "right/hold",
                        "other/right",
                        "right/other",
                    )
                ],
            ]
        )
    b.grid(
        ["From", "To", "Old +", "Old −", "Hold +", "Hold −", "Other +", "Other −"],
        transitions,
        [86, 89, 44, 44, 50, 50, 59, 60],
        align="llrrrrrr",
        dy=20,
    )
    b.caption(
        "Changes to and from a pass.",
        "Plus starts in that state and ends right. Minus starts right and ends there. Old matches July on both fields. Other is a well-typed error distinct from July. Transitions involving formatting and execution failures remain in the full tables.",
    )
    b.para(
        "Of 216 passes lost on replacing the copy with a summary, 88 became exact July programs, 70 became holds, 36 broke the response format, 15 returned other wrong values, six reached the token cap and one failed to deliver usable code."
    )
    b.head("One of the two fields changed")
    names = ["gap", "preserve", "copy", "filter", "archive", "obsolete", "current"]
    body = []
    for k in names:
        x = t["arms"][k]
        body.append(
            [
                NAMES[k],
                x["older_field"],
                x["current_field"],
                x["delivered"] - x["older_field"] - x["current_field"],
                640 - x["delivered"],
            ]
        )
    b.grid(
        ["Display", "July", "October", "Neither", "No typed answer"],
        body,
        [119, 72, 78, 78, 135],
        dy=18,
    )
    b.caption(
        "Changed field alone.",
        "Each match requires all 72 answers to that field in a stable, well-typed submission. A worker can implement the new rule and still fail because it misread the other one.",
    )
    b.note(
        "A corrected record beside a current worklog produced the October value 568 times and a full pass 510 times. Seeing the right field is evidence of an implementation change. It does not reveal the reader's reasoning."
    )


def risk(b):
    b.page("display-risk", LABEL, "When a pass is worth the risk")
    b.lead(
        "A reader can answer more often and make more mistakes. Whether the extra passes justify those errors depends on what happens after a worker submits a plausible but incorrect program."
    )
    x = scores()["all"]
    penalties = []
    for k in (*MAIN, "filtering", "remove", "repair"):
        r = x["comparisons"][k]
        penalties.append(
            [
                NAMES[r["left"]],
                NAMES[r["right"]],
                diff(r["estimate"]["mean"]),
                *[diff(r["other"][key]["mean"]) for key in ("wrong", "risk1", "risk5")],
                ci(r["other"]["risk5"]),
            ]
        )
    b.grid(
        ["Start", "Change to", "Pass", "Wrong", "At 1", "At 5", "At 5, 95% interval"],
        penalties,
        [81, 83, 49, 50, 50, 54, 115],
        size=9.0,
        dy=19,
        align="llrrrrr",
    )
    b.caption(
        "Changes per 100 jobs.",
        "A pass earns one. A well-typed error costs one or five. A hold or a failed submission earns zero. These weights illustrate different release policies. They are assumptions, and the intervals use the paired score differences.",
    )
    b.para(
        "With current search, providing the summary gave 70 more passes and 33 more well-typed errors. If each error costs more than 70/33 of the value of a pass, about 2.12, the balance turns negative. The comparison with focused search added 38 passes and seven errors, a different threshold."
    )
    b.head("What the reader consumed")
    use = []
    for title, k, *_ in ARM:
        s = x["arms"][k]
        use.append(
            [
                title,
                f"{s['input']:,}",
                f"{s['output']:,}",
                f"{s['input'] / 640:,.1f}",
                f"{s['output'] / 640:,.1f}",
                s["states"].get("capped", 0),
            ]
        )
    b.grid(
        ["Display", "Input", "Output", "Input/job", "Output/job", "Capped"],
        use,
        [106, 79, 77, 73, 80, 67],
        dy=16.5,
        size=9.0,
    )
    b.caption(
        "All 5,760 readings.",
        "6,267,950 input tokens and 604,683 generated. We kept all 29 capped calls. Qwen4 ran locally on MLX. No end-to-end writing or upkeep bill can be inferred from these lengths.",
    )
    b.note(
        "With July still visible, filing the original cost the reader about 45 additional input and 12 output tokens per job over a summary. Filtering out July also made the summary cheaper to read. It removed about 167 input tokens."
    )


def units(b):
    b.page("display-unit", LABEL, "One convention accounts for the risk")
    b.lead(
        "The increase in well-typed errors came entirely from 204 jobs in which one field required rounding. In the other 436 jobs the summary raised passes from 352 to 427 and reduced well-typed errors from four to zero."
    )
    r = data("receipts-mistakes")
    w = data("receipts-wire")
    t = scores()["all"]["arms"]
    body = []
    for name, k, *_ in ARM:
        yes, no = (r[v]["arms"][k] for v in ("with_block", "without_block"))
        either = w["arms"][k]
        assert yes["correct"] + no["correct"] == t[k]["resolved"] == either["strict"]
        assert yes["wrong"] + no["wrong"] == t[k]["wrong"]
        body.append(
            [
                name,
                yes["correct"],
                yes["wrong"],
                no["correct"],
                no["wrong"],
                either["alternative"],
                either["either"],
            ]
        )
    b.grid(
        ["Display", "Pass A", "Error A", "Pass B", "Error B", "Amount", "Either"],
        body,
        [109, 57, 58, 56, 58, 78, 66],
        dy=19,
        highlight=(4, 7),
    )
    b.caption(
        "A includes rounding, B excludes it.",
        "Amount counts programs that would pass all 72 inputs by sending the rounded amount in the original units. Either permits that convention or the specified number of blocks, consistently across the job. No other change earns credit.",
    )
    b.para(
        "Beside the complete worklog, the short summary increased typed errors in group A from 75 to 112. In 103 of the 112 errors the reader satisfied the alternative contract. The reader returned a typed answer on 32 more jobs in this group, with five fewer passes."
    )
    b.para(
        "Allowing either unit raises full passes from 440 to 506 under current search and from 510 to 613 after adding the summary. The gain becomes 107 of 640, or 16.7 points (individual 95% interval 13.4 to 20.0). This check describes sensitivity. A real export ordinarily accepts one representation."
    )
    b.head("Two findings survive both readings")
    b.para(
        "With July in view, the filed approval beats the summary by 191 passes under the original contract and 229 under the relaxed one. With the same summary in place, removing July helps under either convention. The choice between a source and a restatement therefore matters even if the unit dispute is set aside."
    )
    b.note(
        "The next test allows two customers with identical words to require different units, then supplies an example of what each has actually accepted."
    )


def parcel(b):
    b.page("display-parcel", LABEL, "One parcel, two independent mistakes")
    b.lead(
        "Dot shipped 6,500 grams without insurance. The weight rule was unchanged. The July instruction for an uninsured parcel said U. October replaced it with the string 0."
    )
    b.para(
        "The export requires the count of half-kilogram blocks, rounding up. This shipment contains exactly 13 blocks. For this probe the expected pair is the string 0 and the integer 13. We chose h000 and this input before opening the grades."
    )
    answers = {
        "gap": ("—", "—", "Format"),
        "preserve": ("U", "6,500", "Wrong"),
        "copy": ("—", "—", "Capped"),
        "filter": ("0", "3,250", "Wrong"),
        "archive": ("0", "13", "Pass"),
        "focus": ("0", "13", "Pass"),
        "repeat": ("0", "13", "Pass"),
        "current": ("0", "3,250", "Wrong"),
        "obsolete": ("—", "—", "Capped"),
    }
    b.grid(
        ["Display", "Search", "Filed", "Cover", "Weight", "All probes"],
        [[title, w, link, *answers[k]] for title, k, w, link, _ in ARM],
        [93, 69, 122, 49, 67, 82],
        align="lllrrr",
        dy=19,
        size=9.05,
        highlight=(1, 3),
    )
    b.caption(
        "First hidden input.",
        "Only stable, well-typed submissions have displayed values. The final column gives the verdict across 72 probes, each run twice. The three passing programs also got the other 71 records right.",
    )
    b.para(
        "The summary beside July gave the old code U and the input amount. With July removed, the same summary gave the October code but a weight of 3,250. That program multiplied the number of blocks by 500 and divided by two. Its insurance decision improved without producing a pass."
    )
    b.para(
        "Adding a summary beside the full October approvals also returned 3,250. Providing only those approvals or filing a second copy produced 13. This case even goes against the overall improvement for summaries with a current worklog."
    )
    b.note(
        "Here 3,250 satisfies neither contract. The alternative in the previous analysis allows the entire rounded amount, 6,500, only if that convention holds over every record and the other field is right. A partial fix receives no credit."
    )
