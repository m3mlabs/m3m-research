"""Read the public evidence and decide what to measure next."""

from .figures import point
from .guide import (
    BOLD,
    DEEP,
    HEAVY,
    LEFT,
    LINE,
    MINT,
    MONO,
    RIGHT,
    RUST,
    SANS,
    SEA,
    SLATE,
    WHITE,
    WIDTH,
    data,
    link,
    rows,
)


def repairs(b):
    b.start("repairs", "Public repairs   /   Earlier changes", "Does a past fix help the next one?")
    b.copy(
        "We dated 2,168 assignments in 72 open source projects. We screened 412 Python jobs for replay. We could reproduce both the failures and the required passing tests twice for 167 jobs in eight projects. We gave fresh Opus workers the issues as they stood at the time.",
        137,
        222,
        fs=15.3,
        dy=20.4,
    )
    b.kicker(LEFT, 249, "How often did the extra information change the grade?")
    for x, name in [(275, "Jobs"), (353, "Gains"), (424, "Losses"), (510, "Passes")]:
        b.text(x, 285, name, HEAVY, 9.2, SLATE, "middle")
    for i, (label, code, base) in enumerate(
        [
            ("Links to past releases", "F", 48),
            ("Note from a past commit", "strong-archive", 117),
        ]
    ):
        r = point(code)
        top = 298 + i * 42
        b.line(LEFT, top, RIGHT, top, LINE if i else DEEP)
        b.text(LEFT, top + 26, label, BOLD, 13.7, DEEP, limit=188)
        up, down = r["gained"], r["lost"]
        for x, v, c in [
            (275, r["n"], DEEP),
            (353, up, SEA),
            (424, down, RUST),
            (510, f"{base} to {base + up - down}", DEEP),
        ]:
            b.text(x, top + 26, v, MONO, 11.85, c, "middle", limit=87)
    b.line(LEFT, 382, RIGHT, 382, DEEP)
    b.small(
        "The first row compares full checkouts with and without m3m pointers. Its 59 jobs also appear in the second row. There we supplied search results and edit locations and added a Qwen4 note to one copy. A passing repair fixes the assigned failures and keeps required tests green.",
        394,
        446,
    )
    b.sub(478, "A promising pattern failed to repeat")
    b.copy(
        "Of 167 earlier sources, just two clearly added relevant information beyond the packet. Could a reminder still help? We noticed that notes restating a useful constraint gained six repairs and lost none. Notes about a related mechanism gained none and lost five.",
        491,
        562,
    )
    b.copy(
        "We repeated those 107 jobs three times, with the same inputs and fresh sessions. The apparent advantage reversed in every round. Across the <b>321 new pairs</b> the notes gained 17 passes and lost 16. The original pattern would have been a poor rule for deciding what to save.",
        581,
        660,
    )
    b.small(
        f"One exception worth inspecting is {link('https://github.com/pydata/xarray/issues/2773', 'xarray’s display request')}. In all four rounds the base worker edited labels. With a note it consistently used the appropriate display hook. The note never named that hook.",
        658,
        702,
    )
    b.source(
        "<b>Uncertainty.</b> The change with pointers was +1.7 points (95% interval −5.9 to +9.3). With the earlier note it was zero (97.5% interval −5.1 to +5.1). These panels overlap and 77 of 167 jobs come from SymPy. We picked the two reminder categories after seeing the first scores. The client version changed before the repeats."
    )


def decide(b):
    b.start("decide", "Interpretation   /   Next steps", "Which decisions deserve a handoff?")
    b.copy(
        "Start where a wrong answer is expensive and the evidence can disappear. We know what a preserved rule can buy in that setting. The missing number is how often your team faces it.",
        137,
        204,
        fs=15.3,
        dy=20.4,
    )
    b.rect(LEFT, 218, WIDTH, 141, DEEP)
    b.kicker(LEFT + 15, 244, "How often would approvals need to expire?", color=MINT)
    for i, r in enumerate(
        r for r in rows("portfolio-mix") if r["scenario"] == "reference" and r["fraction"] == "0"
    ):
        x = LEFT + 16 + i * 164
        b.text(x, 289, f"{100 * float(r['crossing']):.1f}%", BOLD, 26, WHITE)
        b.text(x, 314, "if follow-up costs", SANS, 9.6, MINT)
        b.text(x, 332, f"{int(r['loss']):,} units per failure", HEAVY, 9.5, MINT)
    b.small(
        "Illustration using the releases on page 3. Adding six records cost 4,359 extra reader units with full archives and saved 10,344 after expiry. These break-even shares assume free writing and upkeep. They count late answers and wrong answers equally. A reachable owner could change both costs.",
        373,
        427,
    )
    b.sub(465, "What to test on your own work")
    for i, (tag, task) in enumerate(
        [
            (
                "01",
                "<b>Sample consecutive tasks.</b> Ask owners which earlier decisions constrain acceptance. Give a new worker normal access to Git, issue threads, files and search logs. Track what it finds before the edit.",
            ),
            (
                "02",
                "<b>Replay the same job with a handoff.</b> Check whether it changed the relevant line, the final grade, the need to ask or the risk of an accepted error. Count failed lookups and unused notes.",
            ),
            (
                "03",
                "<b>Give the writer credit later.</b> Compare its actual handoff with a copy from before the work. Reward verified improvements after a session boundary and charge for capture, correction and reading.",
            ),
        ]
    ):
        y = 485 + i * 72
        b.text(LEFT, y + 15, tag, MONO, 12.3, SEA)
        b.copy(task, y, y + 59, x=LEFT + 42, w=WIDTH - 42, fs=13.3, dy=17.7)
    b.source(
        "<b>About this study.</b> A fresh input token counts as one unit, cache reads 0.1, cache writes 1.25 and outputs five. These are resource weights. An AI assistant designed and ran the study, assessed evidence and wrote the report for m3m. The protocols are privately versioned. The paper and evidence archive detail assumptions and limits."
    )


