"""Reproducibility, decision chronology and checks on inference."""

from .layout import LIGHT, MONO, TEAL, TW, L, diff, rows


def audit(b):
    b.page("replay", "Appendix   /   Evidence", "Reproducing a comparison")
    b.lead(
        "The evidence archive contains an offline walkthrough and standalone checks. An auditor can recover the outcomes of the controlled jobs from the programs’ observed behavior and the input contracts."
    )
    b.head("Walk through the December assignment")
    b.para(
        "In the extracted directory, ask for Granite’s November handoff and December request. Search for the October approval number. Then inspect the operator’s record of both versions. The missing approval is the one that changes six units to twelve."
    )
    box(
        b,
        [
            "python3 -B review/example.py r032 november",
            "python3 -B review/example.py r032 release",
            "python3 -B review/example.py r032 search --term F3850-159",
            "python3 -B review/example.py r032 approvals",
        ],
    )
    b.para(
        "The walkthrough includes all 1,949 records from this customer portfolio and the original inputs for a second case with complete retention. It checks both against the frozen digests. The task generator can recreate all 192 controlled histories."
    )
    b.head("Check the estimates")
    box(
        b,
        [
            "python3 -B review/check.py",
        ],
    )
    b.para(
        "The checks use the Python standard library to verify file digests and recompute the assigned pairs and core estimates. To inspect only the primary tables, run review/verify.py. For the repairs, these checks start with the recorded test verdicts. Regenerating them requires the external checkouts, inputs and isolated test environments."
    )
    b.head("Investigate the labels")
    b.para(
        "In Releases, choose the two expired approvals, select r032 and follow one field through both sessions. The history view shows a separate exercise in writing, placement and later review on public projects. Public repairs shows the text of earlier notes and links to their sources. Each view uses the case identifiers in the archive."
    )
    b.para(
        "The ratings, evidence locations, input digests and analysis scripts are included. Keep the original files for comparison and rerun the analysis on a copy if you change an assessment."
    )
    b.note(
        "See review/REPLAY.md for the execution map and third-party inputs. Full external datasets, weights, credentials, private conversations and raw client logs remain outside the package. Model outputs can vary across reruns. File digests let a reader check consistency within the package."
    )


def box(b, commands):
    h = 14 * len(commands) + 16
    b.rect(L, b.y, TW, h, LIGHT)
    for j, cmd in enumerate(commands):
        b.text(L + 12, b.y + 16 + 14 * j, cmd, MONO, 9.6, TEAL, limit=TW - 24)
    b.space(h + 10)


def chronology(b):
    b.page("chronology", "Appendix   /   Study conduct", "Which decisions came first?")
    b.lead(
        "We used dated, versioned plans in a private research repository. The project had already run exploratory studies. No external registry or third party certified the sequence of decisions."
    )
    b.head("Before the main outcomes")
    b.para(
        "On December 22 we fixed the native release assignments, effects, grading rules and analysis units before those sessions. We fixed the public repairs before the new local model outputs. The capture and upkeep schedule used a specified subgroup of the native jobs. It was recorded while that collection was running and before any handoff results."
    )
    b.para(
        "We monitored technical completion, budget, missing output, tool permissions and hook operation. The direct-response comparison followed truncation on 11 of the first 12 local reader attempts. We kept the original condition. The Opus reader on the same packets and the file-editing experiment answer separate questions."
    )
    b.para(
        "The host slept for about 20 minutes during collection. Both native archive sessions in progress and the local generation resumed and yielded intact receipts. We retained them. The duration of a session played no part in the score. A separate file timestamp issue was corrected before the inline comparison began."
    )
    b.head("After examining the material")
    b.para(
        "A review of prior changes informed the diagnosis of new API names. Evidence about the current issue motivated a separate triage study. Refused anchors prompted a retry policy. Unit tests missing a sign reversal prompted the documentation check. Those observations shaped the follow-ups. Repeated checks on the same cases provide mechanism evidence with shared sources of error."
    )
    b.para(
        "We reserved the accumulated-store replay, automatic archive join, equivalent inline comments, response coding, extra evaluator inputs and cost scenarios as secondary analyses. Their plans state what was already known. The Click case follows a selected pilot success."
    )
    b.head("Research conduct and interests")
    b.para(
        "The m3m project requested evidence to guide its own product and set the research questions, constraints and priorities. An AI coding assistant designed and executed the study, wrote the analysis and drafted this paper. It also performed the qualitative assessments. There was no second independent rater or external replication."
    )
    b.note(
        "The archive includes protocols, amendments and analysis code. Human review of the qualitative labels, references and model-use disclosures is warranted before submission. We did not train language model weights, test a live deployment or measure the commercial return to m3m."
    )


ROWS = [
    ("A1", "Current vs archive, retained"),
    ("A2", "Current vs archive, expired"),
    ("B", "Current vs old, changed"),
    ("H1", "Capture, inherit vs skip"),
    ("H2", "Upkeep, inherit vs skip"),
    ("S", "Current vs archive join"),
    ("C", "Linked vs inline"),
    ("F", "Earlier releases vs reset"),
    ("local-archive", "Qwen4 vs base"),
    ("local-source", "Qwen4 vs source"),
    ("direct-archive", "Direct vs base"),
    ("direct-source", "Direct vs source"),
    ("strong-archive", "Opus vs base"),
    ("strong-source", "Opus vs source"),
    ("triage-archive", "Triage vs base"),
    ("triage-source", "Triage vs thread"),
]


