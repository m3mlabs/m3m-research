"""A visual introduction to the experiments, built from the same study ledgers."""

from collections import Counter, defaultdict
from pathlib import Path

from .layout import (
    BOLD,
    HEAVY,
    LINE,
    MONO,
    ROOT,
    SANS,
    SERIF,
    TEAL,
    WHITE,
    Book,
    H,
    data,
    link,
    rows,
)

LEFT, RIGHT = 54, 558
WIDTH = RIGHT - LEFT
PAPER = "#FBFAF5"
CREAM = "#F2EEE3"
SEA = "#00685D"
DEEP = "#102D39"
MINT = "#B5E8D5"
PALE = "#E0F1E9"
SLATE = "#47616A"
RUST = "#AC4327"
GOLD = "#FDCA7F"
BRASS = "#905117"


class Guide(Book):
    def __init__(self, path):
        super().__init__(Path(path))
        self.pdf.setTitle("What should a coding agent remember? | An illustrated guide")
        self.pdf.setSubject(
            "What we learned from search, expiry and handoffs between coding agents"
        )
        self.pdf.setAuthor("m3m | Research brief")
        self.pdf.setCreator("m3m | Software engineering research")
        self.wants = set()
        self.verbose = False

    def start(self, code, section, title, *, dark=False):
        if self.p:
            self.end()
        self.p += 1
        self.y = 0
        self.pages[code] = self.p
        assert code not in self.links
        self.pdf.bookmarkPage(code)
        self.links.add(code)
        self.pdf.addOutlineEntry(title, code, level=0)
        self.rect(0, 0, 612, H, DEEP if dark else PAPER)
        alt, rule = (MINT, "#487177") if dark else (TEAL, "#BACDC8")
        main = WHITE if dark else DEEP
        self.text(LEFT, 42, "m3m", HEAVY, 14, main)
        self.text(102, 42, "RESEARCH", HEAVY, 8.35, alt, track=1.27)
        self.text(RIGHT, 42, section.upper(), HEAVY, 8.5, alt, "right", track=0.98)
        self.line(LEFT, 56, RIGHT, 56, rule, 0.75)
        self.line(LEFT, 785, RIGHT, 785, rule, 0.75)
        if dark:
            self.text(LEFT, 805, "DECEMBER 2026", HEAVY, 8.6, alt, track=0.86)
        else:
            self.jump(LEFT, 805, "INDEX", "index", color=SEA)
            self.text(106, 805, "What should a coding agent remember?", SANS, 8.65, SLATE)
        self.text(RIGHT, 805, f"{self.p:02}", MONO, 10.75, main, "right")
        if not dark:
            self.text(LEFT - 1, 114, title, BOLD, 30, DEEP, limit=WIDTH)

    def jump(self, x, y, text, key, *, color=SEA):
        self.text(x, y, text, HEAVY, 8.25, color, track=0.45, limit=183)
        self.wants.add(key)
        self.pdf.linkRect(
            text, key, (x - 2, H - y - 5, x + max(46, len(text) * 5.85), H - y + 12), thickness=0
        )

    def copy(
        self,
        t,
        top,
        bottom,
        *,
        x=LEFT,
        w=WIDTH,
        fs=13.6,
        dy=18.25,
        color=DEEP,
        face=SERIF,
    ):
        h = self.para(t, x=x, w=w, y=top, size=fs, font=face, color=color, leading=dy)
        if top + h > bottom + 0.15:
            self.overs.append((self.p, "text", top, round(top + h - bottom, 2), t[:64]))
        return top + h

    def small(self, t, top, bottom, *, x=LEFT, w=WIDTH, fs=9.5, dy=13.8, color=SLATE):
        return self.copy(t, top, bottom, x=x, w=w, fs=fs, dy=dy, color=color, face=SANS)

    def kicker(self, x, y, label, *, color=SEA, limit=WIDTH):
        self.text(x, y, label.upper(), HEAVY, 8.7, color, track=1.12, limit=limit)

    def sub(self, y, title, *, x=LEFT, w=WIDTH):
        self.text(x, y, title, BOLD, 19.5, DEEP, limit=w)

    def source(self, text):
        self.line(LEFT, 708, RIGHT, 708, "#BACDC8")
        self.small(text, 717, 773, fs=9.15, dy=13.45)

    def end(self):
        self.pdf.showPage()


