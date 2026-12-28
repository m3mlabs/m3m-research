"""Second release writer. Separate selection, fidelity, support and later reach."""

import hashlib
import json
from collections import Counter

from .layout import DATA, data, rows

LABEL = "Appendix   /   A second writer at integration"
ACTIONS = ("preserve", "revise")
STORIES = (
    ("hypothesisworks__hypothesis", 2783, (2889,)),
    ("s-knibbs__dataclasses-jsonschema", 86, (92, 93, 104, 105, 110)),
    ("argoproj__argo", 3758, (4643,)),
    ("argoproj__argo", 4643, (4881,)),
)


def plans():
    q = {r["id"]: r for r in map(json.loads, (DATA / "author-plan.jsonl").read_text().splitlines())}
    assert len(q) == 898
    return q


def selected():
    q = plans()
    pairs = [(f"{repo}-{j}", f"{repo}-{old}") for repo, old, seq in STORIES for j in seq]
    assert len(pairs) == 8 and all(q[k]["state"] == "enrolled" for _, k in pairs)
    assert set(pairs[:6]) == {
        (r["id"], r["earlier"]) for r in rows("forecast-cases") if r["status"] == "save"
    }
    return pairs


def design(b):
    b.page("author-plan", LABEL, "Can an earlier writer see the need?")
    q = plans()
    cases = [r for r in rows("inventory") if int(r["calendar"])]
    marked = [r for r in cases if r["assessment"] in ACTIONS]
    chosen = selected()
    assert len(cases) == 3932 and len(marked) == 520
    assert set(chosen) <= {(x["id"], x["earlier"]) for x in marked}
    assert len({r["id"] for r in marked}) == 295 and len({r["earlier"] for r in marked}) == 287
    b.lead(
        "With only nine usable replies, the local experiment gave little information about the quality of a record once an author decided to save. We offered the same decision to a second writer on the same calendar."
    )
    b.para(
        "A fresh Opus session in Claude Code saw a completed release. It had the earlier request, discussion, a test excerpt and a shuffled list of up to eight places to attach a statement. There was no interactive search. We asked it to skip or explain in at most 65 words what holds, why it matters and what to check after a change. A program supplied a release reference."
    )

    def condition(entry):
        if entry["state"] != "enrolled":
            return entry["state"]
        return "same" if entry["payload"] == entry["body"] else "masked"

    body = []
    for value, title in (
        ("same", "Unchanged body"),
        ("masked", "Edited for privacy"),
        ("withheld", "Withheld"),
        ("no_site", "No eligible site"),
    ):
        subset = {k for k, entry in q.items() if condition(entry) == value}
        tallies = Counter(r["assessment"] for r in marked if r["earlier"] in subset)
        body.append(
            [title, len(subset), tallies["preserve"], tallies["revise"], sum(tallies.values())]
        )
    assert [s[1] for s in body] == [131, 713, 23, 31]
    assert [s[-1] for s in body[-2:]] == [11, 6]
    b.grid(
        ["Compared with Qwen4", "Releases", "Keep", "Revisit", "All pairs"],
        body + [["Calendar", 898, 447, 73, 520]],
        [176, 74, 73, 79, 80],
        highlight=(4,),
        dy=21,
    )
    b.caption(
        "All later dependencies identified.",
        "The last three columns count release and job pairs in seven readings. Keep means preserve the earlier distinction. Revisit means there was a reason to reconsider it. A release can supply many such pairs or none.",
    )
    b.para(
        "The privacy screen removed 244 addresses, 948 handles, 1,355 links and 199 long identifiers. It withheld 23 packets on pattern matches, including possible false alarms. All withholding decisions preceded calls. We preserved the original location order and compared the unchanged subset separately."
    )
    b.para(
        "The 520 decisions link 287 earlier integrations to 295 later requests. Our first 411 appear in this set unchanged. Twelve more known decisions lie outside this calendar. The 3,932 assessed pairs represent only part of the 19,398 opportunities for contact in 51 projects."
    )
    b.note(
        "This is a follow-up on the original sample. Both models were explicitly asked whether to save. The effects of model, client, response limits, screening and tokenization cannot be separated from this comparison."
    )


