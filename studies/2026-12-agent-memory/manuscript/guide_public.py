"""Compare source retention and writing after removing the hint to the file."""

from .guide import BOLD, DEEP, HEAVY, LEFT, LINE, MONO, RIGHT, SANS, SEA, SLATE, data, link, rows


def outline(b, contrasts):
    b.start("copies", "Public repairs   /   Discovery", "Will a worker find the discussion?")
    b.copy(
        "We repeated the 114 issues in Claude Code with identical instructions. Opus knew where to read the request. This time nobody told it about the discussion. On two copies we left the discussion alongside the request. On two we omitted it.",
        137,
        223,
        fs=15.1,
        dy=20.3,
    )
    b.kicker(LEFT, 246, "Completed repairs    /    114 in every cell")
    for x, label in [(275, "Without note"), (369, "With note"), (452, "Won"), (532, "Lost")]:
        b.text(x, 278, label, HEAVY, 9.75, SLATE, "middle", limit=82)
    for i, (k, tag) in enumerate(
        [("lost", "Discussion omitted"), ("kept", "Discussion in checkout")]
    ):
        y = 290 + 42 * i
        b.line(LEFT, y, RIGHT, y, LINE if i else DEEP)
        b.text(LEFT, y + 26, tag, BOLD, 13, DEEP, limit=168)
        r = contrasts[k]["observed"]
        assert r["n"] == 114 and r["treated"] - r["base"] == r["wins"] - r["losses"]
        for x, field in [(275, "base"), (369, "treated"), (452, "wins"), (532, "losses")]:
            b.text(x, y + 26, r[field], MONO, 13.25, SEA if field == "treated" else DEEP, "middle")
    b.line(LEFT, 374, RIGHT, 374, DEEP)
    b.small(
        "Won and Lost count jobs whose verdict changed when we added the handoff. Each note was the same in the two rows. Five writers abstained. We kept their readers in both columns of each row. The study took 446 fresh sessions.",
        387,
        439,
    )
    return 439


def meetings(b):
    b.start(
        "meetings", "Public history   /   Decisions elsewhere", "When someone writes up a decision"
    )
    reports = {r["n"]: r for r in rows("channel-updated")}
    returned = {r["n"] for r in rows("report-ranks")}
    with_reason = {k for k, r in reports.items() if int(r["has_reason"])}
    reviewed = returned & with_reason
    assert (len(reports), len(with_reason), len(reviewed)) == (55, 37, 21)
    assert {k for k in reviewed if not int(reports[k]["original_why"])} == {"1337", "1539", "1655"}
    b.copy(
        "A "
        + link(reports["1337"]["url"], "Swift reviewer")
        + " explained why the code checked for language version 5.11. Testing for an experimental feature would always return yes. We hid that reply. Three files still showed the choice. We could no longer verify the reason.",
        137,
        224,
        fs=15.1,
        dy=20.2,
    )
    b.copy(
        "Across 21 projects, we found 55 decisions attributed to other conversations. In 37 the reporter gave a reason. We set each report aside and searched for another explanation, knowing what to look for.",
        242,
        309,
    )
    b.kicker(LEFT, 334, "Reasons recovered after setting aside one report")
    z = data("channel-updated")["all"]
    scores = [
        data("channel-witnesses")["main"]["change"]["why"],
        z["wide"]["explanations"],
        z["original"]["explanations"],
    ]
    assert scores == [8, 22, 30]
    for i, (stage, n) in enumerate(
        zip(
            ["Patch and landing message", "Add code and discussions", "Add missing history"],
            scores,
            strict=True,
        )
    ):
        y = 362 + 31 * i
        b.text(LEFT, y + 4, stage, SANS, 10.5, DEEP, limit=158)
        for j in range(37):
            b.rect(LEFT + 162 + 7.75 * j, y - 8, 6.35, 14, SEA if j < n else "#DAE3DF")
        b.text(RIGHT, y + 4, f"{n} / 37", MONO, 11.2, DEEP, "right")
    b.small(
        "We recovered 17 missing pull requests and checked additional Git parents. Of the eight explanations gained, seven repeated the report. A better search often works because someone wrote down the reason a second time.",
        450,
        505,
    )
    b.sub(539, "Did the choice come up again?")
    b.copy(
        "In 21 of the 37 cases we found a later use, qualification or reversal. Only three of those 21 still lacked another explanation. Even then, two projects had links to partial evidence in external tickets. Swift was the exception.",
        553,
        620,
    )
    update = next(r for r in rows("upkeep-events") if r["n"] == "1337" and r["action"] == "!")
    assert update["days"] == "49"
    b.copy(
        "In Swift, a "
        + link(
            "https://github.com/swiftlang/swift-syntax/commit/" + update["revision"],
            "change 49 days later",
        )
        + " replaced 5.11 with 6.0. The project eventually removed the check. A useful handoff would explain why the version mattered and when to revisit it.",
        637,
        701,
    )
    b.source(
        "<b>Where we looked.</b> We screened 33,434 public discussion messages and 117,716 commit messages, then reviewed 1,882 candidates and controls. We found later work through messages and file edits. A meeting that nobody recorded could never enter our sample. We cannot estimate how often private decisions go missing."
    )


