"""The impact of conflicting primary evidence and the cost of acting on it."""

from .layout import ci, data, diff

DISPLAYS = (
    ("Sep · proposed", "sep_proposed"),
    ("Sep · confirmed", "sep_confirmed"),
    ("Nov · proposed", "nov_proposed"),
    ("Nov · confirmed", "nov_confirmed"),
    ("Nov · removed", "remove"),
    ("Nov · repaired", "repair"),
)


def decision(b):
    r = data("supersession-results")
    assert r["calls"] == 3072
    d = r["summaries"]["all"]
    b.page("dates", "12   /   Acting on a handoff", "Which decision governs now?")
    b.lead(
        "A record can be accurate on the day it is checked. How much does a reader rely on that check after a later approval changes the rule?"
    )
    b.para(
        "We gave Qwen4 a note from October and a conflicting worklog entry. In one copy the document dates from September. In another it dates from November. We changed just the dates of the two relevant documents. One of the two rules changes and one stays the same. The newest approval governs."
    )
    b.head("A decision that should change with the date")
    table = []
    for label, k in DISPLAYS:
        a = d["arms"][k]
        states = a["states"]
        table.append(
            [
                label,
                a["resolved"],
                a["stale"],
                a["wrong"] - a["stale"],
                states.get("hold", 0),
                a["n"] - a["form"] - states.get("hold", 0),
            ]
        )
        assert sum(table[-1][1:]) == 512
    b.grid(
        ["Document and note", "Right", "Older", "Other errors", "Hold", "No usable code"],
        table,
        [130, 56, 57, 85, 53, 101],
        dy=21,
        highlight=(1, 3, 5),
    )
    b.caption(
        "512 new histories in each row.",
        "Right passes all 72 probes twice. Older implements both fields exactly as the earlier decision required. Other errors include all other stable programs returning incorrect values of the requested types. We kept every response.",
    )
    b.para(
        "When the note was newer, confirmation raised passes from 24 to 156. With a newer document, the chance of implementing the entire obsolete decision was small under both labels. It rose from two cases to nine. That difference missed the preset statistical threshold."
    )
    b.para(
        "A larger effect appeared elsewhere. With a newer document, confirmation cut passes from 324 to 270. Among the 92 regressions, 35 held, 33 lost the required format and four failed execution or interface checks. The remaining 20 returned well-typed errors."
    )
    b.head("Acting on a conflict")
    b.para(
        "Leaving an obsolete confirmed note in place yielded 270 passes. Removing it yielded 365. Updating it and its citations yielded 399. The repair helped even though the latest approval was visible in search all along."
    )
    b.note(
        "The experiment supplied the two returns directly and checked the records outside the model. It measures the consequence of successful upkeep. It leaves open the chance and cost of doing that work on time."
    )


def analysis(b):
    d = data("supersession-results")["summaries"]["all"]
    b.page("dates-tests", "Appendix   /   Competing approvals", "Do the changes survive pairing?")
    b.lead(
        "One assignment supplied all six responses from a fresh local reader. The seed was fixed within each history. We allocated the primary error budget equally across the three comparisons below."
    )
    table = []
    for label, k in [
        ("Current · passes", "current"),
        ("Old · obsolete", "obsolete"),
        ("Repair · passes", "fix"),
    ]:
        ch = d["changes"][k]
        s = ch["estimate"]
        c = ch["cells"]
        table.append(
            [label, *[c.get(key, 0) for key in ("11", "00", "01", "10")], diff(s["mean"]), ci(s)]
        )
    b.grid(
        ["Change", "Both", "Neither", "New", "Lost", "Points", "98.33% interval"],
        table,
        [128, 47, 61, 44, 47, 55, 100],
        dy=23,
    )
    b.caption(
        "Primary comparisons in percentage points.",
        "New and Lost count gains and losses of the outcome named in each row. The first two comparisons change proposals to confirmed statements. In the second, New means more outdated implementations. The last row corrects the old confirmed note.",
    )
    b.para(
        "The exact two-sided tests among disagreements gave p below .001 for the first and last rows and .065 for the second. The last two contrasts use the same timeline but measure different outcomes. The precision on exact obsolete programs cannot bound how many other errors a conflict might introduce."
    )
    b.head("The same eight domain families")
    table = []
    for label, k in [
        ("Current", "current"),
        ("Old", "obsolete"),
        ("Repair", "fix"),
        ("Remove", "drop"),
        ("Repair vs remove", "keep"),
    ]:
        g = d["changes"][k]["groups"]
        table.append(
            [
                label,
                diff(g["equal_weight"]),
                g["positive"],
                g["negative"],
                g["tied"],
                f"{diff(g['drop_min'])} to {diff(g['drop_max'])}",
                f"{g['grouped_tail']:.4f}",
            ]
        )
    b.grid(
        ["Comparison", "Mean", "Up", "Down", "Tied", "Omit one", "Group p"],
        table,
        [117, 55, 43, 55, 45, 103, 64],
        dy=20,
    )
    b.caption(
        "Percentage points under alternative assumptions.",
        "The mean weights domains equally. Each domain has 64 jobs. The last column flips the signs of all cases in a domain together. The last two rows are secondary contrasts in passes. Removal starts with a confirmed obsolete summary.",
    )
    b.para(
        "In the 512 direct comparisons of repair with removal, 332 passed both ways. A repair gained 67 and lost 33 jobs. Giving each job equal weight put the difference at 6.6 points (95% interval 2.8 to 10.4). Grouping by domain makes that result less secure."
    )
    b.note(
        "No unstable program changed a verdict. For every display, the same jobs passed and the same jobs implemented the earlier contract on the original eight probes and on all 72."
    )