def protocol(b):
    b.page("author-procedure", LABEL, "When does a record count?")
    b.lead(
        "A note can give an accurate explanation and still miss the one distinction a later repair requires. We asked those questions separately and checked the returns last."
    )
    b.head("What could the author support?")
    b.para(
        "We kept the original sample of 256 integrations and added every source of a known later decision, for 460 distinct releases. We rated each valid note in that union against the complete packet the writer saw. We could see the selected location. The card omitted future questions, delivery, the position in the calendar and the sample that qualified the note."
    )
    b.para(
        "A contradiction took priority. Otherwise a material unsupported claim disqualified the note even if its other claims held. A vague hint also fell short. The remaining statements were supported. An accurate description of implemented behavior could pass if it distinguished two plausible choices. Separately we asked whether the chosen lines named or implemented the rule."
    )
    b.head("Would it answer this later question?")
    b.para(
        "With those ratings fixed we compared each saved note to each relevant distinction. We hid the earlier grade and which site was chosen. The text could give away both. We counted a statement only if it supplied the old choice at the necessary level of detail. We checked support for that specific point as well. The strict score requires all claims and the point to hold."
    )
    b.para(
        "For a revision, useful advice might name the boundary that would matter later or ask the reader to check the relevant choice. An instruction to keep it without qualification could preserve an obsolete behavior. Neutral accounts and general cautions earned neither label."
    )
    b.head("What could the next worker see?")
    b.para(
        "Two m3m stores kept identical text at the chosen location or at the first candidate in file order. We allowed one endpoint repair on registration. No one maintained the stores after that. For each new request we replayed reads in fresh copies using the issue search and, separately, the eventual edits. Each probe used the real client. No agent decided where to look or how to act on those returns."
    )
    b.note(
        "Our leading count is the number of later jobs with at least one full, strictly supported return about a choice to keep on explicit line lookup after the issue search. It includes all 952 openings in the denominator, including jobs where the source never entered a store."
    )


def ledger(stem):
    return [json.loads(t) for t in (DATA / (stem + ".jsonl")).read_text().splitlines()]


def contrasting(b):
    b.page("author-configs", LABEL, "Who chose to leave a note?")
    b.lead(
        "Of 844 releases presented to both writers, Opus saved a usable statement on 700. Qwen4 did so on seven. Even on the 131 unchanged requests, the counts were 102 and one."
    )
    jobs = plans()
    opus = {r["id"]: r for r in ledger("author-replies")}
    local = {r["id"]: r for r in rows("forecast-writers")}
    assert list(local) == list(jobs) == list(opus)
    body = []
    for fixed in (False, True):
        ids = [
            k
            for k, r in jobs.items()
            if r["state"] == "enrolled" and (not fixed or r["payload"] == r["body"])
        ]
        for name, which in [("Qwen4", local), ("Opus", opus)]:
            counts = Counter(which[k]["status"] for k in ids)
            body.append(
                [
                    ("Same input" if fixed else "Common") + "   /   " + name,
                    len(ids),
                    counts["skip"],
                    counts["format"],
                    counts["capped"],
                    counts["save"],
                ]
            )
        paired = [k for k in ids if local[k]["status"] == opus[k]["status"] == "save"]
        assert len(paired) == (1 if fixed else 5)
        assert all(int(local[k]["location"]) == opus[k]["location"] for k in paired)
    assert [r[1:] for r in body] == [
        [844, 662, 174, 1, 7],
        [844, 110, 34, 0, 700],
        [131, 100, 30, 0, 1],
        [131, 22, 7, 0, 102],
    ]
    b.grid(
        ["Requests and writer", "Given", "Skip", "Invalid", "Cap", "Save"],
        body,
        [173, 66, 57, 65, 52, 69],
        highlight=(1, 3),
    )
    b.caption(
        "Two configurations, one decision per release.",
        "The last two rows restrict the first two to unchanged request bodies. On five releases both writers saved, on 695 only Opus did and on two only Qwen4 did. Both chose the same location on all five shared saves. Two more Qwen4 saves lie outside the matched set.",
    )
    lengths = ledger("writer-lengths")
    assert len(lengths) == 34 and Counter(x["words"] for x in lengths)[66] == 15
    assert max(x["words"] for x in lengths) == 73
    b.head("What the parser rejected")
    b.para(
        "All 34 rejected Opus replies attempted to save at a valid site. A later check of the original text found 66 to 73 words in every one. Fifteen missed the limit by one word. No alternate spelling recovered a record. The strict parser treated each as absent. It would misrepresent this behavior to call all 144 missing notes deliberate abstentions."
    )
    b.head("What a location choice tells us")
    chosen = [r for r in opus.values() if r["status"] == "save" and r["count"] > 1]
    assert (
        len(chosen),
        sum(r["choice"] == 0 for r in chosen),
        sum(r["location"] == 0 for r in chosen),
    ) == (505, 126, 119)
    assert round(sum(1 / r["count"] for r in chosen), 1) == 135.1
    b.para(
        "Of the 505 Opus saves with a choice of places, 126 used the first displayed candidate. Uniform choice within menus would give 135.1 on average. The first location in original file order was selected 119 times. To measure the consequence of choosing a location we replayed the same words at that first location as well."
    )
    tokens = [sum(v.get(k, 0) for v in opus.values()) for k in ["input", "write", "read", "output"]]
    assert tokens == [1688, 2376663, 0, 223073]
    b.note(
        "Claude Code 2.1.358 reported 1,688 uncached input tokens, 2,376,663 cache writes, zero cache reads and 223,073 output tokens for Opus. Counts include client overhead. No retry was needed. Both writers received an explicit filing decision. This difference cannot establish an effect of scale on voluntary tool use."
    )


