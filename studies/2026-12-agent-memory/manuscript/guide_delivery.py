"""Show how evidence can resolve, or create, a conflict in the reader's context."""

from .guide import BOLD, DEEP, LEFT, MONO, RIGHT, SANS, SEA, SLATE, WHITE, WIDTH, data


def copy(b):
    b.start("source", "Local model   /   Upkeep", "When two instructions disagree")
    b.copy(
        "Suppose a search for customer approvals still returns July’s rules. October brought a change to one rule and confirmed the other. The handoff covers both. How often can a reader implement both correctly?",
        137,
        224,
        fs=15.3,
        dy=20.4,
    )
    s = data("receipts-results")["summaries"]["all"]["arms"]
    b.kicker(LEFT, 249, "Qwen4   /   Same 640 histories in each row")
    b.text(RIGHT, 249, "Passing all 72 tests", SANS, 9.5, SLATE, "right")
    for i, (who, text, key, correct) in enumerate(
        [
            ("July results", "No record", "gap", 0),
            ("July results", "October summary", "preserve", 178),
            ("July results", "October approval", "copy", 369),
            ("July withheld", "October summary", "filter", 502),
        ]
    ):
        assert s[key]["resolved"] == correct
        y = 277 + i * 36
        b.text(LEFT, y + 4, who, BOLD, 13, DEEP, limit=94)
        b.text(LEFT + 104, y + 4, text, SANS, 10.5, DEEP, limit=109)
        x, w = LEFT + 220, 238
        b.rect(x, y - 8, w, 14, "#DFE4DF")
        if correct:
            b.rect(x, y - 8, w * correct / 640, 14, SEA)
        else:
            b.line(x, y - 8, x, y + 6, SEA, 1.5)
        b.text(RIGHT, y + 4, correct, MONO, 12, DEEP, "right")
    b.small(
        "The copy keeps the signed wording. The shorter summary is also correct. Each arrives through a confirmed m3m lookup. Withholding two superseded results requires knowing which approvals have changed. We kept the four other search hits.",
        409,
        467,
    )
    b.rect(LEFT, 488, WIDTH, 88, DEEP)
    b.text(LEFT + 18, 544, "+324", BOLD, 31, WHITE)
    b.copy(
        "additional passes after removing July’s instructions and leaving the October summary untouched",
        511,
        561,
        x=LEFT + 112,
        w=WIDTH - 133,
        fs=14.25,
        dy=19.3,
        color=WHITE,
    )
    b.sub(613, "Would writing a summary be enough?")
    b.copy(
        "Keeping the approval itself beat the summary by 191 passes when July remained visible. Once search also returned October, the difference shrank to six. A team needs to know what else the worker will see.",
        627,
        694,
    )
    b.source(
        "<b>What we varied.</b> Search and lookup results were already in view. We generated the histories and the two approved versions. Qwen4 returned a program or deferred. Changing the wording also changes the heading, attribution and length. These are effects on a reader after delivery."
    )


def example(b):
    b.start("example", "Local model   /   Using a record", "Should 47 minutes become 3 or 45?")
    b.copy(
        "A workshop bills in 15-minute blocks, rounding down. The written policy survives in search. It leaves out whether to send the count of blocks or the number of minutes. One earlier acceptance can settle it.",
        137,
        223,
        fs=15.3,
        dy=20.4,
    )
    b.rect(LEFT, 235, WIDTH, 149, DEEP)
    for x, tag, value, explanation in [
        (LEFT + 19, "Customer A", 3, "Send the number of blocks."),
        (322, "Customer B", 45, "Send the billed minutes."),
    ]:
        b.kicker(x, 261, tag, color="#B5E8D5")
        b.text(x, 291, f"Accepted {value} for 45 minutes", BOLD, 18, WHITE, limit=225)
        b.text(x, 319, explanation, SANS, 10.7, WHITE, limit=222)
        b.text(x, 359, f"For 47 minutes, send {value}", BOLD, 17, "#B5E8D5", limit=225)
    b.line(306, 249, 306, 370, "#426A72")
    b.sub(420, "What happened across 192 histories?")
    b.copy(
        "For each generated history we tested Qwen4 on both kinds of customer. An accepted zero for zero gives no clue. A useful example uses whole blocks, so the reader still needs the rounding rule in the policy.",
        433,
        496,
        fs=13.4,
        dy=18.3,
    )
    s = data("units-results")["summaries"]["all"]["joint"]
    for i, (k, description, total) in enumerate(
        [
            ("zero", "Zero in m3m", 176),
            ("mem", "Example in m3m", 220),
            ("index", "Example in worklog", 232),
        ]
    ):
        j = s[k]["cells"]
        assert total == sum(k.count("1") * n for k, n in j.items())
        x = LEFT + 171 * i
        b.kicker(x, 522, description, limit=161)
        b.text(x, 559, f"{total / 384:.1%}", BOLD, 27, SEA)
        b.text(x, 578, f"{total} / 384 passed", SANS, 10, SLATE)
    b.copy(
        "The informative linked example added <b>11.5 percentage points</b> over zero. The same fact in search helped too. The hard part was adapting to both customers. The linked examples produced two successful programs for just 47 of 192 histories. Examples next to the approval did so for 71.",
        606,
        692,
    )
    b.source(
        "<b>Pass criterion.</b> Both fields correct on all 72 tests twice. We graded one answer to the zero example against both installations. The 95% paired interval for the gain over zero was 7.4 to 15.5 points. For linking versus indexing, it was −8.6 to +2.3. Search and lookup results were already in view."
    )
