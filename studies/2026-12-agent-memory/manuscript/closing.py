"""Where the evidence warrants action and where further measurement is needed."""

from .layout import HEAVY, INK, LINE, SANS, TEAL, TW, L, R, data


def row(b, stage, check, decision):
    b.line(L, b.y, R, b.y, LINE)
    b.text(L, b.y + 18, stage, HEAVY, 10, TEAL, limit=88)
    b.text(L + 99, b.y + 16, check, HEAVY, 9.45, INK, limit=TW - 99)
    b.text(L + 99, b.y + 31, decision, SANS, 9.35, INK, limit=TW - 99)
    b.space(43)


def result(b):
    b.page("evidence-choice", "16   /   Implications", "What is worth preserving?")
    b.lead(
        "Keep the smallest decision that a later worker could otherwise get wrong, together with its authority, scope and a way to check whether it still holds."
    )
    b.para(
        "A signed exception, a choice between two valid conventions, or a constraint negotiated under another account name can qualify. If a maintained test, nearby comment or indexed approval already answers the question, a second summary needs a reason to exist."
    )
    b.head("Diagnose a failed handoff")
    row(
        b,
        "Capture",
        "Was the decision still available to the earlier worker?",
        "Compare what the writer knew with the surviving record, including its scope.",
    )
    row(
        b,
        "Placement",
        "Could the next worker find that record on this branch?",
        "Open the changed files and check a direct lookup at the expected location.",
    )
    row(
        b,
        "Retrieval",
        "Did the relevant words actually appear before the decision?",
        "Follow searches, ordinary reads and explicit requests. Check for clipping.",
    )
    row(
        b,
        "Use",
        "Could the reader state the rule and still refuse to apply it?",
        "Check the needed authority, the release policy and the route to an owner.",
    )
    row(
        b,
        "Upkeep",
        "Would the same advice still be safe after the next change?",
        "Compare the old and revised rules on an input that separates their outputs.",
    )
    b.line(L, b.y, R, b.y, LINE)
    b.space(10)
    b.caption(
        "These checks locate a possible failure.",
        "To estimate the value of a fix, change just that part of the handoff for matched readers. Count both the repairs and the new errors it causes.",
    )
    d = data("continuity-results")["all"]
    assert d["arms"]["routine"]["complete"] == 0 and d["arms"]["named"]["complete"] == 48
    b.head("What the estimates support")
    b.para(
        "In the missing-source setting, assigning responsibility and naming m3m moved later releases from zero to 48 correct out of 64. The store was the only handoff across branches. Producing that result used 65% more weighted tokens across the two sessions. A team deciding whether to pay that cost needs to value a delay and an accepted error separately."
    )
    b.para(
        "There is a concrete delivery problem to test. A grouped read can hide the contract behind a background note. A file-specific warning and a narrow follow-up request could recover the rule. Test the same change with obsolete records. Delivering a superseded instruction more reliably could make the worker less safe."
    )
    b.note(
        "We recommend selecting a workload where losing the original evidence is plausible and authorized preservation is possible. The experiments do not justify saving every decision, assuming a tool return settles a dispute or claiming general productivity savings."
    )