def quality(b):
    b.page("author-fidelity", LABEL, "True at the time of writing?")
    b.lead(
        "Of 256 integrations sampled before writing, 198 yielded a note. The packet supported every material claim in 155. The other 43 pointed directly at the behavior they described but failed the support check."
    )
    first = [v for v in rows("author-basis") if v["number"] == v["first"]]
    sample = [v for v in first if int(v["sample"])]
    assert len(first) == 361 and len(sample) == 198
    assert sum(v["detail"] == "direct" for v in first) == 360 and all(
        v["detail"] == "direct" for v in sample
    )
    grades = Counter(x["grade"] for x in sample)
    assert grades == dict(supported=155, exceeds=34, wrong=9)
    sample_keys = sorted(
        plans(), key=lambda k: hashlib.sha256(("integration|" + k).encode()).hexdigest()
    )[:256]
    admissions = Counter(v["status"] for v in ledger("author-replies") if v["id"] in sample_keys)
    assert admissions == dict(save=198, skip=27, format=13, withheld=9, no_site=9)
    b.grid(
        ["One integration per observation", "Count", "Of 256", "Of 198 saves"],
        [
            [label, n, f"{n / 256:.1%}", f"{n / 198:.1%}" if i < 4 else "–"]
            for i, (label, n) in enumerate(
                [
                    ("All claims supported", 155),
                    ("Goes beyond the evidence", 34),
                    ("Contradiction", 9),
                    ("Too vague to guide work", 0),
                    ("Explicit skip", 27),
                    ("Invalid answer", 13),
                    ("Withheld or no location", 18),
                ]
            )
        ],
        [243, 54, 86, 99],
        highlight=(0,),
        dy=19,
    )
    b.caption(
        "First judgment in presentation order.",
        "Nine releases had no location and nine were withheld. For each saved note the assessor saw the full evidence supplied to that author. A claim could be correct elsewhere in the project and still exceed this packet.",
    )
    b.head("A plausible generalization can be wrong")
    b.para(
        "In dprint, a note said that a single identifier kept its parentheses only when it already had them and had surrounding comments. The rule shown to the author also kept parentheses on typed or optional parameters. A writer preserved the motivating comment problem but made the new condition sound exhaustive."
    )
    b.para(
        "The selected location named or implemented the behavior on all 198 sampled saves. The options came from production changes chosen in advance. A direct attachment was easy to find. It provides no independent check on the claim, and a correct location on release day may be far from where someone looks later."
    )
    b.note(
        "Across the larger set enriched for later decisions, 360 of 361 selections were direct and one was nearby. On 32 repeats the same AI assessor agreed on support category 29 times and on location 32 times. Recognition was possible. The additional releases do not contribute to the 256 above."
    )