def tiles(b):
    d = defaultdict(dict)
    for r in rows("merge-sessions"):
        assert r["arm"] not in d[r["id"]]
        d[r["id"]][r["arm"]] = r
    by = defaultdict(list)
    counts = Counter()
    for key, pair in sorted(d.items()):
        first, second = pair["files"], pair["both"]
        assert first["files"] == second["files"]
        f, s = int(first["resolved"]), int(second["resolved"])
        assert s >= f and bool(f) == bool(int(first["files"]))
        by[first["domain"]].append((key, f + s))
        counts[f + s] += 1
    assert counts == {0: 5, 1: 10, 2: 49} and len(by) == 8

    def tile(x, y, t):
        b.rect(x, y, 16, 16, ["#32505D", GOLD, MINT][t])
        if t == 0:
            b.line(x + 4, y + 8, x + 12, y + 8, WHITE, 1.25)
        if t == 1:
            b.line(x + 4, y + 8, x + 12, y + 8, DEEP, 1.55)
            b.line(x + 8, y + 4, x + 8, y + 12, DEEP, 1.55)

    for i, (domain, items) in enumerate(sorted(by.items())):
        assert len(items) == 8
        y = 360 + i * 23
        b.text(LEFT, y + 11.2, domain.title(), SANS, 10, WHITE, limit=73)
        for j, (_, t) in enumerate(items):
            tile(131 + j * 23, y, t)
    b.line(338, 355, 338, 540, "#47717A")
    for i, (t, label, detail) in enumerate(
        [
            (2, "49 passed either way", "A file carried both decisions."),
            (1, "10 gained a pass", "Only the store carried them."),
            (0, "5 failed either way", "The next worker held release."),
        ]
    ):
        y = 365 + i * 64
        tile(360, y, t)
        b.text(386, y + 12, label, HEAVY, 11.65, WHITE, limit=172)
        b.text(360, y + 33, detail, SANS, 9.9, "#D5EAE7", limit=196)


def index(b):
    b.start("index", "Illustrated findings", "What should a coding agent remember?", dark=True)
    b.text(LEFT - 2, 125, "What should a coding", BOLD, 47, WHITE, limit=WIDTH)
    b.text(LEFT - 2, 174, "agent remember?", BOLD, 47, MINT, limit=WIDTH)
    b.copy(
        "An agent knows six customer rules. Two approvals will disappear before the next release. We asked the agent to leave a handoff. Two fresh agents could search any files it left. One also inherited its code-linked notes in m3m.",
        203,
        290,
        fs=16.25,
        dy=21.3,
        color=WHITE,
    )
    b.line(LEFT, 303, RIGHT, 303, "#487177")
    b.kicker(LEFT, 327, "64 paired releases", color=MINT)
    b.text(RIGHT, 327, "One square per job, grouped by application", SANS, 9.6, "#D5EAE7", "right")
    tiles(b)
    b.copy(
        "Copying the notes raised correct releases from 49 to 59. <b>All ten gains came where the writer left no handoff file.</b> We designed these jobs to study information loss. In real projects with searchable history, the gains were harder to repeat.",
        569,
        651,
        fs=15.2,
        dy=20.1,
        color=WHITE,
    )
    b.line(LEFT, 665, RIGHT, 665, "#487177")
    assert len(NAV) <= 15
    pitch = 19.8 if len(NAV) > 12 else 23
    for i, (num, label, code) in enumerate(NAV):
        row, col = divmod(i, 3)
        b.jump(LEFT + col * 172, 685 + row * pitch, f"{num:02}   {label}", code, color=MINT)
    b.text(
        LEFT,
        779,
        "AI-led study for m3m. Working paper awaiting independent review.",
        SANS,
        9.55,
        "#D5EAE7",
    )


