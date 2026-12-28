"""An unannounced discussion and a separate decision about keeping a note."""

import csv
import json
from collections import Counter

from .layout import (
    DATA,
    DIM,
    HEAVY,
    INK,
    LINE,
    MONO,
    TEAL,
    WARM,
    L,
    R,
    ci,
    data,
    diff,
    link,
    probability,
    rows,
)
from .tickets import amount

LABEL = "Appendix   /   Unannounced issue discussion"
NAMES = {
    "absent": "Neither",
    "preserved": "Note only",
    "available": "File only",
    "linked": "Both",
}
SETTINGS = (
    ("lost", "Add note without file"),
    ("kept", "Add note beside file"),
    ("source", "Add file without note"),
    ("source_with_note", "Add file beside note"),
    ("file", "Swap file for note"),
)


def design(b):
    b.page("unmarked-design", LABEL, "Four copies of the same checkout")
    b.lead(
        "An issue discussion can be accessible without being obvious. We gave every reader the same assignment. This time the instructions identified the issue file and mentioned earlier history. They left the worker to discover any separate comments."
    )
    b.grid(
        ["Copy", "Discussion file", "Linked note", "Scheduled sessions"],
        [
            ["Neither", "Absent", "Absent", 114],
            ["Note only", "Absent", "If written", 109],
            ["File only", "Searchable", "Absent", 114],
            ["Both", "Searchable", "If written", 109],
        ],
        [103, 122, 113, 144],
        align="lllr",
        dy=22,
    )
    b.caption(
        "114 historical repairs.",
        "All four copies include the request, older worklog, production code and Git history. We assigned the same writer’s earlier answer in both note copies. Five of 114 writers abstained. For each, the corresponding comparison reuses its no-note session and contributes an exact zero.",
    )
    b.para(
        "We rebuilt the two Git histories with a neutral import title. The copy without a discussion excludes its blob and the earlier import commit. We kept any text that was already in the issue or older worklog. We searched those materials for overlaps with 485 comments, covering 33,031 earlier documents across the checkouts."
    )
    b.para(
        "The full text of one xarray comment also occurred in two earlier documents. The opening 64 characters of a SymPy comment were in the request. Neither matched the nominated point or proposal. This screen checks for literal traces. A reader may learn the same fact from other words, a test, the implementation or its training."
    )
    b.head("Keep the search opportunity the same")
    b.para(
        "We ran the sessions in shuffled order within each job. Opus could inspect files, search, use restricted Git commands, consult m3m and edit production Python. It could neither execute the code nor access the network. We verified each of 218 offered links by returning the complete note in a separate read on an isolated copy."
    )
    b.note(
        "A check before the session establishes availability. We also measured whether the actual worker saw a complete note, discussion or supporting comment before its first edit attempt. For a worker that attempted no edit the boundary was submission."
    )


def thresholds(b):
    b.page("unmarked-criteria", LABEL, "What is a ten-point change?")
    b.lead(
        "Twelve additional repairs would move 114 assignments by just over ten percentage points. We specified this scale before the repeat because a smaller effect can be hard to separate from variation between fresh attempts."
    )
    b.head("Two chances for the same note to help")
    b.para(
        "The first primary comparison adds the handoff when the file is missing. The second adds it when the file is present. Each gets a 97.5% paired interval and a two-sided exact test. We score the first grade and retain a sensitivity requiring two passes. A separate calculation allows every uncertain grade to take either value."
    )
    b.para(
        "We also compare the two effects within job. A positive interaction means the note helps more when the file is absent. The opposite sign means the advantage is larger with the searchable file. Gains of different sizes can be compatible with the same effect. We report the interval for the difference itself."
    )
    b.grid(
        ["Paired standard deviation", "Quantity", "Shift", "Power"],
        [
            ["35 points", "One note effect", "10 points", "78%"],
            ["35 points", "One note effect", "12.5 points", "94%"],
            ["45 points", "One note effect", "10 points", "54%"],
            ["45 points", "One note effect", "12.5 points", "76%"],
            ["50 points", "Interaction", "15 points", "89%"],
        ],
        [162, 139, 101, 80],
        align="llrr",
        dy=20,
    )
    b.caption(
        "Planning assumptions.",
        "Noncentral t approximation with independent assignments. The interaction uses a descriptive 95% interval. The contribution of a single job can range from minus two to plus two on that scale.",
    )
    b.para(
        "The same methods, issues and projects recur across experiments. We also average project means, omit each project in turn and flip signs by whole project. Those checks ask how much a common repository can drive the answer. Eight projects leave substantial uncertainty about a ninth."
    )
    b.note(
        "Comparing one delivery policy across the new and old checkouts can describe consistency. The sessions, instructions and import titles changed together. A change across studies does not identify the effect of telling a worker where to look."
    )