def path(b):
    b.start(
        "path", "Public repairs   /   Current discussions", "The discussion may be a click away"
    )
    b.copy(
        "On 114 issues, a triage worker could read comments written before the pull request opened. It wrote a handoff on 109. What would a new reader do with that note? We kept all five abstentions in the comparison.",
        137,
        222,
        fs=15.35,
        dy=20.55,
    )
    q = data("ticket-results")["comparisons"]["summary_archive"]["observed"]
    assert q["base"] == 89 and q["treated"] == 90
    b.kicker(LEFT, 245, "Passes on the same 114 issues in different settings")
    for i, tag in enumerate(["Search", "+ Handoff", "+ Discussion"]):
        b.text(328 + 88 * i, 279, tag, HEAVY, 9.5, SLATE, "middle")
    for i, (tag, row) in enumerate(
        [("Fixed code excerpts", (75, 85, 85)), ("Checkout with discussion path", (89, 90, 94))]
    ):
        y = 290 + 42 * i
        b.line(LEFT, y, RIGHT, y, LINE if i else DEEP)
        b.text(LEFT, y + 26, tag, BOLD, 13.5, DEEP, limit=212)
        for j, k in enumerate(row):
            b.text(328 + 88 * j, y + 26, k, MONO, 12.5, SEA if j else SLATE, "middle")
    b.line(LEFT, 374, RIGHT, 374, DEEP)
    b.small(
        "The first readers could only use their packets. We included an extra note or the thread itself. In the checkout every reader knew the path to the discussion. The extra note came through m3m. We appended the thread to the request in the last column.",
        387,
        432,
    )
    b.sub(475, "Which choice did a worker have to make?")
    b.copy(
        f"A {link('https://github.com/sympy/sympy/issues/26856#issuecomment-2249131808', 'SymPy discussion')} raised a possibility. A negative number of terms in a series could be an input error. Two readers of the base packet tried to correct the result. Readers given the thread or the note each rejected the input and passed.",
        488,
        565,
    )
    b.copy(
        "With the path supplied, all 109 notes reached a worker. The full discussion reached every worker too. Of 24 choices with a focused test, the note directly supported 16. Ordinary tool results supplied all 16 and three others. Seeing the note before editing cannot establish that it changed the code.",
        592,
        690,
    )
    b.source(
        "<b>Different settings.</b> Each row compares three policies for the same active issue. Changing rows also changes the tools, available edits and instructions. The linked note gained seven complete repairs and lost six in the checkout (95% interval −5.4 to +7.2 points). The handoff writer and reader used separate sessions."
    )


def action(b):
    b.start("action", "Controlled releases   /   Evidence", "Finding a rule and acting on it")
    b.copy(
        "In the expiry experiment, the two missing rules surfaced together before the first edit or stop on 56 of 64 jobs with current notes. We could see both automatic delivery and deliberate requests in the logs.",
        137,
        221,
        fs=15.3,
        dy=20.4,
    )
    b.kicker(LEFT, 246, "How the two rules first reached the worker")
    x = LEFT
    for qty, c in [(43, SEA), (8, "#4C7187"), (5, "#92601F"), (8, "#DDE3DF")]:
        dx = WIDTH * qty / 64
        b.rect(x, 264, dx - 1.5, 30, c)
        b.text(x + dx / 2, 284, qty, MONO, 12.4, DEEP if qty == 8 and x > 450 else WHITE, "middle")
        x += dx
    b.small(
        "43 automatic returns, 8 explicit requests and 5 through both routes in the same call. We saw neither in 8 jobs. In 35 calls the agent searched and read a linked file together. The tool log cannot separate those two triggers.",
        309,
        356,
    )
    b.sub(389, "Does a record’s status matter?")
    b.copy(
        "On 192 new histories, we handed each worker the two outstanding conversions and let it submit code or put the export on hold. Both versions gave the same correct calculations. In one, a reviewer had checked the records.",
        404,
        466,
    )
    for i, (role, title) in enumerate([("qwen", "Qwen4"), ("opus", "Opus")]):
        g = data("ratify-" + role + "-results")["arms"]
        x = LEFT + i * 259
        b.rect(x, 487, 245, 90, "#E4EEE6")
        b.kicker(x + 14, 509, title)
        b.text(
            x + 14,
            541,
            f"{g['proposed']['resolved']} to {g['confirmed']['resolved']}",
            BOLD,
            23,
            DEEP,
        )
        b.text(x + 14, 562, "passed with proposed vs checked rules", SANS, 9.4, SLATE)
    b.copy(
        "Opus held all 192 proposals. With checked records it completed 171 jobs. Giving it the original approvals produced all 192 passes. Here a label could change how a worker used the same statement. A real check would need to justify that trust.",
        602,
        690,
    )
    b.source(
        "<b>What changed.</b> In this separate experiment we switched two status labels in a complete m3m lookup. Workers had no tools. The reviewer had the original approvals. Confirmation in the tool records a check against the linked content, which by itself cannot certify a customer’s rule. The clients and decoding differed by model."
    )
