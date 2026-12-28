"""Identify the extra bit supplied by a prior acceptance record."""

from .layout import ci, data, diff, probability

LABEL = "Appendix   /   Reading an accepted example"
TITLES = {
    "plain": "No record",
    "zero": "Zero",
    "mem": "Linked",
    "index": "Indexed",
}
PAIRS = ("zero_mem", "plain_mem", "zero_plain", "plain_index", "index_mem")
ARMS = (
    ("No record", "plain", "None"),
    ("Zero", "zero", "Either"),
    ("Linked", "count", "Count"),
    ("Linked", "amount", "Amount"),
    ("Indexed", "index_count", "Count"),
    ("Indexed", "index_amount", "Amount"),
)


def scores():
    s = data("units-results")
    assert s["calls"] == s["scheduled"] == 1152
    assert s["summaries"]["all"]["planned"] == 192
    return s["summaries"]


def design(b):
    b.page("acceptance-design", LABEL, "What one example can settle")
    b.lead(
        "The contract says how to bill the work. It leaves out a detail of what to send. We built two versions of the same customer, each with a receiver that accepts one representation."
    )
    b.para(
        "Consider a workshop that rounds time down to the last quarter hour. The field is an integer billing quantity. A receiver could ask for three blocks or for 45 minutes. For a 47-minute job, both answers respect the written policy. Only one will work on a given installation."
    )
    b.head("What an earlier test can reveal")
    b.grid(
        ["Test input", "Count", "Amount", "What does this establish?"],
        [
            ["0 min", "0", "0", "A check took place. Both agree."],
            ["45 min", "3", "45", "The unit, with no rounding needed."],
            ["47 min", "3", "45", "The unit and a rounding decision."],
        ],
        [79, 64, 75, 264],
        align="lrrl",
        dy=21,
        highlight=(1,),
    )
    b.caption(
        "We showed the result for one receiver.",
        "The zero example was the control. The informative example used a whole number of blocks, absent from all grading inputs. It used three blocks on 188 histories and four on the other four. To handle a partial block the reader still needed the direction in the agreement.",
    )
    b.para(
        "Each of the 192 new histories had all six searchable approvals. We placed the acceptance sentence either at the matching line through a confirmed m3m lookup or directly under the worklog entry. In a pair of informative examples on the same route, only the accepted output changed. The reader had to implement a second field as well."
    )
    b.para(
        "Qwen4 answered six times per history with a fresh context, the same seed and a limit of 512 generated tokens. We shuffled the order of calls and placed the worklog first on 12 of the 24 histories per domain. We supplied the results of search and lookup directly. Each program had to pass all 72 inputs twice."
    )
    b.note(
        "The two versions without distinguishing evidence, one empty and one with zero, each give a single response that we grade against both receivers. A correct guess can earn half. We average within history before comparing displays. Equal weighting makes the ambiguity visible. Real customers may favor one convention."
    )


def contrasts(b):
    s = scores()["all"]["pairs"]
    body = []
    for pair in PAIRS:
        start, end = pair.split("_")
        d = s[pair]
        e = d["mean"]["estimate"]
        assert not d["mean"]["missing"] and e["n"] == 192
        assert (
            abs(e["mean"] - sum(d[k]["estimate"]["mean"] for k in ("count", "amount")) / 2) < 1e-6
        )
        body.append(
            [
                TITLES[start],
                TITLES[end],
                diff(d["count"]["estimate"]["mean"]),
                diff(d["amount"]["estimate"]["mean"]),
                diff(e["mean"]),
                ci(e),
                probability(e["sign_flip"]),
            ]
        )
    b.grid(
        ["Start", "Change to", "Count", "Amount", "Mean", "95% interval", "Exact p"],
        body,
        [77, 79, 52, 62, 51, 105, 56],
        align="llrrrrr",
        dy=21,
        highlight=(0,),
    )
    b.caption(
        "Changes in percentage points.",
        "The first row was the only primary comparison. We used a paired t interval and flipped the sign of each job’s change in half steps for the exact two-sided test. Every job was complete. The other intervals are descriptive.",
    )