def formatting(b):
    b.page("author-spaces", LABEL, "The collector erased a space")
    audit = data("writer-spaces")
    assert (audit["all"], audit["changed"]) == (
        {"author": 700, "syntax": 20, "forecast": 9},
        {"author": 4},
    )
    assert [audit[k] for k in ("low", "supported", "high", "sample")] == [153, 155, 156, 198]
    assert audit["affected_sample"] == [51, 126, 198] and audit["affected_pairs"] == [159, 333]
    b.lead(
        "A dprint note showed two spaces before a closing slash in JSX. Two spaces were the bug. Our collector stored one, making the before and after examples indistinguishable."
    )
    b.para(
        "We split replies at whitespace and rejoined the words with single spaces before extracting and storing the reason. A post hoc comparison of the stored and original text found four changed reasons in 700 Opus saves. Each lost one of two adjacent spaces. No reason changed among nine Qwen4 saves or the 20 additional saves admitted under the alternative spelling."
    )
    b.grid(
        ["Release", "Affected example", "First rating", "Later assessment"],
        [
            ["dprint 447", "JSX before a slash", "Wrong", "No nominated pair"],
            ["ESLint 9087", "Two literal spaces", "Outside sample", "No nominated pair"],
            ["Moto 8031", "Validation message", "Supported", "States the rule"],
            ["Serverless 5082", "YAML indentation", "Supported", "Hints at the rule"],
        ],
        [112, 139, 104, 127],
        align="llll",
        dy=24,
        highlight=(0,),
    )
    b.caption(
        "What the researcher actually saw.",
        "In the last two rows the prose also stated the spacing rule. The nominated decisions concerned a prohibition on empty string sets and preserving a service name. Neither depended on the missing space.",
    )
    b.head("Keep the errors attributable")
    b.para(
        "We retained the original judgments because those were the texts offered to the tool. The dprint example is evidence of a collector error. It cannot be attributed to the writer. Assigning all three affected sample notes to failure or to success puts full support between 153 and 156 of 198. The recorded result is 155."
    )
    b.para(
        "For future evaluations, parse the command separately and preserve the exact reason. Compare what the author emitted, what the store accepted and what the reader saw. A check that first folds whitespace at both ends will miss this failure."
    )
    assert sum(audit["withheld"].values()) == 29
    b.note(
        "The offline check reconstructs 700 of 729 replies from disclosed text, word boundaries and command prefixes and verifies their response hashes. The original local receipts also cover 29 withheld texts. See review/writer_spacing.py and paper/writer-spaces.jsonl."
    )


def joins():
    earlier = {r["earlier"]: r for r in rows("author-basis") if r["first"] == r["number"]}
    return [dict(r, basis=earlier[r["earlier"]]["grade"]) for r in rows("author-match")]


def matching(b):
    b.page("author-contrast", LABEL, "Did the note cover the decision?")
    b.lead(
        "Among 447 known reasons to preserve a behavior, the writer left 193 fully supported statements of the relevant choice. They could reach at most 152 jobs even with perfect delivery."
    )
    hits = joins()
    assert (
        len(hits) == 415
        and len({r["earlier"] for r in hits}) == 227
        and len({r["id"] for r in hits}) == 257
    )
    assert all(r["detail"] == "yes" for r in hits if r["grade"] in ("states", "hints"))

    def stats(group):
        seen = [r for r in hits if r["assessment"] == group]
        clear = [r for r in seen if r["grade"] == "states"]
        strict = [r for r in clear if r["basis"] == "supported"]
        return [
            len(seen),
            sum(r["grade"] == "other" for r in seen),
            sum(r["grade"] == "hints" for r in seen),
            len(clear),
            sum(r["basis"] == "exceeds" for r in clear),
            sum(r["basis"] == "wrong" for r in clear),
            len(strict),
            len({r["earlier"] for r in strict}),
            len({r["id"] for r in strict}),
        ]

    keep, revise = map(stats, ACTIONS)
    assert keep == [356, 50, 51, 255, 41, 21, 193, 126, 152] and revise == [
        59,
        21,
        18,
        20,
        4,
        1,
        15,
        14,
        14,
    ]
    labels = [
        "A valid save existed",
        "Other detail",
        "Hint without the choice",
        "States the earlier choice",
        "    Other claims exceed the packet",
        "    A material contradiction elsewhere",
        "    Entire note supported",
        "Distinct releases, strict",
        "Distinct later jobs, strict",
    ]
    b.grid(
        ["Relation of earlier note to later work", "Keep", "Revisit"],
        [["Known pairs", 447, 73]] + list(zip(labels, keep, revise, strict=True)),
        [300, 91, 91],
        highlight=(4, 7),
        dy=18.5,
    )
    b.caption(
        "Read down each column.",
        "Of 520 pairs, 415 had a note. These correspond to 227 earlier releases and 257 jobs. The same wording can state the decisive point for one job and omit it for another. None directly reversed the earlier choice.",
    )
    b.para(
        "Every point we credited had support for that point. But 62 of the 255 keep statements had another material problem. Counting just the supported point raises potential coverage from 43% to 57% of the 447. A reader would need to know which claims to trust."
    )
    b.para(
        "One example comes from Serverless. A change explained why an incorrect Lambda name made a valid subscription look different on deployment. A later failure came from assuming the wrong AWS partition in that same comparison. The note locates the risk but does not identify the partition assumption."
    )
    b.note(
        "The same AI assessor revisited 52 pairs after the first reading in another order and agreed on all classifications. Both readings were close in time. The result measures consistency in this procedure and offers no independent check on errors in the interpretation of the earlier rule."
    )


