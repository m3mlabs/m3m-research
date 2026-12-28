"""How a disagreement over a unit can look like failure to maintain a memory."""

from .layout import HEAVY, INK, LIGHT, MONO, TEAL, TW, WARM, L, data


def example(b):
    b.page("wire-convention", "Appendix   /   Interpretation", "Why 45 can be the wrong answer")
    b.lead(
        "A new summary and a primary document agreed on both rules. On 97 of 512 jobs the local model still produced a well-typed, wrong program. Every one of the 97 failed on the field that required rounding."
    )
    b.para(
        "At Wharf, an export converts minutes worked into billable quarter hours, rounding down. In case d003 a second rule for spare seals was implemented correctly. The program also rounded the time down. Its mistake was the unit it sent."
    )
    y = b.y
    b.rect(L, y, TW, 98, LIGHT)
    for i, (x, label) in enumerate(
        [(13, "Input, minutes"), (160, "Expected, blocks"), (322, "Sent, minutes")]
    ):
        b.text(L + x, y + 17, label.upper(), HEAVY, 8.3, TEAL, track=0.41)
    for i, (sent, want, got) in enumerate(
        [(14, 0, 0), (15, 1, 15), (47, 3, 45), (2579, 171, 2565)]
    ):
        for j, (x, v) in enumerate(zip([13, 160, 322], [sent, want, got])):
            b.text(
                L + x,
                y + 36 + 16 * i,
                f"{v:,}",
                MONO,
                10.2,
                WARM if j == 2 and want != got else INK,
            )
    b.space(105)
    b.caption(
        "Four of 72 input records.",
        "The observed function rounded the input down to a multiple of 15 and sent that multiple. The contract called for a count of whole blocks. Sixty-three of the 72 values disagreed.",
    )
    b.head("A hidden mixture in the average")
    rows = []
    mix = data("supersession-mistakes")
    for k, title in [
        ("all", "All jobs"),
        ("with_block", "Requires rounding"),
        ("without_block", "No rounding"),
    ]:
        d = mix[k]
        a = d["arms"]["remove"]
        z = d["arms"]["repair"]
        rows.append([title, d["n"], a["correct"], z["correct"], a["wrong"], z["wrong"]])
    b.grid(
        ["Assignments", "Jobs", "Right, D", "Right, D+", "Error, D", "Error, D+"],
        rows,
        [148, 50, 68, 74, 67, 75],
        dy=20,
        highlight=(1,),
    )
    b.caption(
        "Post hoc split on the assignment.",
        "D retains the November documents alone. D+ adds current checked records. Error counts a stable but incorrect value with the requested shape and types. Holds and unusable answers account for the remaining jobs.",
    )
    b.para(
        "Of the 97 incorrect exports with D+, 45 failed only the field that the customer had reapproved unchanged. None of the 97 implemented the old decision instead. In 95 cases multiplying the correct answer by the block size reproduced the error on every input."
    )
    b.para(
        "Requiring the right unit is important in a real release. A different question is how often the model extracted the direction and other rule correctly. On that measure, the apparent tradeoff changed."
    )