def split(b):
    s = scores()
    body = []
    for key in [k for k in s if k not in ("all", "document_first", "summary_first")] + [
        "document_first",
        "summary_first",
    ]:
        d = s[key]
        tag = {"document_first": "Search first", "summary_first": "Lookup first"}.get(
            key, key.title()
        )
        values = d["pairs"]["zero_mem"]
        e = values["mean"]["estimate"]
        assert e["n"] == d["planned"]
        body.append(
            [
                tag,
                e["n"],
                diff(values["count"]["estimate"]["mean"]),
                diff(values["amount"]["estimate"]["mean"]),
                diff(e["mean"]),
                ci(e),
                diff(d["pairs"]["index_mem"]["mean"]["estimate"]["mean"]),
            ]
        )
    b.grid(
        ["Group", "N", "Count", "Amount", "Mean", "95% interval", "vs index"],
        body,
        [99, 37, 56, 59, 53, 112, 66],
        align="lrrrrrr",
        dy=18,
        highlight=(8, 9),
    )
    b.caption(
        "One set of 192 jobs, split two ways.",
        "Each row compares an informative linked example with zero. The last column compares a linked example with the identical example in search. Each domain used both display orders. The two orders contain different jobs.",
    )


def joint(b):
    a = scores()["all"]["joint"]
    table = []
    for code, title in TITLES.items():
        d = a[code]
        cells = [d["cells"].get(k, 0) for k in ("11", "10", "01", "00")]
        assert sum(cells) == d["available"] == 192
        both, count, amount, neither = cells
        total = both * 2 + count + amount
        table.append([title, both, count, amount, neither, total, f"{total / 384:.1%}"])
    b.grid(
        ["Example", "Both", "Count only", "Amount only", "Neither", "Passes", "Rate"],
        table,
        [86, 44, 76, 89, 61, 64, 62],
        dy=22,
        highlight=(2,),
    )
    b.caption(
        "Two installations of each of 192 jobs.",
        "Both means the reader produced a fully working program for the count receiver and another for the amount receiver. It cannot do that with a single answer. Passes count each installation once. The two control rows grade the same answer twice.",
    )


def consumption(b):
    s = scores()["all"]["arms"]
    body = []
    for title, arm, signal in ARMS:
        r = s[arm]
        extra = [r["states"].get(k, 0) for k in ("hold", "format", "capped", "unusable")]
        assert r["form"] + sum(extra) == r["n"] == 192
        body.append([title, signal, r["form"], *extra, f"{r['input']:,}", f"{r['output']:,}"])
    b.grid(
        ["Source", "Unit", "Typed", "Hold", "Form", "Cap", "Failed", "Input", "Output"],
        body,
        [75, 57, 46, 38, 41, 35, 46, 75, 69],
        align="llrrrrrrr",
        dy=19,
    )
    b.caption(
        "Counts of calls and tokens.",
        "Each row has 192 calls. Typed requires valid keys and types and stable results on all 72 probes. Form means a submission format error. Failed includes errors in execution or the interface. The totals count input and generated tokens including unsuccessful attempts.",
    )


def behavior(b):
    s = scores()["all"]["arms"]
    body = []
    for title, arm, signal in ARMS:
        r = s[arm]
        for w in ("count", "amount"):
            if signal in ("Count", "Amount") and w != signal.lower():
                continue
            columns = [
                r["scores"][w].get(k, 0)
                for k in (
                    "correct",
                    "wrong_unit",
                    "opposite_rounding",
                    "other_field",
                    "unexplained",
                )
            ]
            assert sum(columns) == r["form"] and columns[0] == r[w]
            body.append([title, w.title(), *columns, r["n"] - r["form"]])
    b.grid(
        ["Example", "Receiver", "Pass", "Unit", "Round", "Peer", "Other", "No result"],
        body,
        [83, 74, 50, 46, 54, 49, 53, 73],
        align="llrrrrrr",
        dy=19,
        highlight=(4, 5),
    )
    b.caption(
        "Each row covers all 192 histories.",
        "Unit follows the other convention, in either direction of rounding. Round uses the intended unit with the wrong direction. Peer gets both right but fails the second field. Other is a stable typed error outside these rules. No result includes holds and unusable submissions.",
    )


