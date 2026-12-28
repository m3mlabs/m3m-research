"""Separate the capacity to submit a patch from the effect of an earlier note."""

from .layout import ci, data, diff

NAMES = [("local", "Qwen4 low"), ("direct", "Qwen4 direct"), ("strong", "Opus")]
ARMS = [("archive", "Base"), ("source", "Commit"), ("summary", "Note")]


def main(b):
    b.page("small", "14   /   Local inference", "What held the local model back?")
    flow = data("reader-flow")
    v = flow["local"]["actual"]
    w = flow["direct"]["actual"]
    assert v["attended"] == 978 and v["caps"] == 824 and v["at_limit_without_text"] == 823
    assert w["at_limit_without_text"] == 0
    b.lead(
        "In 823 of 978 calls, the local model exhausted its allowance without returning any text for the patch. A reader that rarely submits an edit gives us little evidence about its use of a handoff."
    )
    b.para(
        f"Qwen4 had 2,560 tokens to generate a response, including any work before the edit. We kept that experiment and tried a direct response with 1,536 tokens. In this setting {w['caps']} of {w['attended']} calls reached the limit. All returned text."
    )
    records = {key: data(key + "-results") for key, _ in NAMES}
    outcomes = []
    for key, name in NAMES:
        for role, condition in ARMS:
            r = records[key]["arms"][role]
            outcomes.append(
                [
                    name if role == "archive" else "",
                    condition,
                    r["allocated"],
                    r["visible"],
                    r["patched"],
                    r["resolved"],
                    f"{100 * r['resolved'] / r['allocated']:.1f}%",
                ]
            )
    b.grid(
        ["Reader", "Packet", "Draws", "Text", "Edit", "Pass", "Rate"],
        outcomes,
        [111, 76, 63, 54, 51, 53, 74],
        align="llrrrrr",
        dy=18.5,
        highlight=(2, 5, 8),
    )
    b.caption(
        "Assigned draws.",
        "Text means a nonempty response. Edit requires a valid set of replacements. Pass requires all checks. The counts include shared identical inputs. All three readers saw the same issue, code windows and earlier information. The prompts used their respective clients’ templates.",
    )
    b.head("The effect of supplying a note")
    rows = []
    for key, name in NAMES[:2]:
        a = records[key]["questions"]
        for role, label in ARMS[:2]:
            v = a["summary_vs_" + role]["resolved"]
            assert v["n"] == 167 and v["alpha"] == 0.025
            rows.append([name, label, diff(v["mean"], 2), ci(v, 2), v["gained"], v["lost"]])
    b.grid(
        ["Reader", "Compared with", "Change", "97.5% interval", "Gains", "Losses"],
        rows,
        [109, 95, 58, 109, 54, 57],
        align="llrrrr",
        dy=18,
    )
    b.caption(
        "Paired changes in points.",
        "Low averages two seeds per job. A gain on both outweighs a loss on only one. Direct uses the first seed. Format, effort and allowance changed together. We cannot attribute a difference between settings to any one of them.",
    )
    b.para(
        "The parser rejected 245 direct responses. The note gained 14 repairs and lost eight against the base. Five of the six net gains came from pairs with an edit on only one side. Against the earlier commit, eleven gains offset eleven losses."
    )
    b.note(
        "Direct is a secondary setting chosen after observing truncation. All 237 distinct edits in that setting and 120 in the first had stable verdicts on recheck. Neither setting tests autonomous tool use."
    )


def limits(b):
    b.page("small-pairs", "Appendix   /   Local inference", "Which attempts changed the score?")
    b.lead(
        "With the original Qwen4 setting, the note gained 12 passes and lost nine across the two seeds. All three extra passes came from comparisons in which only one side supplied a usable edit."
    )
    f = data("reader-flow")
    samples = []
    for key, label in NAMES:
        for role, arm in ARMS[:2]:
            r = f[key]["by_compare"]["summary_vs_" + role]
            g, h = r["gains"], r["losses"]
            samples.append(
                [
                    label,
                    arm,
                    r["n"],
                    r["both_edits"],
                    f"{g[-1]} / {h[-1]}",
                    f"{sum(g[:3])} / {sum(h[:3])}",
                ]
            )
    b.grid(
        ["Reader", "Against", "Pairs", "Two edits", "Split, two", "Split, one"],
        samples,
        [112, 78, 58, 78, 78, 78],
        align="llrrrr",
        dy=19,
    )
    b.caption(
        "Note versus the comparison packet.",
        "One pair is one job and one draw. Two edits counts pairs with applicable edits on both sides. The final columns show gains / losses with two and one applicable edits respectively. They partition the score change. Applicability itself can depend on the note.",
    )
    b.para(
        "In 262 of the 334 low-setting pairs against the base, both sides hit the limit without visible text. Counting only the 26 pairs with two edits would discard most of the population."
    )
    b.head("Change the response setting or draw again")
    tab = []
    for key, label in [("second_vs_first", "New seed"), ("direct_vs_first", "Direct")]:
        for role, condition in ARMS:
            u = f[key][role]
            assert u["n"] == 167
            tab.append(
                [
                    label,
                    condition,
                    sum(u["right"][3:]),
                    sum(u["left"][3:]),
                    sum(u["gains"]),
                    sum(u["losses"]),
                ]
            )
    b.grid(
        ["Comparison", "Packet", "First edits", "New edits", "Gains", "Losses"],
        tab,
        [110, 82, 80, 82, 62, 66],
        align="llrrrr",
        dy=18,
    )
    b.caption(
        "Each row uses 167 jobs.",
        "First is Qwen4 on the first seed at low effort. New seed repeats that configuration. Direct preserves the first seed and order but changes the response settings. Gains and losses refer to complete solutions.",
    )
    b.para(
        "On the base, a second seed replaced six passes with six others. Direct raised applicable edits from 24 to 87, yet solved only one additional job on balance."
    )
    b.para(
        "The note’s gain over the base on the 59 screening jobs was 2.54 points at low effort and zero with direct responses. On the other 108 it was zero and 5.56 points. Excluding SymPy gave 2.78 and 3.33 points."
    )
    b.note(
        "Varying every unclear verdict put the direct note advantage over base between 0.60 and 5.39 points. Sampling uncertainty is larger. The six direct attempts at the two extra edge cases had no applicable edits."
    )