def masked(b):
    records = [json.loads(z) for z in (DATA / "comment-inventory.jsonl").read_text().splitlines()]
    with (DATA / "comment-judgments.tsv").open() as f:
        cards = list(csv.DictReader(f, delimiter="\t"))
    counts = Counter()
    tools = Counter()
    all_events = []
    globs = 0
    for record, rating in zip(records, cards, strict=True):
        assert int(rating["number"]) == record["number"] and int(rating["card"]) == record["card"]
        events = record["events"]
        all_events.extend(events)
        clipped = [e["tool"] for e in events if e["clipped"]]
        tools.update(clipped)
        globs += set(clipped) == {"Glob"}
        counts[rating["support"], bool(clipped)] += 1
    assert len(all_events) == 481 and len({r["number"] for r in records}) == 22
    assert tools == {"Read": 38, "Grep": 12, "Glob": 12, "Bash": 4} and globs == 3
    assert counts == {
        ("P", True): 31,
        ("P", False): 14,
        ("I", True): 10,
        ("I", False): 3,
        ("N", True): 2,
    }
    b.page("unmarked-gap", LABEL, "What a search result can imply")
    b.lead(
        "How often was an apparent gap just a limitation of our detector? We read the 481 ordinary tool results in the 60 sessions where we knew the timing and found no complete, directly supporting source by the first edit attempt or submission."
    )
    b.para(
        "We kept the later behavior to check and the order of returns, hiding the agent’s text, edits, memory returns, condition labels and grades. The ordinary text could reveal which files existed. The same AI assessor had seen other attempts at these issues. It recorded the readings before opening any new grades."
    )
    b.grid(
        ["Strongest evidence", "Intact log", "Some clipping", "Sessions"],
        [
            [name, counts[k, False], counts[k, True], counts[k, False] + counts[k, True]]
            for k, name in (
                ("D", "Another direct statement"),
                ("P", "Partial support"),
                ("I", "Competing direction only"),
                ("N", "No relevant indication"),
            )
        ],
        [191, 87, 117, 87],
        dy=21,
    )
    b.caption(
        "One reading per session, spanning 22 issues.",
        "A partial clue can coexist with a competing proposal. A complete statement would take precedence. We classify support for the exact choice, which can be narrower than the solution. The new readings leave all strict direct counts unchanged.",
    )
    b.head("Where we drew the line")
    b.para(
        "For "
        + link("https://github.com/sympy/sympy/issues/24153#issuecomment-2560148331", "SymPy 24153")
        + ", the opening request proposed more use of an identity operator. A later message recommended retiring it. The check asks whether constructing one produces a warning. We counted the recommendation as a clue. The discussion leaves the timing of a warning unspecified."
    )
    b.para(
        "For "
        + link("https://github.com/python-attrs/attrs/issues/804", "attrs 804")
        + ", a historical change documents updating a nested object from a dictionary. That contradicts using the dictionary as the replacement value. Seeing a proposal to undo the change upgrades the evidence to a clue. The reader still has to work out what reversing the code does."
    )
    b.note(
        "Clipping concerns the record available for review. It affected 38 file reads, 12 searches, 12 filename listings and four shell returns. In three sessions only a listing was clipped. We still count all 43 flagged sessions in the adverse check. Some returns may omit material in other ways. An intact log is no guarantee of complete search."
    )


def contrasts():
    u = data("unmarked-results")
    assert u["observed"] == u["planned"] == 446 and u["shared"] == 10
    return dict(u["contrasts"], file=data("retention")["compared"])