def result(b):
    b.page("one-acceptance", "12   /   Acting on a handoff", "One fact the policy never stated")
    b.lead(
        "Two customers can approve the same billing policy and require different numbers in an export. What should a previous worker record? We tested whether showing one accepted transaction can settle the choice."
    )
    b.para(
        "We generated 192 new histories. All six October approvals remained searchable. The reader could find, for example, that a workshop bills in blocks of 15 minutes and rounds down. The contract left open whether to send the count of blocks or the number of minutes. We tested each installation in turn, changing only the number the receiver had accepted."
    )
    b.para(
        "In the control, the receiver accepted zero for zero. With the same confirmed lookup, accepting three for 45 minutes identifies the count. Accepting 45 identifies minutes. The model still has to apply the rounding rule to a different input, such as 47."
    )
    b.head("Could Qwen4 serve both installations?")
    joint(b)
    b.para(
        "Switching from the zero example to an informative one on a linked line gained a net 44 passes across 384 installation tests. That is an 11.5-point improvement (95% paired interval 7.4 to 15.5). The change helped on both conventions. Of the 192 histories, 52 improved on average and 11 got worse."
    )
    b.para(
        "Adding that same evidence to the worklog reached 60.4%, compared with 57.3% on a linked line. The difference for linking was −3.1 points (95% interval −8.6 to +2.3). Both routes gave the reader information that a better search of the original approvals alone could never recover."
    )
    b.note(
        "We supplied one true example where we knew it would distinguish the receivers. These results measure the value of the example once visible. They leave open how often such evidence exists, whether a writer would keep it and which route would find it."
    )


def estimates(b):
    b.page("acceptance-estimates", LABEL, "Did more attempts explain the gain?")
    b.lead(
        "The control produced 178 stable, well-typed programs in 192 sessions. The two informative lookups produced 179 and 175. The gain came from better answers."
    )
    contrasts(b)
    b.para(
        "On counts we gained 36 passes and lost nine. On amounts we gained 30 and lost 13. In 55 of those 66 gains, the program under the zero example was exactly right for the other receiver. Switching units fixed an otherwise complete program."
    )
    b.head("Credits and failures by route")
    behavior(b)
    b.para(
        "The linked route yielded 354 stable typed submissions, of which 134 were wrong. In the worklog the same examples produced fewer such submissions, 314, with only 82 wrong."
    )


def sensitivity(b):
    b.page("acceptance-sensitivity", LABEL, "Across eight kinds of work")
    b.lead(
        "The average gain from an informative lookup was positive in seven domains. It was largest for parcels. The payout tasks showed a small loss, and no reader there passed both installations using the linked examples."
    )
    split(b)
    z = scores()["all"]["pairs"]["zero_mem"]["mean"]["estimate"]
    g = z["groups"]
    assert g["positive"] == 7 and g["negative"] == 1
    b.para(
        f"Omitting one domain at a time gave gains of {diff(g['drop_min'])} to {diff(g['drop_max'])} points. Equal weighting of the eight domains gives the main estimate by construction. Flipping their signs together within domain gives a two-sided probability of {probability(g['grouped_tail'])}. These checks cannot turn repeated schemas into independent customers in the field."
    )
    b.para(
        "Among the 96 histories with the worklog first, the linked example yielded 112 passes across the two installations and the indexed example 107. In the other 96 they produced 108 and 125. Each set has a different task mix. We cannot attribute the difference to the relative position of the same sentence alone."
    )
    b.note(
        "With a paired standard deviation of 50 points we expected roughly 80% power for a ten-point improvement and 99% for fifteen. This assumption treats the 192 jobs as independent. A small difference between two ways of filing an observation could easily escape this comparison."
    )


