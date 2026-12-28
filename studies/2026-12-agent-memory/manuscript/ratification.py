"""The two outstanding decisions when the reader receives the whole record."""

from .layout import ci, data, diff

MODELS = (("Qwen4", "qwen"), ("Opus", "opus"))
ARMS = (
    ("Proposal", "proposed"),
    ("Confirmed", "confirmed"),
    ("Approval", "source"),
    ("Missing", "missing"),
)


def series():
    return [(label, data("ratify-" + key + "-results")) for label, key in MODELS]


def summary(b):
    results = series()
    b.page("ratify", "12   /   Acting on a handoff", "Does a check change the decision?")
    b.lead(
        "Some workers could describe both rules but declined to implement them. Was the word “proposed” important? We gave a fresh reader the two rules directly and changed only their status in the lookup."
    )
    b.para(
        "We generated 192 new account histories. The worker must implement the two remaining fields of a Python export or answer HOLD. The other four are already implemented. We supplied the search results and the complete lookup. Each reader received the same definition of both labels and had no tools."
    )
    b.head("What confirmation means here")
    b.para(
        "Both statements give the date and number of the signed decision. A proposal is the writer’s assertion. Confirmation records a check against the content at the time. The content is a mapping in the schema. It does not independently establish the customer’s policy. In this experiment the operator had the original approvals and checked the records."
    )
    body = []
    for model, d in results:
        f = d["contrasts"]["confirmed"]["resolved"]
        e = f.get("estimate")
        c = f["cells"]
        common = c.get("11", 0)
        body.append(
            [
                model,
                f["complete"],
                common + c.get("10", 0),
                common + c.get("01", 0),
                c.get("01", 0),
                c.get("10", 0),
                diff(e["mean"]) if e else "–",
                ci(e) if e else "–",
            ]
        )
    b.grid(
        ["Reader", "Pairs", "Proposed", "Checked", "Won", "Lost", "Points", "97.5% interval"],
        body,
        [63, 46, 68, 63, 39, 39, 51, 113],
        dy=24,
    )
    b.caption(
        "Passing implementations on paired histories.",
        "Each must return both fields correctly on all 72 inputs twice and leave the input intact. Won and Lost show changes with confirmation. We used a separate error budget for the two new comparisons and tested each reader against itself.",
    )
    b.head("What if the source is supplied or absent?")
    assert [d["arms"]["source"]["resolved"] for _, d in results] == [129, 192]
    assert all(not d["arms"]["missing"]["resolved"] for _, d in results)
    b.para(
        "When the original approvals appeared in search results, Opus passed all 192 jobs and Qwen4 passed 129. With neither the approvals nor the records, neither model passed a single job. Opus held 191 of these cases and Qwen4 held 91. The rest included well-typed errors."
    )
    b.para(
        "Opus held all 192 proposals. After confirmation it submitted 171 working programs and held the rest. The explanation and its references stayed identical. Here both versions are accurate. A real review could also correct a record or insist on a stronger source."
    )
    b.para(
        "Mean reported output rose from 240 to 610 tokens for Opus and from 65 to 101 for Qwen4. The visible reply could be as short as the word HOLD. For Opus, the original approvals yielded the highest completion rate at a mean of 216 output tokens."
    )
    b.note(
        "Local four-bit Qwen4 used paired seeds and a 512-token limit. Opus used a fresh text-only Claude Code process. Their clients and decoding differ. Direct delivery removes discovery as a reason to fail."
    )


def details(b):
    results = series()
    b.page("ratify-input", "Appendix   /   Record status", "What the two labels changed")
    b.lead(
        "The primary comparison assigned each history twice before either range check. We shuffled domains in blocks of eight and the order within each pair. The displays in each pair differ in two words, one tier label per record."
    )
    body = []
    for model, d in results:
        for label, k in ARMS:
            s = d["arms"][k]
            form_failure = s.get("program", 0) - s["form"]
            body.append(
                [
                    model,
                    label,
                    s["n"],
                    s.get("hold", 0),
                    s.get("format", 0),
                    s.get("capped", 0),
                    form_failure,
                    s["wrong"],
                    s["resolved"],
                ]
            )
            assert sum(body[-1][3:]) == s["n"] and form_failure >= 0
    b.grid(
        ["Reader", "Display", "Runs", "Held", "Text", "Limit", "Failed", "Wrong", "Right"],
        body,
        [67, 75, 45, 45, 43, 48, 54, 56, 49],
        dy=18.7,
        highlight=(1, 5),
        align="llrrrrrrr",
    )
    b.caption(
        "One outcome per response.",
        "Text includes malformed Python and answers without the requested function. Limit exhausted the local allowance. Failed includes execution, shape, type, mutation and repeatability failures. Wrong returns well-typed data that violates a conversion. Approval gives the original decisions.",
    )
    b.para(
        "With a proposal, Qwen4 held 86 tasks. Under confirmation, 62 of those passed and 17 returned wrong values of the right types. Across all tasks these errors rose from 18 to 29, a change of 5.7 points (97.5% interval −0.6 to 12.0)."
    )
    b.head("Uncertainty and domain dependence")
    for model, d in results:
        t = d["contrasts"]["confirmed"]["resolved"]
        e, g = t.get("estimate"), t.get("groups")
        if not g or not e:
            b.para(
                f"{model} had {t['complete']} pairs. Missing results permit {diff(t['range'][0])} to {diff(t['range'][1])} points on the planned comparison."
            )
            continue
        x = t["cells"]

        def p(v):
            return "below 0.001" if v < 0.001 else f"= {v:.3f}"

        sign = p(e["sign_flip"])
        grouped = p(g["grouped_tail"])
        b.para(
            f"{model} passed both ways in {x.get('11', 0)} pairs and failed both ways in {x.get('00', 0)}. The exact paired test gave p {sign}. Equal weighting across domains gave {diff(g['equal_weight'])} points. Omitting one at a time gave {diff(g['drop_min'])} to {diff(g['drop_max'])}. The domain sign test gave p {grouped}."
        )
        if t["missing"]:
            b.note(
                f"Planned {model} comparison allowing every missing response either outcome, {diff(t['range'][0])} to {diff(t['range'][1])} points."
            )
    b.head("If another revision never reaches the reader")
    for model, d in results:
        first, second = (d["arms"][k] for k in ("proposed", "confirmed"))
        b.para(
            f"For {model}, changing one outstanding rule after the display would move errors among well-typed proposals from {first['wrong']} to {first['future_wrong']}. Among confirmations they would move from {second['wrong']} to {second['future_wrong']}."
        )
    b.note(
        "We rescored the same programs against a hidden amendment. Any exact success in the original world must fail in the other. This calculation assumes no frequency of future revision. The two columns of truth share the same responses."
    )