def interval(x):
    return " to ".join(diff(i) for i in x)


def effects(b, stats):
    grid = []
    for change, name in SETTINGS:
        a = stats[change]
        r = a["observed"]
        assert r["n"] == a["main"]["n"] == 114
        assert r["treated"] - r["base"] == r["wins"] - r["losses"]
        grid.append(
            [
                name,
                r["base"],
                r["treated"],
                r["wins"],
                r["losses"],
                diff(a["main"]["mean"]),
                ci(a["main"]),
            ]
        )
    b.grid(
        ["Change", "From", "To", "Won", "Lost", "Net, pp", "Interval, pp"],
        grid,
        [135, 45, 41, 45, 44, 63, 109],
        dy=23,
        highlight=(0, 1),
    )
    b.caption(
        "114 issues per row.",
        "From and To count repairs passing on the first execution. Won and Lost count changes in the verdict. The first two comparisons have 97.5% paired intervals. The others are descriptive 95% intervals. In the last row readers start with only the discussion file and end with only the note if written. The request, code and earlier history are always present.",
    )


def check_limits(b):
    h = contrasts()
    b.page("unmarked-bounds", LABEL, "How stable is each difference?")
    b.lead(
        "A passing repair is one that fixes the failures and preserves the checks that had passed before. We graded each distinct edit twice on its own issue. One job can contribute to several rows below."
    )
    entries = [*SETTINGS, ("interaction", "Difference of note gains")]
    grid = []
    for key, tag in entries:
        value = h[key]
        assert value["n"] == 114
        grid.append(
            [
                tag,
                diff(value["main"]["mean"]),
                diff(value["double"] / 114),
                interval(value["uncertain"]),
                interval(value["bounded"]),
            ]
        )
    b.grid(
        ["Comparison", "First", "Twice", "Grading range", "Bounded interval"],
        grid,
        [147, 52, 54, 112, 117],
        dy=21,
        highlight=(0, 1),
    )
    b.caption(
        "Percentage points.",
        "Twice requires two passes. The grading range lets each uncertain grade take either value, cancelling shared sessions before assigning extremes. The last column is a sampling interval for independent bounded responses, at 97.5% for the first two rows and 95% for the rest. Difference of note gains subtracts the second row from the first within issue.",
    )
    b.head("How much depends on project size?")
    grid = []
    for key, tag in entries:
        t = h[key]["sensitivity"]
        assert sum(t[q] for q in ("positive", "negative", "tied")) == 8
        grid.append(
            [
                tag,
                t["positive"],
                t["negative"],
                diff(t["equal_weight"]),
                interval([t["drop_min"], t["drop_max"]]),
                probability(t["grouped_tail"]),
            ]
        )
    b.grid(
        ["Comparison", "Up", "Down", "Equal", "Omit one", "Group p"],
        grid,
        [147, 43, 52, 61, 111, 68],
        dy=21,
        highlight=(0, 1),
    )
    b.caption(
        "Eight projects.",
        "Up and Down count projects with positive and negative net changes. Equal averages their eight means. Omit one shows the range of pooled changes dropping each project in turn. Group p flips signs by whole project and gives a two-sided tail area under a symmetry assumption.",
    )
    a, c = [h[k]["main"] for k in ("lost", "kept")]
    b.para(
        f"The two primary exact tests give p values of {probability(a['sign_flip'])} without the file and {probability(c['sign_flip'])} beside it. Each uses a threshold of 0.025 for this study. The common index places these findings alongside the other experiments."
    )
    b.note(
        "SymPy accounts for 61 issues, Hypothesis 22 and traitlets one. Both equal weighting and dropping one project can move the estimate sharply. The project check has few distinct permutations when ties are common."
    )


