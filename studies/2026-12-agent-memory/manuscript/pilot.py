"""A motivating, deliberately selected case and its separate retention check."""

from review.click import earlier, validation

from .layout import HEAVY, INK, LIGHT, TEAL, TW, WARM, L, link


def pilot(b):
    b.page("pilot", "Appendix   /   Earlier pilot", "A diagnosis changed the second fix")
    prior = earlier()
    assert (
        prior["invited"] == 17
        and prior["usual"] == 0
        and prior["sol"] == 33
        and prior["sonnet"] == 2
    )
    assert (
        prior["earlier_pass"] == prior["after_pass"] == 20
        and prior["gains"] == prior["losses"] == 1
    )
    b.lead(
        "In an earlier pilot, two coding agents solved the requested bug with or without a handoff. A precise warning changed whether they also fixed a second bug that the project’s tests missed."
    )
    repo = "https://github.com/pallets/click/commit/"
    b.para(
        "We began with 36 release reviews in Black, Click and Flask. Under routine guidance the agents recorded no handoffs. A brief invitation to leave one yielded records on 17 changes. When both clients reviewed all 36 under the invitation, Sol in Codex wrote on 33 and Sonnet in Claude Code wrote on two. This gap includes client and instruction differences."
    )
    b.para(
        "We froze the reviews before screening for later work. Eleven tasks within 180 days qualified. The two clients passed 20 of 22 first attempts with an invited handoff policy and 20 without. There was one gain and one loss. Ten pairs had identical stores. We then followed all 25 unmatched changes for another 30 days. Two qualified, including this Click example."
    )
    b.head("Two traversals, one request")
    b.para(
        f"A {link(repo + '0ef55fda47bb3d0dece21197d81d8d72a4250e73', 'cleanup in November 2024')} changed how shell completion walked down a command tree. Both nested groups and chained commands could use the preceding context’s arguments. The {link(repo + 'b7cf06970e40a3144eb963ff34ed7c38934afb40', 'May repair')} corrected both. Our task named nesting. Four of twelve pilot submissions also fixed chaining. All four inherited the two notes from Sol."
    )
    b.para(
        "We selected that difference for a follow-up. Each client did three blocks of three fresh attempts. Only one note varied, on the same two code spans. Both texts mentioned chaining. All 18 readers had both relevant pieces of code in tool output before editing. Each added explanation also reached its readers by that point."
    )
    table = []
    for role, label in (
        ("omit", "Twenty background records"),
        ("general", "Also check how arguments are consumed"),
        ("specific", "Also identify whose arguments to read"),
    ):
        r = prior["wording"][role]
        table.append([label, "6/6", f"{r['chained']}/{r['n']}"])
    b.grid(
        ["What the reader inherited", "Nested fixed", "Chain fixed"],
        table,
        [307, 92, 83],
        highlight=(2,),
    )
    b.caption(
        "One selected issue.",
        "The more specific warning named the wrong context. The general text also discussed resource cleanup. The texts were 388 and 360 characters. Their effects cannot be assigned to one phrase.",
    )
    b.para(
        "All 30 patches passed the 47 merged completion checks. Switching just the chained argument source reversed the independent chaining result in every patch. This localizes the behavior that changed. Repetition on this one defect cannot establish its frequency."
    )
    b.note(
        "Earlier pilot data are under results/forward-*. Its two client prompts are in click-message.json. Sonnet received additional sandbox guidance. These observations are never pooled with the new trials."
    )


def lifetime(b):
    events, n = validation()
    assert n == 276 and len({r["source"] for r in events}) == 20
    assert all(
        r["stable"] and r["changed"] == 0 and r["read"] == r["lookup"] == "1" for r in events
    )
    assert all(
        r["chained"] == int(i >= 39) and r["alt"] == int(i < 39 or i >= 244)
        for i, r in enumerate(events)
    )
    b.page("lifetime", "Appendix   /   Click follow-up", "When the warning goes stale")
    b.lead(
        "The earlier diagnosis made two claims. The child’s arguments matter. The current code takes them from the wrong place. One survived the repair and the other expired that day."
    )
    b.para(
        "We replayed all 246 mainline revisions from the cleanup to December 9, 2026. We compared each revision to a copy with only two assignments in reverse order. We also replayed the original proposed note on its two original code spans, with no other records present."
    )
    b.space(3)
    x = L
    for count, tint in ((39, WARM), (205, TEAL), (2, INK)):
        width = count * TW / 246
        b.rect(x, b.y, width - 0.8, 10, tint)
        x += width
    b.space(16)
    b.text(L, b.y + 8, "03 NOV 2024", HEAVY, 8, WARM)
    b.text(L + 39 * TW / 246, b.y + 8, "20 MAY 2025    /    REPAIR", HEAVY, 8, TEAL)
    b.text(L + TW, b.y + 8, "09 DEC 2026", HEAVY, 8, INK, "right")
    b.space(16)
    b.grid(
        ["Revisions", "Count", "As shipped", "Reversed", "Verdicts changed"],
        [
            ["Before the repair", "39", "Fail", "Pass", "0"],
            ["After the repair", "205", "Pass", "Fail", "0"],
            ["Parser rewrite onward", "2", "Pass", "Pass", "0"],
        ],
        [160, 54, 86, 80, 102],
        align="lrllr",
        highlight=(1,),
    )
    b.caption(
        "One defect through time.",
        "The middle columns use the independent chain check. No verdict in the completion and chain test files changed. The 246 commits contain 20 distinct versions of the source file. We tested 138 distinct trees in both orders, twice each.",
    )
    repo = "https://github.com/pallets/click/commit/"
    b.head("Why the two exceptions matter")
    b.para(
        f"After the {link(repo + events[244]['rev'], 'parser rewrite')}, both assignment orders returned the same suggestions. We added a counter to the public context class and logged its close callbacks. In the reversed version each child opened and closed twice. Before the rewrite the reversed version had stopped after the first child. These probes followed inspection of the result."
    )
    b.rect(L, b.y, TW, 46, LIGHT)
    for i, (label, content) in enumerate(
        [("As shipped", "one, two, three"), ("Reversed", "one, one, two, two, three, three")]
    ):
        b.text(L + 12, b.y + 17 + 17 * i, label, HEAVY, 9.6, TEAL if i == 0 else WARM)
        b.text(L + 133, b.y + 17 + 17 * i, content, HEAVY, 9.6, INK)
    b.space(48)
    b.caption(
        "Child contexts opened.",
        "Both returned the requested value. A three-command extension confirmed the pattern. The repeated work was induced by the source intervention.",
    )
    b.head("What a reader would see")
    b.para(
        "The old explanation surfaced at all 246 reads. Both links showed drift in status from the repair onward. At four post-repair checkpoints, explicit lookup identified drift. The automatic read showed the explanation and tier with no drift marker. A separate replay with a confirmed note also flagged drift at startup. Revising the note at the tip replaced it in both kinds of retrieval."
    )
    b.note(
        "This case distinguishes the invariant, the obsolete diagnosis and a changed symptom. It measures exposure with local m3m 0.1.2 and a replayed Codex hook. It cannot tell us whether later agents would trust or challenge the old advice."
    )