def bounds(b):
    b.page("bounded", "Appendix   /   Sensitivity", "What survives a joint check?")
    b.para(
        "Two joint intervals exclude zero. Current records helped when approvals expired. Maintained comments beat the linked records. This conservative check divides the 5% error budget across 16 questions. Jobs can recur across questions."
    )
    points = {a["comparison"]: a for a in rows("bounded")}
    assert len(points) == 16
    assert {
        k for k, v in points.items() if float(v["joint_lower"]) > 0 or float(v["joint_upper"]) < 0
    } == {"A2", "C"}

    def rng(r, a, c):
        return f"{diff(float(r[a]))} to {diff(float(r[c]))}"

    items = []
    for code, label in ROWS:
        r = points[code]
        items.append(
            [
                label,
                r["n"],
                diff(float(r["mean"])),
                rng(r, "lower", "upper"),
                rng(r, "joint_lower", "joint_upper"),
                rng(r, "drop_min", "drop_max"),
            ]
        )
    b.grid(
        ["Contrast", "Jobs", "Effect", "Bounded", "Joint", "Omit one"],
        items,
        [137, 33, 44, 89, 89, 90],
        size=8.4,
        hs=8.1,
        dy=18.2,
        highlight=(0, 1, 2),
    )
    b.caption(
        "Points.",
        "The last eight contrasts compare a summary with the indicated alternative. Bounded uses each question’s planned error allocation. Omit one shows the range of point estimates after dropping each domain or project in turn.",
    )
    b.head("Coverage and dependence")
    b.para(
        "For paired changes <i>D</i>, set <i>X</i> = (1 + <i>D</i>) / 2. For a proposed mean <i>m</i> of <i>X</i>, multiply 1 - <i>s</i> + <i>sX</i> / <i>m</i> across jobs. Average over stakes 1/32, 2/32, …, 1. If the mean is at most <i>m</i>, independence and the arithmetic-geometric mean inequality bound each product’s expectation by one. Invert Markov’s inequality [19] and repeat for 1 - <i>X</i>, dividing the error equally."
    )
    b.para(
        "Positive dependence across jobs can invalidate that argument. We also flipped the sign of each whole group’s sum and enumerated the possible totals. This requires independent sign-symmetric groups under the null. With three projects, even perfect agreement gives a two-sided probability of at least 0.25."
    )
    b.note(
        "The evidence file bounded.csv gives all group results and equally weighted estimates. This family excludes the pilot, historical diagnostics and follow-up panels on responsibility, transfer and repeatability."
    )


def expanded(b):
    b.page("expanded-bounds", "Appendix   /   Sensitivity", "Including the later comparisons")
    points = {r["contrast"]: r for r in rows("joint")}
    earlier = {k for k, _ in ROWS}
    other = [
        ("K1", "Assign handoff vs routine, rules found"),
        ("K2", "Name m3m vs assign only, rules found"),
        ("K+", "Assign and name vs routine, export correct"),
        ("M", "Issue handoff vs search, repair correct"),
        ("repeat", "Repeated prompts, difference of effects"),
    ]
    assert len(points) == 21 and earlier | {k for k, _ in other} == points.keys()
    assert {k for k in earlier if points[k]["excludes_zero"] == "1"} == {"A2", "C"}
    b.lead(
        "We widened the original intervals to leave room for five more questions. The two findings that cleared the original joint check still do."
    )

    def table(items):
        lines = []
        for k, name in items:
            r = points[k]
            estimate = diff(float(r["mean"])) if r["complete"] == "1" else "—"
            lines.append([name, r["n"], estimate, diff(float(r["lower"])), diff(float(r["upper"]))])
        b.grid(
            ["Comparison", "Jobs", "Change", "Lower", "Upper"], lines, [237, 43, 70, 66, 66], dy=20
        )

    table(
        [
            ("A1", "Current vs archive, retained"),
            ("A2", "Current vs archive, expired"),
            ("B", "Current vs old, changed"),
            ("C", "Linked vs inline, expired"),
            ("strong-archive", "Earlier commit note vs base, Opus"),
            ("triage-archive", "Discussion note vs base, Opus"),
        ]
    )
    b.caption(
        "Six of the first sixteen.",
        "All twenty-one intervals use the same allocation of 5% divided by 21. We selected these six rows for discussion. The archive gives the entire set in joint.csv.",
    )
    table(other)
    b.caption(
        "Five additional questions.",
        "Units are percentage points. The first two rows ask whether an unopposed correct rule is retrievable. The other three use a binary code grade. For the last row, average three paired changes per task and subtract one group mean from the other. Allocate half of its error budget to each group.",
    )
    b.para(
        "Three distinctions matter. A complete archive left little room for a gain. Updating old records improved the observed score, but this wider interval includes no effect. For earlier commit notes the observed net effect was zero and this interval still admits changes of about ten points in either direction."
    )
    b.note(
        "We set this larger family after seeing the first sixteen results and before reading results from the five further comparisons. The calculation addresses multiplicity for these estimates under job independence. It cannot account for earlier choices of question, shared project dependencies or qualitative coding errors."
    )