def subsets(b):
    h = contrasts()
    b.page("unmarked-groups", LABEL, "Which issues supplied the gains?")
    b.lead(
        "We classified discussions by what was on record before the repair. The first four partitions describe the handoff. The last three concern the support for one specific test obligation per repair."
    )
    divisions = [
        [("proposal", "Implementation proposed"), ("no_proposal", "No proposal")],
        [("long", "Long discussion"), ("short", "Short discussion")],
        [("week", "First comment at least a week old"), ("recent", "First comment more recent")],
        [
            ("complete_request", "Writer saw full request"),
            ("clipped", "Writer saw shortened request"),
        ],
        [
            ("evidence_D", "Direct early support"),
            ("evidence_B", "Direct and conflicting"),
            ("evidence_P", "Partial clues"),
            ("evidence_X", "Only contrary evidence"),
        ],
        [
            ("firm", "Direct under narrower reading"),
            ("other_support", "Rest under narrower reading"),
        ],
        [("added", "Direct only after opening"), ("not_added", "Rest under timing rule")],
    ]
    tab = []
    for partition in divisions:
        start = len(tab)
        for tag, title in partition:
            x, y = [h[k]["strata"][tag] for k in ("lost", "kept")]
            assert x["n"] == y["n"]
            tab.append(
                [
                    title,
                    x["n"],
                    x["base"],
                    x["treated"],
                    x["wins"],
                    x["losses"],
                    y["base"],
                    y["treated"],
                    y["wins"],
                    y["losses"],
                ]
            )
        assert sum(r[1] for r in tab[start:]) == 114
    b.grid(
        ["Group", "Jobs", "N", "H", "Up", "Dn", "F", "B", "Up", "Dn"],
        tab,
        [182, 43, 32, 32, 32, 32, 32, 32, 32, 33],
        dy=19.1,
        size=8.95,
        hs=8.2,
        highlight=(0, 4, 8, 12),
    )
    b.caption(
        "Passes by condition and jobs gained or lost.",
        "N carries neither file nor note. H carries the handoff alone. F carries the discussion file alone. B carries both. The first Up and Dn columns compare H with N. The last two compare B with F. Tinted rows help separate the groups.",
    )
    b.para(
        "Long means more than 460 tokens. The week measure starts at the earliest pre-opening comment. The transfer scenarios later in this appendix measure inactivity from the last message. The reader could always inspect the whole issue, even when the writer received a shorter version."
    )
    b.para(
        "The support categories use the behavior selected by digest in the specification audit. Direct includes proposals. The narrower reading excludes judgments marked sensitive to interpretation. Later means the first observed direct support appeared in the pull request or review."
    )
    b.note(
        "These overlapping comparisons are descriptive. The 24 separately calibrated choices can concern a different part of the same change. They use the earlier nominations and a separate executable probe."
    )


def costs(b):
    h = contrasts()
    b.page("unmarked-costs", LABEL, "Who spends the tokens?")
    b.lead(
        "A file can be kept without running the writer. In each handoff policy we charge the original author’s call once per issue, including abstentions. Reusing a note here added no new writer calls to the actual collection."
    )
    x, y = [h[k]["cost"] for k in ("lost", "kept")]
    table = []
    for k, title in (
        ("input", "New input"),
        ("read", "Cache read"),
        ("write", "Cache write"),
        ("output", "Generated"),
        ("raw", "All tokens"),
        ("reference", "Reference units"),
        ("seconds", "Seconds"),
    ):
        p, q = x[k], y[k]
        assert p["author"] == q["author"]
        table.append(
            [
                title,
                *[
                    f"{a:,.0f}"
                    for a in (p["baseline"], p["treated"], q["baseline"], q["treated"], p["author"])
                ],
            ]
        )
    b.grid(
        ["Mean per issue", *NAMES.values(), "Writer"],
        table,
        [113, 76, 76, 76, 70, 71],
        dy=19.6,
        highlight=(4, 5),
    )
    b.caption(
        "Four reader policies and a separate writer.",
        "The first four columns show reader use alone. The time measure includes client and tool overhead. It has no weight in the score. Reference units weight new input, cache read, cache write and generation by 1, 0.1, 1.25 and 5.",
    )
    b.head("How much extra work did a handoff require?")
    tab = []
    cal = data("retention")["calendar"]["all"]["differences"]
    for k, title in (
        ("reference", "Reference"),
        ("fast_cache", "Cheaper reads"),
        ("flat_cache", "Flat input"),
        ("raw", "Equal tokens"),
        ("low_output", "Cheaper output"),
        ("high_output", "Dearer output"),
    ):
        r, s = x[k], y[k]
        change = cal["preserved-available"]["costs"][k]["mean"]
        assert abs(change - (r["treated"] + r["author"] - s["baseline"])) < 0.001
        tab.append(
            [
                title,
                *map(
                    amount,
                    (
                        r["reading"]["mean"],
                        r["all_in"]["mean"],
                        s["reading"]["mean"],
                        s["all_in"]["mean"],
                        change,
                    ),
                ),
            ]
        )
    b.grid(
        ["Weights", "No file", "+ Writer", "With file", "+ Writer", "Swap"],
        tab,
        [114, 73, 75, 76, 75, 69],
        dy=19.1,
        highlight=(0,),
    )
    b.caption(
        "Per assignment, in input equivalents.",
        "Each reader difference adds the handoff. The next column adds writing. Swap replaces the file by the note and includes writing. Alternative weights halve the cache read price, set both cache rates to one, set all weights to one, or set generation to two or ten.",
    )
    r, s, t = (
        x["reference"]["all_in"],
        y["reference"]["all_in"],
        cal["preserved-available"]["costs"]["reference"],
    )
    b.para(
        f"With the writer included, the descriptive paired 95% intervals for the reference change run from {amount(r['lower'])} to {amount(r['upper'])} without the file and {amount(s['lower'])} to {amount(s['upper'])} beside the file. For the swap the interval is {amount(t['lower'])} to {amount(t['upper'])} units."
    )
    b.note(
        "Rounded means can differ by a unit. Simulated prices omit indexing, storage, verification and later maintenance. They describe the recorded cache and tool behavior, without translating subscription use into a cash saving."
    )