def sensitivity(b):
    b.page("author-intent", LABEL, "What could the filing test miss?")
    middle = {(r["writer"], r["target"]): r for r in rows("author-intent") if r["horizon"] == "5"}
    strict = middle["opus", "preserve"]
    assert [
        int(strict[k])
        for k in ("n", "unknown", "assessed", "uncertain_saved", "uncertain_other", "to_positive")
    ] == [680, 615, 1040, 454, 80, 12]
    b.lead(
        "Of 112 releases with a known rule to preserve in the next five openings, 25 had no valid note from Opus. On 17 it declined. On eight it tried to save but used too many words."
    )
    b.head("Count the attempt")
    b.para(
        "After seeing the format failures, we repeated the selection calculation crediting every attempted save. This increases the number of selections in those projects, so the uniform comparison has to change too. No additional text went into a store."
    )
    cells = []
    for k, name in [("preserve", "Keep"), ("revise", "Revisit")]:
        for w, mode in [("opus", "Accepted"), ("intent", "Attempt")]:
            t = middle[w, k]
            cells.append(
                [
                    name + "   /   " + mode,
                    t["saved"],
                    t["positive"],
                    t["actual"],
                    f"{float(t['random']):.1f}",
                    f"{t['lower']}–{t['upper']}",
                ]
            )
    assert [r[3] for r in cells] == ["87", "95", "24", "26"]
    b.grid(
        ["Selection", "Chosen", "Known", "Covered", "Draw", "Middle 95%"],
        cells,
        [141, 58, 67, 72, 65, 79],
        dy=20,
        highlight=(1, 3),
    )
    b.caption(
        "Releases at five later openings.",
        "Draw gives the expected number of known sources covered when sampling the same count of releases within each project. Increasing the word allowance could narrow the observed gap. It does not show whether the rejected statements would have helped.",
    )
    b.head("Allow an overlooked decision")
    b.para(
        "Only 1,040 of 3,400 pairs in these five openings were assessed. For 615 of 680 releases at least one pair was missing. Among releases with no known rule to keep, 454 saved and 80 unsaved releases had a gap. Those gaps prevent treating an unmarked release as a true negative."
    )
    b.para(
        "Each newly identified source would raise the uniform reference by the fraction saved in its project. It raises actual coverage by one only if it was saved. Twelve overlooked sources among saves in the most favorable projects would move the observed count above the uniform mean. Allowing every unresolved source either classification puts the gap between −65.6 and +62.4 releases."
    )
    b.note(
        "Post hoc bounds hold earlier judgments fixed. A source with a known use cannot score twice. The endpoints are extreme assignments of missing evidence. See paper/author-intent.csv for all three horizons and review/writer_intent.py for the arithmetic."
    )


def budgets():
    source = rows("author-budget")
    assert len(source) == 24
    for r in source:
        assert int(r["lower"]) <= int(r["actual"]) <= int(r["upper"])
    return {(r["writer"], r["target"], int(r["horizon"]), r["match"]): r for r in source}