def sensitivity(b):
    b.page("wire-alternate", "Appendix   /   Interpretation", "How much did the unit matter?")
    b.lead(
        "We rescored a program as successful if it was already correct or if it consistently returned the right number of rounded input units. It still had to follow the specified direction on every input and get the other field right."
    )
    table = []
    for title, name in [("Status", "ratify-qwen"), ("Dates", "supersession")]:
        cells = data(name + "-wire")["arms"]
        options = (
            [
                ("Proposed", "proposed"),
                ("Confirmed", "confirmed"),
                ("Original", "source"),
                ("Absent", "missing"),
            ]
            if title == "Status"
            else [
                ("Sep · proposed", "sep_proposed"),
                ("Sep · confirmed", "sep_confirmed"),
                ("Nov · proposed", "nov_proposed"),
                ("Nov · confirmed", "nov_confirmed"),
                ("Nov · removed", "remove"),
                ("Nov · repaired", "repair"),
            ]
        )
        for label, k in options:
            r = cells[k]
            table.append(
                [title, label, r["n"], r["strict"], r["scaled"], r["alternative"], r["either"]]
            )
    b.grid(
        ["Study", "Display", "Jobs", "Original", "Rounded", "Added", "Either"],
        table,
        [64, 123, 48, 65, 65, 57, 60],
        dy=18.6,
        align="llrrrrr",
        highlight=(8, 9),
    )
    b.caption(
        "Qwen4 under two scoring rules.",
        "Original uses the registered answer. Rounded returns a correct multiple in input units for the entire field. Added also gets the companion field right. Either counts both kinds of complete program. The original verdicts remain the basis of every primary comparison.",
    )
    b.head("Separating conversion from retrieval")
    b.para(
        "The extra 55 acceptable programs after removal and 95 after repair change the estimated advantage of repair from 6.6 points to 14.5 (descriptive 95% paired interval 10.9 to 18.0). Some apparent errors may reflect the meaning of a phrase. Nothing here establishes that a downstream system would accept either representation."
    )
    b.para(
        "We applied the same check to the 768 Opus status responses and 996 interactive exporter submissions, including both client families. No release changed outcome. The interactive submissions each had six fields and eight probes. A shorter packet, fewer fields, a different reader or a different harness could matter."
    )
    b.note(
        "The classifier derives every conversion from its clause and verifies both original answer keys. The complete inventories distinguish identity, constants, alternate rules and other values. An output match cannot by itself prove which text a reader used."
    )


def article(a):
    a.head("When evidence arrives but the reader hesitates", 2)
    a.p(
        "We isolated the decision to use a record after seeing it. We drew 192 new account histories. A worker could implement two Python conversions or answer HOLD. We supplied the worklog and real m3m lookup results directly. Neither reader had tools. We kept all visible words fixed except the two status labels. A proposal is a writer’s assertion. Confirmation records a check against the linked content at that time. Both reasons were correct and cited the missing approvals. The operator verified the reasons and used the actual confirmation command."
    )
    a.p(
        "Opus held every proposal and passed 171 of 192 after confirmation, a gain of 89.1 percentage points (97.5% interval 84.0 to 94.2). Qwen4 went from 71 to 154, gaining 85 and losing two jobs (43.2 points, 34.8 to 51.7). All eight domains improved for both readers. Given the original approvals instead, Opus passed all 192 and Qwen4 passed 129. Neither model passed any job with both sources missing. Direct delivery tests the effect of status in this format. A stronger label cannot substitute for actual verification."
    )
    a.head("A check can outlive the decision", 2)
    a.p(
        "In another 512 histories we showed Qwen4 both an October summary and two primary decisions that disagreed with one of its two rules. We varied only the dates of the documents and the status labels in the four conflicting displays. The job required the newest approved rule. We graded each program on 72 inputs twice. Up to 512 generated tokens were available. The three planned tests in this study used 98.33% intervals."
    )
    a.p(
        "When the documents dated from September, confirming the newer summary raised passes from 24 to 156 (25.8 points, 20.9 to 30.6). When the documents dated from November, confirming the now obsolete summary raised exact implementations of the old decision from two to nine (1.4 points, −0.2 to 2.9). It also reduced passes from 324 to 270. Of 92 regressions, 35 led to a hold and 33 lost the required format. Looking only for exact copies of obsolete advice misses most of the harm."
    )
    a.p(
        "Repairing the record and its citations raised passes from 270 to 399 (25.2 points, 20.0 to 30.4). Simply removing the record yielded 365. Compared with removal, repair produced 34 more correct programs and 27 more well-typed errors. This comparison includes the value of a successful update. It omits the effort to find, check and fix the record."
    )
    a.p(
        "The 97 well-typed errors after repair all involved a conversion to whole blocks. In one case 47 minutes should yield three quarter hours. The program returned 45. For 95 of the 97 programs, scaling the correct answer back to the input unit explained the error on all probes. Among 326 jobs that required no rounding, adding the repaired summary to the documents raised passes from 279 to 316 and typed errors fell from six to zero. We identified this subgroup after grading. Accepting either unit consistently changed none of the interactive release verdicts."
    )