CUTS = (
    ("never", "None"),
    ("90d", "90 days"),
    ("30d", "30 days"),
    ("7d", "7 days"),
    ("1d", "1 day"),
    ("all", "All"),
)


def age_policies(b):
    d = data("retention")["calendar"]
    b.page("boundary-policies", LABEL, "When a discussion stops travelling")
    b.lead(
        "Suppose older discussions can fall out of the local checkout. Every issue still has its request. Recent discussions are always kept as files, without notes. What should the team carry across the boundary for the others?"
    )
    b.para(
        "We used the time between the last observed comment or edit and the opening of the repair. Each row applies its policy to the issues at or beyond the stated age. We selected an observed response for each issue from the four copies, keeping the other issues fixed."
    )
    table = []
    for tag, title in CUTS:
        c = d[tag]
        assert all(v["observations"] == 114 for v in c["policies"].values())
        table.append(
            [
                title,
                c["affected"],
                c["projects"],
                c["writers"],
                *[c["policies"][k]["correct"] for k in NAMES],
            ]
        )
    b.grid(
        ["Quiet for", "Issues", "Projects", "Notes", "Neither", "Note only", "File only", "Both"],
        table,
        [76, 52, 57, 50, 62, 66, 63, 56],
        dy=21,
        highlight=(3,),
    )
    b.caption(
        "Passes out of 114 in the last four columns.",
        "Notes counts how often the writer produced a handoff when asked. Holding the file alone leaves every issue with its raw discussion, regardless of cutoff. None and All mean that no issues or all issues reach the boundary.",
    )
    b.head("How much information would move?")
    values = []
    for tag, title in CUTS:
        c = d[tag]
        diff_table = c["differences"]
        retained = [
            diff_table[q] for q in ("available-absent", "preserved-absent", "linked-absent")
        ]
        values.append(
            [
                title,
                f"{c['files']:,}",
                f"{c['notes']:,}",
                *[amount(r["costs"]["reference"]["mean"]) for r in retained],
            ]
        )
    b.grid(
        ["Quiet for", "File text", "Note text", "File only", "Note only", "Both"],
        values,
        [76, 79, 79, 81, 83, 84],
        dy=20,
        highlight=(3,),
    )
    b.caption(
        "Transfer size and inference cost.",
        "Text columns sum reference tokens on affected issues only, using the local tokenizer. The last three columns give the change in mean weighted inference units per job across all 114, compared with carrying neither on affected jobs. We charge for one writer call whenever the policy asks for a note.",
    )
    b.note(
        "The calendar is an illustration. The writer can see all pre-opening comments. We have no evidence that an actual company would remove precisely these discussions or that any remaining team could predict the next repair date. Storage, access restrictions and future changes could all alter the calculation."
    )