def positions(b):
    d = data("supersession-results")["summaries"]
    b.page(
        "dates-position", "Appendix   /   Competing approvals", "Reading the same facts in reverse"
    )
    b.lead(
        "For each domain the signed documents appeared first on 32 histories and the lookup appeared first on the other 32. We kept this order fixed within a history."
    )
    table = []
    for label, k in DISPLAYS:
        first, second = (d[g]["arms"][k] for g in ("document_first", "summary_first"))
        a = d["all"]["arms"][k]
        table.append(
            [
                label,
                first["resolved"],
                second["resolved"],
                first["states"].get("hold", 0),
                second["states"].get("hold", 0),
                f"{a['input'] / 512:,.0f}",
                f"{a['output'] / 512:.0f}",
            ]
        )
    b.grid(
        ["Display", "Pass D", "Pass L", "Hold D", "Hold L", "Input", "Output"],
        table,
        [125, 59, 59, 61, 61, 58, 59],
        dy=20,
    )
    b.caption(
        "Out of 256 in each order.",
        "D puts documents first. L puts the lookup first, even when it states there are no records. The last two columns give mean token counts across both orders. Each display used a fresh context with up to 512 output tokens.",
    )
    b.para(
        "With the worklog first, a repair beat removal by 32 passes. With the lookup first the margin was two. The two sets of assignments were balanced by design. These are exploratory differences between groups. This reader saw each history in only one order."
    )
    b.head("Could a model follow the date both ways?")
    table = []
    for name, tag in [("Proposed", "proposed"), ("Confirmed", "confirmed")]:
        for label, group in [
            ("All", "all"),
            ("D first", "document_first"),
            ("L first", "summary_first"),
        ]:
            x = d[group]["dates"][tag]["behavior"]
            cells = [
                x.get(s, 0)
                for s in (
                    "summary/document",
                    "document/document",
                    "summary/summary",
                    "document/summary",
                )
            ]
            table.append([name, label, *cells, sum(x.values()) - sum(cells)])
    b.grid(
        ["Tier", "Order", "Follows date", "Always D", "Always L", "Older twice", "Other"],
        table,
        [84, 61, 85, 64, 64, 72, 52],
        dy=18.5,
        align="llrrrrr",
        highlight=(0, 3),
    )
    b.caption(
        "Outcomes paired across dates.",
        "Following the date means implementing the October lookup when the conflicting approval is dated September, and the worklog when it is dated November. Other includes any pair with a stop or an implementation matching neither contract.",
    )
    b.para(
        "With confirmation, 120 of 512 readers passed both ways. Another 85 matched the worklog twice and six matched the lookup twice. A correct program on just one date is weak evidence that the reader used chronology."
    )


def tradeoff(b):
    risk = data("reader-risk")
    b.page("dates-risk", "Appendix   /   Competing approvals", "What does a wrong export cost?")
    b.lead(
        "Correcting the note increased the number of working programs. It also moved some readers from a hold to a bad conversion. A team that can detect the error cheaply may prefer a different policy from one that ships it."
    )
    z = risk["supersession"]["contrasts"]["both"]
    assert z["transitions"]["hold/error"] == 11 and z["transitions"]["correct/error"] == 25
    b.para(
        "Of the 36 holds with the document alone, a matching note turned 20 into working programs and 11 into typed errors. Another 25 of 365 previously correct programs became typed errors. Twenty typed errors became correct. We retain all transitions in the archive."
    )
    table = []
    for label, study, key in [
        ("Opus · confirm", "ratify-opus", "status"),
        ("Qwen4 · confirm", "ratify-qwen", "status"),
        ("Sep · confirm", "supersession", "september"),
        ("Nov · confirm", "supersession", "november"),
        ("Repair", "supersession", "update"),
        ("Remove", "supersession", "delete"),
        ("Repair vs remove", "supersession", "both"),
    ]:
        v = risk[study]["contrasts"][key]
        c = v["changes"]
        table.append(
            [
                label,
                v["n"],
                *[f"{c[m]['total']:+d}" for m in ("solved", "wrong", "hold", "net1", "net5")],
            ]
        )
    b.grid(
        ["Change", "Jobs", "Right", "Wrong", "Holds", "Net ×1", "Net ×5"],
        table,
        [129, 48, 58, 60, 56, 65, 66],
        dy=21,
        highlight=(6,),
    )
    b.caption(
        "Changes in totals, calculated after grading.",
        "The first two rows change an accurate proposal to a confirmation without its primary source. The remaining rows use Qwen4 with conflicting dates. Both repair and removal start with a stale confirmed note. Each net column gives a credit of one per correct program and subtracts the indicated cost per well-typed error. Other results score zero.",
    )
    b.head("How a decision depends on the penalty")
    b.para(
        "With the current documents in hand, the repaired note yielded 34 more correct programs and 27 more typed errors than removal. The equality point is 34 divided by 27, about 1.26. At the observed means, assigning a higher cost to one such error favors removing the obsolete note."
    )
    b.para(
        "Per 100 histories the estimated advantage of repair is 1.4 credits at the lower penalty (paired 95% interval −4.8 to 7.5). At the larger penalty it is −19.7 credits (−38.0 to −1.5). These are illustrative scores. A typed program could still encounter a stronger test before release."
    )
    b.note(
        "No monetary costs or empirical loss ratios enter this comparison. It also treats clarification and format failures alike. The next analysis isolates which field produced the extra errors."
    )