def sympy(b):
    b.start("real", "Public history   /   SymPy", "A decision hidden in a minus sign")
    repo = "https://github.com/sympy/sympy/"
    b.copy(
        f"In an {link(repo + 'issues/25035#issuecomment-1500201808', 'April 2023 discussion')}, a SymPy contributor proposed a rule. Positive force pushes two endpoints apart. What happens when the next engineer models a muscle, which pulls them together?",
        139,
        202,
        fs=15.45,
        dy=20.6,
    )
    b.line(LEFT, 240, RIGHT, 240, "#B5C9C5", 1.2)
    for x, when, tag, path in [
        (LEFT, "21 APR 2023", "Convention adopted", "25071"),
        (225, "22 AUG 2023", "Muscle model added", "25567"),
        (395, "11 OCT 2023", "Examples added", "25744"),
    ]:
        b.kicker(x, 228, when)
        b.dot(x + 3, 240, 3.4, SEA)
        b.small(link(repo + "pull/" + path, tag), 250, 268, x=x, w=161, fs=10.3)
    b.copy(
        "The next engineer put a minus sign in a different module 160 changes later. We removed that one sign on a copy of the accepted code. With a positive tension, both forces reversed.",
        293,
        350,
    )
    b.rect(LEFT, 363, WIDTH, 118, CREAM)
    for x, d, tag, eq in [
        (LEFT, 1, "As shipped", "force = −tension"),
        (LEFT + 259, -1, "Our edit", "force = +tension"),
    ]:
        tone = SEA if d == 1 else RUST
        b.kicker(x + 18, 386, tag, color=tone)
        b.text(x + 18, 412, eq, MONO, 12.4, DEEP)
        a, z, y = x + 62, x + 184, 446
        b.line(a, y, z, y, "#B3B7AE", 2)
        for start, way in [(a, d), (z, -d)]:
            end = start + way * 38
            b.line(start, y, end, y, tone, 2.8)
            for slope in (-7, 7):
                b.line(end, y, end - 8 * way, y + slope, tone, 2.8)
            b.dot(start, y, 4.35, DEEP)
    b.line(306, 376, 306, 468, "#C5C8BD")
    b.sub(520, "What would a green test run tell the engineer?")
    b.copy(
        "All 307 executed tests in the four biomechanics test files passed with either sign in August. So did all 350 in our December 2026 checkout. Two executable examples in the documentation caught the error in October 2023 and again three years later.",
        534,
        598,
    )
    b.copy(
        "<b>The original implementation was correct.</b> This experiment shows why knowing which decision and which check belong together can matter. The parent library also documented the rule. A good search could have recovered it.",
        626,
        694,
    )
    b.source(
        "<b>What we measured.</b> We tested each state twice. Counts exclude skipped tests. Links open the maintainer discussion and changes. We identified the case retrospectively. It establishes a dependency across files. Testing whether a handoff changes a worker’s behavior requires a separate comparison."
    )