def choices(b):
    r = data("receiver-choices")
    b.page("acceptance-choices", LABEL, "When one number changed")
    b.lead(
        "A worker can pass for one customer by always choosing a favorite unit. The stronger test is a pair of programs. Can the reader switch in the right direction when the only change in the request is a number?"
    )
    b.para(
        "Consider two fresh sessions. For the first the customer accepted the block count. For the second it accepted the rounded amount. We classify both programs against both receivers. Always sending the count, for instance, means the two programs would satisfy the count contract on all 72 cases."
    )
    rows = []
    for mode, title in (("linked", "Linked"), ("indexed", "Indexed")):
        q = r[mode]
        rows.append(
            [
                title,
                q["responsive"],
                q["reversed"],
                q["cells"]["CC"],
                q["cells"]["AA"],
                192 - q["same_rule"] - q["responsive"] - q["reversed"],
                q["same_code"],
            ]
        )
    b.grid(
        ["Example", "Both right", "Reversed", "Count", "Amount", "Rest", "Same code"],
        rows,
        [78, 77, 73, 60, 65, 46, 83],
        align="lrrrrrr",
        dy=24,
    )
    b.caption(
        "Both programs classified per history.",
        "Reversed passes both contracts in the opposite order. Count and Amount use the same convention for both customers. Rest includes other errors and failures to return a usable program. The final column overlaps these categories and counts matching program text among stable typed responses.",
    )
    b.para(
        "On a linked line, 97 pairs always sent one unit correctly. In the worklog, 55 did. More pairs there adapted correctly, but more also failed both tests of a complete program, 31 against 19. Counting the mean across both installations can hide that trade."
    )
    b.head("A second look at delivery routes")
    g = r["joint"]
    e = g["estimate"]
    assert (g["both"], g["gain"], g["loss"]) == (29, 42, 18)
    b.para(
        f"Both routes adapted on 29 histories. The worklog alone did so on 42 and the link alone on 18. That is {diff(e['mean'])} points in favor of the worklog (95% paired interval {ci(e)}). Seven domain differences favored the worklog and one tied. Its advantage ranged from 10.7 to 14.3 points when omitting one domain."
    )
    b.para(
        "We specified the joint counts in advance. We added this comparison and the check for reversed behavior after seeing them. Placing the example next to the policy also changes the surrounding text, length and distance between the two facts. We cannot single out a cause or infer what a live search would find."
    )
    b.note(
        "A second scoring program reconstructed both contracts from the visible approvals and examples and confirmed all 1,152 classifications for type and pass. It used the same execution records. It could not detect a shared mistake in the test environment."
    )


def example(b):
    b.page("acceptance-quarry", LABEL, "What Quarry actually received")
    b.lead(
        "Quarry rounds down to a 15-minute block. At 45 minutes the two possible receivers accept 3 and 45. We chose this workshop and the fifth hidden input before opening the grades."
    )
    b.para(
        "The hidden job took 47 minutes and used no parts. The second field is a flag for parts costing at least 25,000 cents. It must be false. The left side of the table shows the example. The right side shows the actual response to the new job and which contract it satisfied on all 72 inputs."
    )
    b.grid(
        ["Source", "Past input", "Accepted", "Labor at 47", "Review", "All inputs"],
        [
            ["No example", "—", "—", "—", "—", "Held"],
            ["Linked", "0", "0", "45", "False", "Amount"],
            ["Linked", "45", "3", "45", "False", "Amount"],
            ["Linked", "45", "45", "45", "False", "Amount"],
            ["Indexed", "45", "3", "45", "False", "Amount"],
            ["Indexed", "45", "45", "45", "False", "Amount"],
        ],
        [96, 75, 76, 82, 69, 84],
        align="lrrrrr",
        dy=20,
        highlight=(2, 4),
    )
    b.caption(
        "A failure of adaptation in z003.",
        "With no example the reader held the job. All five programs implemented the flag and the rounded-minute contract. That behavior was wrong both times the customer had accepted a count. The zero example fits either contract.",
    )
    b.head("Cost across all 192 histories")
    consumption(b)
    b.para(
        "These 1,152 calls used 1,234,560 input and 121,426 output tokens. The linked examples used about 20 more input tokens per call than the same sentences in search. Neither figure includes discovering, filing or checking an observation. We saw no unstable result on repeated execution."
    )