def selection(b):
    b.page("author-budget", LABEL, "Which changes will matter next?")
    d = budgets()
    mid = d["opus", "preserve", 5, "project"]
    assert [
        int(mid[k]) for k in ("n", "groups", "positive", "saved", "actual", "simple", "possible")
    ] == [680, 40, 112, 566, 87, 90, 110]
    b.lead(
        "Opus left a note on 87 of the 112 releases we know mattered to a later decision in the next five openings. Even a writer filing at random in each project would average about 92 at that volume."
    )
    b.para(
        "We counted a release once if a later issue needed to preserve a choice. We counted it separately if a later issue needed to revisit one. The writer got credit for any valid save on such a release. This tests the decision to file, before checking what the note said or whether it came back."
    )
    tab = []
    for target, label in zip(ACTIONS, ("Keep", "Revisit"), strict=True):
        for horizon in (1, 5, 10):
            t = d["opus", target, horizon, "project"]
            tab.append(
                [
                    f"{label}    /    {horizon}",
                    t["n"],
                    t["saved"],
                    t["positive"],
                    t["actual"],
                    f"{float(t['random']):.1f}",
                    f"{t['lower']}–{t['upper']}",
                    t["simple"],
                    t["possible"],
                ]
            )
    b.grid(
        ["Need  /  Jobs", "N", "Filed", "Known", "Hit", "Draw", "95% span", "Wide", "Max"],
        tab,
        [92, 41, 49, 54, 40, 48, 68, 46, 44],
        highlight=(1, 4),
        dy=21,
    )
    b.caption(
        "Releases with enough follow-up.",
        "N counts earlier releases in the common writer sample with one, five or ten later openings in that project. Hit counts known sources covered. The maximum assumes the writer knows every later use but must keep each project’s filing budget.",
    )
    b.head("Three ways to spend the same budget")
    b.para(
        "For the middle horizon we could compare 680 releases across 40 projects. Each draw took as many releases in a project as Opus filed there, uniformly without replacement. We combined the exact distributions across projects. The table shows the mean and central 95% of these draws. Those ranges describe this calendar alone."
    )
    b.para(
        "The wide rule took releases offering more locations first, breaking ties by the number of events through integration and then by identifier. This offline rule knew the budgets and every eligible release. It covered 90 sources to keep and 28 to revisit in the middle comparison."
    )
    b.para(
        "Opus covered all fourteen sources that the very next assignment would need to revisit. The wide rule covered all fourteen too. Coverage alone says little about whether the reader would recognize a boundary or carry an obsolete rule forward."
    )
    b.note(
        "We chose the middle horizon before running Opus. The release sets shrink as the horizon increases. A smaller count at ten openings need not mean that a choice ceased to matter. We compare against known judgments and can miss uses that no one assessed."
    )


def opportunity(b):
    b.page("author-opportunities", LABEL, "How much choice was there?")
    d = budgets()
    b.lead(
        "At five openings Qwen4 filed on only five releases. A draw with the same project budgets could vary the selection on just 123 of the 680 releases. Opus left room for a choice on 614."
    )
    b.para(
        "If a writer selects all or none of a group, a draw at the same volume must make that selection too. We call the rest flexible. First we grouped by project. Then we also separated releases that offered a single site from those with two or more sites."
    )
    tab = []
    for w, name in (("qwen", "Qwen4"), ("opus", "Opus")):
        for h in (1, 5, 10):

            def row(k, m):
                return d[w, k, h, m]

            lead = row("preserve", "project")
            second = row("preserve", "sites")
            cells = [f"{name}   /   {h}", lead["saved"], lead["flexible"], second["flexible"]]
            for target in ACTIONS:
                g, s = row(target, "project"), row(target, "sites")
                cells.extend(
                    [g["actual"], f"{float(g['random']):.1f}", f"{float(s['random']):.1f}"]
                )
            tab.append(cells)
    assert [v[2] for v in tab] == ["175", "123", "48", "775", "614", "482"]
    b.grid(
        [
            "Author / Jobs",
            "Filed",
            "Flex",
            "+Site",
            "Keep",
            "Draw",
            "+Site",
            "Revise",
            "Draw",
            "+Site",
        ],
        tab,
        [90, 41, 40, 41, 44, 45, 42, 52, 45, 42],
        dy=21,
        highlight=(1, 4),
    )
    b.caption(
        "One row per writer and horizon.",
        "Flex counts releases in flexible groups. The first +Site counts flexible releases after also matching the site menu. Keep and Revise give the observed hits. Each adjacent pair gives the expected hits with project matching, then adding site matching.",
    )
    b.head("Volume explains much of the coverage")
    b.para(
        "Qwen4 covered two known sources to keep in five openings. Even with hindsight, its project budgets allowed at most five. Opus could cover 110 at its own budgets. The request text differed on 713 releases, and the authors also had different clients and output limits. Neither volume identifies a model effect."
    )
    b.para(
        "Within menu groups the average draw for Opus at five openings covered 92.0 sources to keep, close to 91.8 with project matching alone. The corresponding counts on sources to revisit were 25.9 and 25.3."
    )
    b.para(
        "Across both writers, three horizons, two kinds of later need and two matching rules, every count fell within the central 95% of reference draws. The comparisons share releases. They offer little positive evidence of targeting. They cannot establish that either author chose at random."
    )
    b.note(
        "The underlying release and control tables are paper/author-horizons.csv and paper/author-budget.csv. The menu comparison holds fixed one site versus more than one. It does not match the precise number of sites."
    )