def preservation(b):
    b.start("preserve", "Controlled releases   /   Evidence", "Can a better search do the job?")
    b.copy(
        "For each of 192 generated customers, we asked a coding agent to implement six conversions in Python. One customer counts a carton as twelve units. Another might count it as six. We randomized the policies so the code alone could never settle the question.",
        137,
        219,
        fs=15.2,
        dy=20.2,
    )
    b.kicker(LEFT, 249, "Correct releases in paired sessions")
    b.text(RIGHT, 249, "Six conversions required", SANS, 9.2, SLATE, "right")
    b.line(LEFT, 261, RIGHT, 261, DEEP)
    tally = Counter((s["lapse"], s["arm"]) for s in rows("sessions") if s["resolved"] == "1")
    for i, (tag, n, before, after) in enumerate(
        [
            ("All six in the archive", 128, 128, 128),
            ("Two approvals lost", 64, 0, 55),
        ]
    ):
        top = 261 + i * 85
        b.text(LEFT, top + 34, tag, BOLD, 14.6, DEEP, limit=153)
        b.text(LEFT, top + 54, f"{n} paired jobs", SANS, 9.35, SLATE)
        b.line(LEFT, top + 85, RIGHT, top + 85, LINE if not i else DEEP)
        for j, (label, arm, v, color) in enumerate(
            [
                ("Search", "archive", before, "#405F6D"),
                ("+ Current records", "current", after, SEA),
            ]
        ):
            assert tally[str(i), arm] == v
            y = top + 27 + j * 29
            b.text(211, y + 3, label, HEAVY, 9.5, color, limit=89)
            b.rect(310, y - 6, 182, 12, "#DFE4DF")
            if v:
                b.rect(310, y - 6, 182 * v / n, 12, color)
            else:
                b.line(310, y - 6, 310, y + 6, color, 1.5)
            b.text(RIGHT, y + 3.5, f"{v} / {n}", MONO, 10.4, DEEP, "right", limit=62)
    b.small(
        "Both sessions could search files and Git, run checks and use m3m. One store had six extra decisions linked to code. We split jobs evenly between Astra in Codex and Opus in Claude Code. Each pair used the same client at medium effort, in fresh sessions without a countdown.",
        444,
        505,
    )
    b.sub(531, "When all the information was there")
    b.copy(
        "Only 216 of 768 approvals appeared in the initial three search hits per task. Workers got every conversion right anyway. Joining three customer names cut the median full archive of 186,104 tokens to just 479 tokens of relevant text.",
        543,
        601,
    )
    b.sub(635, "When a decision disappeared")
    b.copy(
        "The remaining checkout and archive were identical under all four possible combinations of the two lost decisions. Every search-only worker flagged uncertainty. Forty-three explicitly asked for help. No owner was available to answer.",
        646,
        704,
    )
    b.source(
        "<b>Scope.</b> Each candidate faced eight hidden inputs. Another 64 left every grade unchanged. Current records enabled 31 of 32 Astra jobs and 24 of 32 Opus jobs after expiry. If every direct request for help had resolved a failed job on each side, the gap would shrink from 86 to 25 percentage points."
    )


def stale(b):
    b.start("stale", "Controlled releases   /   Upkeep", "Two ways to finish with zero passes")
    b.copy(
        "A plausible old rule can be more dangerous than a gap. On 32 of the jobs with missing approvals, we also left July’s guidance in place. Then we put back the original repository tests and checked what they would have accepted.",
        137,
        220,
        fs=15.4,
        dy=20.55,
    )
    b.rect(LEFT, 229, WIDTH, 81, CREAM)
    b.kicker(LEFT + 15, 252, "Venture   /   tracking label for input 42", color=BRASS)
    for i, (label, answer, tone) in enumerate(
        [("July", "LP-000042", RUST), ("October", "PK00000042", SEA)]
    ):
        x = LEFT + 15 + i * 239
        b.text(x, 286, label, HEAVY, 11.3, DEEP)
        b.text(x + 74, 286, answer, MONO, 16.8, tone)
    b.sub(355, "Which releases would the original tests accept?")
    outcomes = [("Correct", SEA), ("Wrong but accepted", RUST), ("Stopped", SLATE)]
    for i, (txt, c) in enumerate(outcomes):
        b.text(291 + i * 111, 386, txt, HEAVY, 9.1, c, "middle", limit=106)
    for i, (tag, numbers) in enumerate(
        [
            ("Archive alone", (0, 5, 27)),
            ("Archive + July guidance", (0, 29, 3)),
            ("Archive + October guidance", (26, 4, 2)),
        ]
    ):
        y = 398 + i * 44
        b.line(LEFT, y, RIGHT, y, DEEP if i == 0 else LINE)
        b.text(LEFT, y + 27, tag, BOLD, 13.8, DEEP, limit=181)
        for j, num in enumerate(numbers):
            x = 291 + j * 111
            b.text(x, y + 22, num, MONO, 13.4, outcomes[j][1], "middle")
            b.rect(x - 42, y + 28, 84, 4, "#E0E5E1")
            if num:
                b.rect(x - 42, y + 28, num * 84 / 32, 4, outcomes[j][1])
    b.line(LEFT, 530, RIGHT, 530, DEEP)
    b.copy(
        "The first two groups tied on correct releases. The old records turned <b>24 stops into accepted errors</b>. No job moved the other way. Twenty-seven workers implemented five current decisions and one obsolete one.",
        548,
        610,
    )
    b.copy(
        "The same risk was hard to see when the source survived. On 64 jobs with a full archive, workers completed all 64 under every version of the guidance. They could check the original approval.",
        630,
        695,
    )
    b.source(
        "<b>A replay after grading.</b> A stop fails an original check. An accepted error passes the original tests and fails our hidden contract. We ran the restored checks twice. These are potential errors under automatic acceptance. No customer received an export. The 32 jobs recur on page 3."
    )