def copies(b):
    d = data("unmarked-results")["contrasts"]
    outline(b, d)
    assert (d["lost"]["observed"]["base"], d["source"]["observed"]["treated"]) == (84, 91)
    assert all(d[k]["main"]["upper"] < 0.10 for k in ("lost", "kept"))
    b.sub(468, "What changed before editing?")
    b.copy(
        "With a searchable file, 98 readers found the full discussion in time. Adding a note reduced that count to 75. We saw every offered note arrive automatically when the agent read the request.",
        483,
        550,
    )
    b.copy(
        "Without the file, a note supplied the only direct statement of a decision in 14 cases we could test. Eleven readers got it right anyway. Two more passed with the note. One still failed. Both gains also appeared when we restored the file alone.",
        553,
        633,
    )
    b.copy(
        "<b>Cost depends on the project.</b> With no file, writing and reading the note saved 20% of weighted tokens on average. Almost all of that saving came from SymPy.",
        635,
        701,
    )
    b.source(
        "<b>Limits.</b> The 97.5% paired intervals for adding a note were −5.7 to +9.2 percentage points with the file missing and −5.3 to +3.6 with it present. Both new decision passes had clipped search logs. In one, a separate probe raised an unclassified exception without the note. The historical test failed twice."
    )


def earlier(b):
    b.start("earlier", "Public history   /   Capture", "Which notes will matter later?")
    b.copy(
        "We asked two agents to save or skip after 844 integrations. Neither saw the next issue. Opus saved 700 valid notes and Qwen4 saved seven. But a later worker can only use a note that covers the right choice and reaches the right place.",
        137,
        222,
        fs=15.1,
        dy=20.3,
    )
    p = data("author-results")["condition"]["preserve_all"]
    q = p["stages"]
    tracks = [
        ("Known rule to keep", q["identified"]),
        ("Opus left a note", q["saved"]),
        ("All claims supported", q["supported"]),
        ("The note states that rule", q["strict"]),
        ("Lookup returns it", p["issue_lookup"]["chosen"]["strict"]),
        ("It adds a lead", p["issue_lookup"]["chosen"]["extra"]),
    ]
    assert [x["jobs"] for _, x in tracks] == [259, 226, 196, 152, 26, 10]
    b.kicker(LEFT, 246, "Out of 952 later assignments in 51 projects")
    for i, (tag, r) in enumerate(tracks):
        y = 273 + 28 * i
        b.text(LEFT, y + 9, tag, SANS if i < 3 else HEAVY, 10.45, DEEP, limit=158)
        b.rect(223, y, 271, 11, LINE)
        b.rect(223, y, 271 * r["jobs"] / 259, 11, SLATE if i < 3 else SEA)
        b.text(RIGHT - 2, y + 10, str(r["jobs"]), MONO, 12.5, SEA if i >= 3 else DEEP, "right")
    b.small(
        "Each row keeps only jobs meeting all the requirements above it. The last two rows use explicit m3m lookup at three places found by searching with the issue. It adds a lead if the short historical search missed at least one of the sources.",
        443,
        497,
    )
    b.sub(524, "The missing fact was often still in the repository")
    b.copy(
        "On those ten jobs, the cited lines were outside the excerpts. For all eleven additional leads, the earlier change was in file history, six to fifty changes back. A wider search could have found it. The notes gave the rule directly.",
        538,
        624,
    )
    b.copy(
        "<b>File or line?</b> On 26 jobs, 17 notes came back 29 times. Every time, the same note appeared at the far end of the file too. Automatic reads at the issue lines delivered none. Whole-file queries reached 59 jobs and returned over three times as many records.",
        624,
        701,
    )
    b.source(
        "<b>Where the count stops.</b> We measured whether the statement arrived. No agent tried to fix these issues using the returned statements. Both writers chose whether to save and picked from a list of sites. Input screening, clients and output limits differed. For known needs we found no clear advantage over filing at random at the same volume in each project."
    )