def complete(b):
    b.page("author-control", LABEL, "A test with every lead assessed")
    raw = rows("author-routes")
    assert len(raw) == 54 and all(
        int(r["lower"]) <= int(r["actual"]) <= int(r["upper"]) for r in raw
    )
    middle = [r for r in raw if r["writer"] == "opus" and r["horizon"] == "5"]
    assert all(r["union_mismatched"] == "6" and r["unclear"] == "0" for r in middle)
    assert [int(r["actual"]) for r in middle] == [257, 67, 16, 67, 16, 24, 10, 3, 0]
    b.lead(
        "We can avoid guessing about the unexamined pairs by asking a narrower question. Which releases would lead to a useful source on the three files chosen by searching with the next issue?"
    )
    b.para(
        "We had inspected every lead on those files from prior registrations, first-parent file history and an m3m store with pointers on the eligible sites. Across five openings per release, this gave 677 pairs. We knew which carried a decision. A release outside these leads could still matter elsewhere."
    )
    labels = [
        "Any lead",
        "Keep",
        "Revisit",
        "Keep within leads",
        "Revisit within leads",
        "Lookup, keep",
        "Lookup, revisit",
        "Extra, keep",
        "Extra, revisit",
    ]
    assert middle[0]["pairs"] == "677" and middle[1]["file_actual"] == "66"
    b.grid(
        ["Target", "Pool", "Sources", "Opus", "Draw", "95% span", "Wide"],
        [
            [
                name,
                r["n"],
                r["positive"],
                r["actual"],
                f"{float(r['random']):.1f}",
                f"{r['lower']}–{r['upper']}",
                r["simple"],
            ]
            for name, r in zip(labels, middle, strict=True)
        ],
        [140, 50, 65, 54, 50, 71, 52],
        dy=18.5,
        highlight=(1, 5, 7),
    )
    b.caption(
        "Same project volumes within each pool.",
        "Lookup uses explicit queries at the three regions in the mechanical store. Extra excludes earlier hits in discussions, references, attribution and recent file history. Within leads redraws only among releases with a lead, using hindsight. No result here depends on what Opus wrote or where it put the note.",
    )
    b.para(
        "Opus chose 257 of the 305 releases that would surface. A uniform draw would average 257.2. Restricting the count to sources of a rule to keep yielded 67 against 70.2. Using the file comparison’s own priority among older readings changed six judgments and yielded 66 against 69.4."
    )
    b.para(
        "Qwen4 picked one of the 305 and it was a source to keep. Every count for both writers at one, five and ten openings fell within its reference range. The practical limit on the extra route here is striking. Only three releases could add a known rule to keep at these locations beyond the short search."
    )
    b.note(
        "We chose this diagnostic after seeing the filing counts. The wider file comparison includes 2,522 assessed pairs across the calendar. No call in the 677 used here was marked uncertain. See paper/author-routes.csv for all 54 overlapping comparisons."
    )