NAV = [
    (2, "One minus sign", "real"),
    (3, "Limits of search", "preserve"),
    (4, "Stale advice", "stale"),
    (5, "Writer instructions", "writers"),
    (6, "Files and links", "files"),
    (7, "Public repairs", "repairs"),
    (8, "Issue discussions", "path"),
    (9, "Missing discussion", "copies"),
    (10, "Other conversations", "meetings"),
    (11, "Notes across releases", "earlier"),
    (12, "Acting on evidence", "action"),
    (13, "Conflicting rules", "source"),
    (14, "Accepted examples", "example"),
    (15, "Where to invest", "decide"),
]


def writers(b):
    b.start("writers", "Controlled releases   /   Capture", "What does the first agent save?")
    b.copy(
        "Before the approvals expired, an Opus worker built an input validator. It saw the conversions but only needed the input types. A second worker on another branch would later need the conversions. We varied who was responsible for the handoff.",
        137,
        221,
        fs=15.3,
        dy=20.4,
    )
    a = data("ownership-results")
    assert a["sessions"] == 192 and a["histories"] == 64
    b.kicker(LEFT, 249, "The same 64 histories under three instructions")
    for x, name in [(291, "Validator"), (402, "Lookup"), (513, "Later release")]:
        b.text(x, 286, name, HEAVY, 9.5, SLATE, "middle", limit=89)
    for i, (label, role, n, c) in enumerate(
        [
            ("Build the validator", "routine", 0, "0 / 64"),
            ("Also own the handoff", "responsible", 45, "See p. 6"),
            ("Use m3m for the handoff", "named", 60, "48 / 64"),
        ]
    ):
        q = a["arms"][role]
        assert q["all"]["pass_intake"]["positive"] == 64 and q["all"]["full"]["positive"] == n
        top = 300 + i * 48
        b.line(LEFT, top, RIGHT, top, LINE if i else DEEP)
        b.text(LEFT, top + 29, label, BOLD, 13.5, DEEP, limit=193)
        for j, value in enumerate(["64 / 64", f"{n} / 64", c]):
            x = 291 + 111 * j
            if "/" in value:
                count = int(value.split()[0])
                b.rect(x - 39, top + 32, 78, 4, "#E0E5E1")
                if count:
                    b.rect(x - 39, top + 32, 78 * count / 64, 4, SEA if j else SLATE)
            b.text(x, top + 24, value, MONO if "/" in value else SANS, 11.75, DEEP, "middle")
    b.line(LEFT, 444, RIGHT, 444, DEEP)
    b.small(
        "Lookup counts jobs where an explicit request on the later code retrieved every target decision without a contradiction. Half the jobs needed capture, half an update. Only the m3m store traveled to the later branch in the first and last rows. The middle row had a different transfer test.",
        456,
        508,
    )
    b.sub(544, "The immediate test gave no signal")
    b.copy(
        "Every validator passed. The later job separated the policies. Assigning the handoff and naming m3m raised correct releases by 75 percentage points (95% interval 64 to 86). The two sessions together used 65% more weighted tokens.",
        557,
        615,
    )
    b.copy(
        "On 11 of the 16 remaining failures the second worker described both correct conversions in its reply. We applied the described changes to copies of the submissions. All 11 then passed. A worker can find the answer and still decline to use it.",
        636,
        702,
    )
    b.source(
        "<b>What changed.</b> The instruction changed the writer’s assignment. The reader inherited the actual store, including any mistakes. This design estimates the joint effect of requesting a handoff through m3m, including the client’s write permissions. It does not isolate a preference for a specific tool."
    )