def pathplot(b, seq):
    assert [int(x["absent"]) for x in seq] == list(range(115))
    low = min(int(x["lower"]) for x in seq)
    high = max(int(x["upper"]) for x in seq)
    lo = min(0, low // 5 * 5)
    hi = max(5, -(-high // 5) * 5)
    start = L + 27
    end = R - 9
    y0 = b.y + 16
    dy = 167

    def x(j):
        return start + (end - start) * j / 114

    def y(k):
        return y0 + dy * (hi - float(k)) / (hi - lo)

    for k in (lo, 0, hi):
        b.line(start, y(k), end, y(k), INK if k == 0 else LINE, 0.8)
        b.text(start - 8, y(k) + 3, str(k), MONO, 8.8, DIM, "right")
    for j in (0, 19, 40, 55, 75, 95, 114):
        b.text(x(j), y(lo) + 16, j, MONO, 8.6, DIM, "middle")
        b.line(x(j), y(lo) + 1, x(j), y(lo) + 5, DIM, 0.6)
    for k, c, w in (
        ("lower", "#7F969A", 1.0),
        ("upper", "#7F969A", 1.0),
        ("uniform", WARM, 1.7),
        ("ordered", TEAL, 1.7),
    ):
        for i, (a, z) in enumerate(zip(seq, seq[1:])):
            b.line(x(i), y(a[k]), x(i + 1), y(z[k]), c, w)
    for j in (0, 19, 40, 55, 114):
        b.dot(x(j), y(seq[j]["ordered"]), 2.3, TEAL)
    b.text(L, y0 - 4, "Net", HEAVY, 8.1, INK)
    for xp, c, tag in (
        (start, TEAL, "Oldest first"),
        (start + 97, WARM, "Uniform expectation"),
        (start + 229, "#6D848A", "Extreme allocations"),
    ):
        b.line(xp, y(lo) + 37, xp + 17, y(lo) + 37, c, 1.65)
        b.text(xp + 21, y(lo) + 40, tag, HEAVY, 8.1, DIM)
    b.y = y(lo) + 49


def sensitivity(b):
    table = rows("retention")

    def series(assignment, measure="resolved"):
        return [r for r in table if r["grade"] == measure and r["write"] == assignment]

    full, part = series("all"), series("affected")
    b.page("unmarked-calendar", LABEL, "Which files disappear matters")
    b.lead(
        "Suppose we knew exactly how many discussions a team would lose. Could we predict the benefit from writing a handoff on every issue? We can move the same number of omissions between jobs and check what happens."
    )
    pathplot(b, full)
    b.caption(
        "Discussion files missing, from zero to 114.",
        "The vertical axis gives net additional repairs from a note on every job. We compare dropping files in order of inactivity with the average over every possible subset of a given size. The two gray lines show the lowest and highest totals attainable on these exact responses.",
    )
    a, z = full[40], part[40]
    b.para(
        f"For 40 missing files, writing on every job gives {float(a['uniform']):+.1f} net repairs on average under uniform loss and {int(a['ordered']):+} under the age rule. The extremes run from {a['lower']} to {a['upper']}. If we commissioned notes only on the 40 affected issues, the corresponding age result would be {int(z['ordered']):+}, with extremes of {z['lower']} and {z['upper']}."
    )
    b.head("How we computed the extremes")
    b.para(
        "Start with the gain from adding a note with all files present. For each issue take the difference between the note gain without and with its file. To lose 40 files, add the 40 largest differences for the upper edge or the 40 smallest for the lower edge. A second calculation considers both options at each issue and verifies every extreme."
    )
    b.note(
        "This illustration holds other responses fixed. The edges require hindsight, even about which particular attempts passed. They include ordinary variation between draws. They are neither sampling intervals nor attainable strategies. The archive repeats both writer policies under the rule requiring two passes."
    )