def files(b):
    b.start("files", "Controlled releases   /   Transfer", "Would a file do just as well?")
    b.copy(
        "The middle group of writers could choose how to document a decision. We put their exact handoff files, if any, into both copies of the next checkout. One copy also received the writer’s m3m store. This is the comparison on the cover.",
        137,
        221,
        fs=15.3,
        dy=20.45,
    )
    r = data("merge-results")
    assert r["sessions"] == 128 and r["missing"] == 0 and r["absent"]["wins"] == 10
    b.rect(LEFT, 240, WIDTH, 140, DEEP)
    for x, key, title, detail in [
        (LEFT + 19, "present", "File left", "Both decisions documented"),
        (LEFT + 274, "absent", "No file left", "29 of 30 decisions in lookup"),
    ]:
        n = r[key]["n"]
        f = r[key]["scores"]["files"]["passed"]
        z = r[key]["scores"]["both"]["passed"]
        b.kicker(x, 266, f"{title}   /   {n} jobs", color=MINT, limit=210)
        b.text(x, 310, f"{f} to {z}", BOLD, 32, WHITE)
        b.text(x, 333, "passes after copying the store", SANS, 10, WHITE)
        b.text(x, 361, detail, SANS, 9.85, MINT)
    b.line(306, 256, 306, 364, "#426A72")
    b.copy(
        "Across all 64 jobs, the extra route raised completion by <b>15.6 percentage points</b> (95% interval 6.5 to 24.8). The original checks accepted six wrong releases without the store and none with it. Writers chose whether to leave a file. The reason for that choice could also affect later success.",
        400,
        477,
    )
    b.sub(515, "What if the same words live in the code?")
    b.copy(
        "In a separate test, we maintained identical explanations through July and October, either as comments alongside the six fields or as links to those lines. With the approvals gone, Opus completed all 64 jobs with comments and 48 with links.",
        527,
        593,
    )
    b.copy(
        "For 13 of the 16 losses we found no return of the current rules before editing or stopping. Reading several files together could use up the automatic display on other records. In a replay, reading the relevant file separately brought the rules back.",
        625,
        696,
    )
    b.source(
        "<b>Across 40 comparisons.</b> A stricter uncertainty check gives −3.6 to +39.4 points for copying the store and +3.0 to +50.5 for comments over links. Counting a checkout with missing files against the winner in each test leaves gains of 14.1 and 23.4 points. We maintained the comments ourselves."
    )


def render(path=None):
    from .guide_delivery import copy, example
    from .guide_evidence import action, decide, repairs
    from .guide_evidence import path as issue
    from .guide_public import copies, earlier, meetings

    b = Guide(path or ROOT / "output" / "guide.pdf")
    index(b)
    sympy(b)
    preservation(b)
    stale(b)
    writers(b)
    files(b)
    repairs(b)
    issue(b)
    copies(b)
    meetings(b)
    earlier(b)
    action(b)
    copy(b)
    example(b)
    decide(b)
    assert b.pages == {"index": 1, **{key: p for p, _, key in NAV}} and not b.wants - b.links
    b.finish()


if __name__ == "__main__":
    render()
