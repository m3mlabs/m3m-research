"""Where a discussion changes the answer and where it changes the search."""

from .discussion import source
from .layout import ci, data, diff, link, rows
from .tickets import amount
from .unmarked import LABEL, NAMES, contrasts, effects

MAIN = "15   /   Issue discussion"


def results(b):
    h = contrasts()
    x, y, z = (h[k]["main"] for k in ("lost", "kept", "interaction"))
    assert (x["gained"], x["lost"], y["gained"], y["lost"]) == (8, 6, 2, 3)
    b.page("unmarked", MAIN, "When the discussion goes missing")
    b.lead(
        "We expected a note to help more when the next worker could no longer open the original discussion. The difference was small. Restoring the discussion itself gave the highest count of working repairs."
    )
    b.para(
        "We rebuilt the same 114 checkouts. Each had the request, earlier files and Git history. We varied whether the current discussion was there and whether we attached the earlier triage note to the request in m3m. Every Opus reader had search. None was told about the discussion file. We ran 446 fresh sessions, reusing the two corresponding readers on each of five writer abstentions."
    )
    effects(b, h)
    b.head("How much more did a note help without the file?")
    b.para(
        f"The within-issue difference was {diff(z['mean'])} points (95% interval {ci(z)}). That leaves substantial room in either direction. Two of the six lost repairs without the file were lost with it too. One became a win. None of the eight gains without the file was also a gain with it."
    )
    assert h["interaction"]["joint"] == {
        "(-1, -1)": 2,
        "(-1, 0)": 3,
        "(-1, 1)": 1,
        "(0, -1)": 1,
        "(0, 0)": 98,
        "(0, 1)": 1,
        "(1, 0)": 8,
    }
    b.para(
        "Both primary paired intervals exclude a ten-point average improvement. The more conservative bounded intervals still allow one without the file. Neither procedure establishes equal performance. The eight projects and one attempt per assignment limit what this comparison can say about a new team."
    )
    b.note(
        "The no-file condition removes one local route. It leaves clues in earlier work. It represents a handoff across a boundary such as a separate issue service. It gives no estimate of how often teams actually lose discussions."
    )


def action(b):
    c = data("comment-results")
    out = c["all"]
    b.page("unmarked-action", MAIN, "What reached the editor?")
    b.lead(
        "Every offered note arrived in full. That lets us examine the next two steps. Did the note supply a decision that ordinary tools had left open? Did the submitted program behave differently?"
    )
    b.para(
        "We kept the 24 decisions with tests that distinguished the original code from the historical change. We counted a direct statement in the request, the discussion or its supporting comment, and separately in the handoff. We required the relevant text to arrive before the first edit attempt or, if there was none, before submission."
    )
    grid = []
    for k, name in NAMES.items():
        r = out[k]["known"]
        assert r["n"] == 24 and r["ordinary"] + r["only"] == r["combined"]
        grid.append(
            [
                name,
                *[
                    r[f]
                    for f in (
                        "ordinary",
                        "handoff",
                        "only",
                        "combined",
                        "choice",
                        "selector",
                        "resolved",
                    )
                ],
            ]
        )
    b.grid(
        ["Copy", "Source", "Note", "Alone", "Either", "Choice", "Test", "Job"],
        grid,
        [106, 62, 50, 53, 52, 61, 50, 48],
        dy=22,
        highlight=(1, 3),
    )
    b.caption(
        "One decision per issue.",
        "Source and Note count directly supporting returns. Alone counts support only in the note. Either counts each session once. Choice is the separate behavior check passing twice, Test is the corresponding historical check passing twice and Job is the whole repair.",
    )
    b.head("Fourteen new statements, two new passes")
    left, r = [out[k]["matched"]["strict"] for k in ("lost", "kept")]
    assert (left["new"]["n"], left["new"]["choice_gain"], left["new"]["choice_loss"]) == (14, 2, 0)
    assert (r["only"]["n"], r["replacement"]["n"], r["new"]["n"]) == (4, 2, 2)
    assert (c["extra"]["lost"]["choice"]["both"], c["extra"]["lost"]["choice"]["neither"]) == (
        11,
        1,
    )
    b.para(
        "Without the file the note supplied direct support on fourteen additional decisions. Eleven passed even without it. Two changed from failing to passing. One failed both ways. A third gain elsewhere followed a note with a useful clue. The original file alone covered all three gains and one more."
    )
    b.para(
        "With the file, four decisions had a supporting note and no supporting ordinary return. In two, the file-only worker had already found the answer. In two, the note supplied new evidence across the pair. No decision score changed anywhere in the 24 pairs."
    )
    b.note(
        "We inspected logged ordinary returns with grades hidden. Some were clipped on both new wins. One separate decision probe raised an unclassified exception on the comparison side. The historical test and the edits also separate those submissions. The following cases show where that matters."
    )


def changed(b):
    b.page("unmarked-edits", MAIN, "Three decisions that changed")
    d = rows("comment-changed")
    assert [int(r["number"]) for r in d] == [40, 42, 74]
    assert all(r["choice_winner"] == "preserved" for r in d)
    assert all([r[k + "_resolved"] for k in NAMES] == ["0", "1", "1", "1"] for r in d)
    b.lead(
        "All three gains came when we added the note to a checkout without the discussion. On each issue the original discussion alone also sufficed in the observed run. The paths to a pass differed."
    )
    b.head("A choice of interface")
    b.para(
        "The "
        + source(42, "property serialization request")
        + " proposed a decorator. The reply offered a class keyword called serialise_properties instead. The handoff gave the spelling and both forms, a tuple for selected properties and True for all of them. The reader with only the request used a decorator. The other three implemented the keyword and passed both examples."
    )
    b.para(
        "The note also said the schema was an open question. The keyword alone could pass our isolated test. Passing the full repair required making the properties read-only in the schema as well. Even the reader with the decorator anticipated that part."
    )
    b.head("A skip after an earlier failure")
    b.para(
        "The "
        + source(74, "Hypothesis report")
        + " showed repeated skips. All four edits stopped on a skip. Only the worker without either added source kept a prior failure in the queue. The handoff also said to drop it. The historical test deliberately queued a failure, requested a skip and required a single skipped result. The first edit failed that test twice."
    )
    b.para(
        "Our separate probe received an exception outside its named categories twice on that edit. We scored it as specified, with a flag for uncertainty. Treating it as a pass would leave two gains overall and one among the fourteen with new direct evidence."
    )
    b.head("A diagnosis can carry further than its wording")
    b.para(
        "In "
        + source(40, "SymPy’s equation classifier")
        + " the note identified a negation in the pattern matcher. It omitted two new entries required in a list of solver names. The worker with the note corrected the matcher and got both. The other worker added a fallback in one solver and failed the classification and pattern tests."
    )
    b.note(
        "Agreement with an idea is evidence about the edit. It does not establish that the worker needed the note, or which line prompted the change. We selected these examples by showing every change on the separate decision check."
    )


def fixed(b):
    b.page("unmarked-stories", MAIN, "Three histories chosen in advance")
    b.lead(
        "Before opening grades we chose a convention that could be inferred, an unanswered question and a proposal that contradicted current code. In all three cases we saw different evidence and unchanged verdicts."
    )
    obs = {(int(r["number"]), r["arm"]): r for r in rows("comment-choices")}
    tab = []
    for n, label in [(5, "Child name"), (12, "Series count"), (18, "Force sign")]:
        series = [obs[n, k] for k in NAMES]
        for r in series:
            assert r["choice"] == r["selector"] == r["resolved"] == str(int(n == 5))
            assert r["pre_whole_issue"] == "1" and r["pre_handoff"] == str(
                int(r["arm"] in ("preserved", "linked"))
            )
        assert [r["pre_thread"] for r in series] == (["0", "0", "1", "1"] if n != 18 else ["0"] * 4)
        support = [
            ("Both" if r["pre_thread"] == "1" else "Note")
            if r["pre_handoff"] == "1"
            else ("File" if r["pre_thread"] == "1" else "Issue")
            for r in series
        ]
        tab.append([label, *support, "4 of 4" if n == 5 else "0 of 4"])
    b.grid(
        ["Decision", "Neither", "Note only", "File only", "Both", "Passed"],
        tab,
        [102, 73, 84, 82, 67, 74],
        dy=23,
    )
    b.caption(
        "Complete returns before the edit.",
        "The request always arrived. Entries show what else arrived in full. Issue means neither addition. Receipt says nothing about support. The last column counts passing sessions out of four. For each of these three examples the choice, corresponding historical test and whole repair agreed.",
    )
    b.head("The reader could work it out")
    b.para(
        "In "
        + link("https://github.com/pydata/xarray/issues/9447#issuecomment-2338451239", "xarray")
        + ", the issue asked about renaming a child in a tree. One reply and the note both recommended rejecting direct renaming. Even without either source, a worker saw that the parent setter already rejected direct changes. All four refused the rename with an explanation about the parent."
    )
    b.head("The proposal was only a question")
    b.para(
        "A "
        + link("https://github.com/sympy/sympy/issues/26856#issuecomment-2249131808", "SymPy reply")
        + " questioned a negative series count. The handoff left rejection open. All four workers modified calculations for unbounded terms. None added the required rejection. The earlier packet readers given the note or discussion had both rejected that input."
    )
    b.head("A saved proposal ran against the code")
    b.para(
        "In the "
        + link(
            "https://github.com/sympy/sympy/issues/25035#issuecomment-1500201808",
            "force convention",
        )
        + " example the ticket asked about velocity. Neither worker with access to the file received its full discussion in time. Both copies with a note got the proposal that positive force should push the endpoints apart. All four workers saw older examples pulling them together. All changed velocity and left the old force direction in place."
    )
    b.note(
        "Respecting existing code can be a reasonable choice when the handoff calls an alternative a proposal. The regression tests tell us how the project later settled the question."
    )


def discovery(b):
    b.page("unmarked-find", LABEL, "Could the note have displaced a read?")
    d = data("unmarked-discovery")
    ops = [d[k + "_matched"] for k in NAMES]
    observed = rows("unmarked-sessions")
    assert len(observed) == 456 and all(
        r["pre_whole_issue"] == r["pre_search"] == "1" for r in observed
    )
    assert all(r["hook_error"] == r["unmatched"] == "0" for r in observed)
    assert all(
        r["pre_read_hook"] == r["pre_handoff"] and r["pre_search_hook"] == r["pre_manual"] == "0"
        for r in observed
    )
    assert sum(int(r["verified"]) for r in observed if not r["reuse"]) == 619
    assert d["available"]["total"]["reads"] == 101
    b.lead(
        "The full discussion reached 98 of 114 workers before editing or stopping when the file was available by itself. Adding the handoff reduced that count to 75. In the earlier checkout with a named file, both policies reached all 114."
    )
    cols = [
        "pre_whole_issue",
        "saw_separate",
        "pre_separate",
        "pre_thread",
        "pre_target",
        "pre_handoff",
    ]
    tab = [
        [name, *[sum(int(r[f]) for r in observed if r["arm"] == k) for f in cols]]
        for k, name in NAMES.items()
    ]
    b.grid(
        ["Copy", "Request", "File ever", "File early", "All text", "Point", "Note"],
        tab,
        [102, 68, 65, 68, 64, 54, 61],
        dy=22,
    )
    b.caption(
        "114 assigned readers per policy.",
        "File counts a read of the discussion at any time and before the boundary. All text requires the complete thread. Point checks for the earlier nominated comment. All notes came automatically from a file read. No full note came from a search hook or an explicit command. We verified 619 evidence file reads in the 446 distinct sessions.",
    )
    b.head("When did the worker know the path?")
    a, both = [ops[i]["total"] for i in (2, 3)]
    assert (a["reads"], both["reads"], a["earlier_any"], both["earlier_any"]) == (96, 72, 71, 50)
    assert all(o["total"]["reads"] == o["total"]["read_ok"] == o["sessions"]["reads"] for o in ops)
    assert all(
        not o["total"][f]
        for o in ops
        for f in ("read_error", "read_denied", "before_hook", "before_manual", "other_thread")
    )
    b.para(
        "Restricting both copies to the 109 issues with a note, 96 file-only readers and 72 with both sources requested the file. Each asked once and succeeded. Ordinary results named it earlier on 71 and 50 occasions respectively. Listings and text searches supplied almost all these names. No memory return named the path."
    )
    assert (
        both["before_note"],
        both["earlier_note"],
        both["earlier_both"],
        both["earlier_neither"],
    ) == (72, 30, 25, 17)
    b.para(
        "For all 72 requests with both sources the note appeared earlier in the event log. But consecutive assistant messages can share identical input counters. Requiring the note’s result before the request and a distinct earlier group leaves 30. Of those, 25 already had a path from another tool. For 17 requests neither clue was visible under this rule."
    )
    b.para(
        "In the 37 remaining sessions with both sources the worker received a note but never requested the file. We cannot know what an individual worker would have requested after a different return. We can compare the assigned policies."
    )
    for phase, count in [("tickets", 337), ("unmarked", 446)]:
        seq = rows(phase + "-discovery")
        assert len(seq) == count
        assert all(
            r["exact"] == "1" and r["clock_" + k] == r["prior_" + k]
            for r in seq
            for k in ("ordinary", "handoff", "combined", "only", "thread", "note")
        )
    b.note(
        "Grouping reproduced all three input counters in all 783 sessions across the two checkouts. The stricter clock changed no measured delivery of a full discussion, handoff or direct support before editing. It matters for ordering the two requests. Clipping can hide paths, and even a new group does not prove an independent decision."
    )


def effort(b):
    b.page("unmarked-effort", LABEL, "What work did the reader avoid?")
    a = data("unmarked-discovery")
    obs = [a[k + "_matched"] for k in NAMES]
    assert all(t["n"] == 109 for t in obs)
    b.lead(
        "When the note arrived automatically, requests for explicit lookup fell. They went from 108 to nine without the discussion file, and from 100 to five with it. Ordinary search continued."
    )
    tab = []
    for field, t in [
        ("Read", "Read a file"),
        ("Grep", "Search text"),
        ("Glob", "List paths"),
        ("lookup", "Look up memory"),
        ("git", "Inspect Git"),
        ("worklog", "Shell on worklog"),
    ]:
        tab.append(
            [t, *[str(o["total"]["ok_" + field]) + " / " + str(o["total"][field]) for o in obs]]
        )
    b.grid(
        ["Tool", "Neither", "Note only", "File only", "Both"],
        tab,
        [126, 89, 89, 89, 89],
        dy=21,
        highlight=(3,),
    )
    b.caption(
        "Successful calls / requests in the same 109 issues.",
        "The client could use ordinary Read and search in the worklog. The gate denied shell access to those materials. It also denied 14, one, nine and zero explicit lookups respectively. We kept denials in the request counts.",
    )
    assert [o["total"]["denied_lookup"] for o in obs] == [14, 1, 9, 0]
    b.head("How much of the cost gap could be routine lookup?")
    grid = []
    for label, t in zip(NAMES.values(), obs, strict=True):
        price = t["input_units"]
        grid.append(
            [
                label,
                t["sessions"]["lookup"],
                t["total"]["alone_groups"],
                *[f"{price[f] / 109:,.0f}" for f in ("alone", "with", "all")],
            ]
        )
    b.grid(
        ["Copy", "Asked", "Alone", "Alone cost", "With cost", "All input"],
        grid,
        [105, 64, 60, 90, 81, 82],
        dy=20,
    )
    b.caption(
        "Reference input units per job, excluding generation.",
        "Asked counts workers requesting a lookup. Alone counts groups requesting only lookup. The next two columns charge full context to those groups or to any group containing lookup. All input counts every group. These are reference weights applied to client counters.",
    )
    a, h, f, g = [t["input_units"] for t in obs]

    def gap(i, j, key):
        return (i[key] - j[key]) / 109

    b.para(
        f"Without a file the input gap was {gap(a, h, 'all'):,.0f} units per job. Groups with only lookup accounted for {gap(a, h, 'alone'):,.0f} of that difference. With a file the corresponding figures were {gap(f, g, 'all'):,.0f} and {gap(f, g, 'alone'):,.0f}. We cannot subtract those charges to simulate a client with no memory tool. Missing evidence may itself have prolonged the search."
    )
    b.note(
        "A worker may spend fewer tokens by finding an answer sooner or by abandoning the search. The task did not ask workers to consult m3m. The installed client explained how to look up a reason in every condition. This study measures the return on populating that store under those instructions."
    )


def concentration(b):
    b.page("unmarked-concentration", MAIN, "Where the savings came from")
    d = {(r["plus"], r["minus"], r["group"]): r for r in rows("repair-concentration")}
    b.lead(
        "With the discussion missing, one linked handoff cut average weighted token use by 20.2% including the writer. In the other seven projects after setting SymPy aside, the estimated saving was small and the interval included zero."
    )
    b.para(
        "We inspected the project mix after seeing the costs. The first column of numbers uses all 114 issues. The other columns check a typical pair, give each project the same weight or leave out the largest project. Each change is in input equivalents. Negative means cheaper."
    )
    grid = []
    for a, c, label in [
        ("preserved", "absent", "Note without file"),
        ("linked", "available", "Note beside file"),
        ("available", "absent", "Restore file"),
        ("preserved", "available", "Replace file by note"),
        ("summary", "archive", "Note, named file"),
    ]:
        r = d[a, c, "all"]
        projects = [
            float(q["mean"])
            for (p, s, k), q in d.items()
            if p == a and s == c and "/" in k and not k.startswith("omit ")
        ]
        assert len(projects) == 8
        grid.append(
            [
                label,
                amount(float(r["mean"])),
                r["cheaper"],
                amount(float(r["median"])),
                amount(sum(projects) / 8),
                amount(float(d[a, c, "omit sympy/sympy"]["mean"])),
            ]
        )
    b.grid(
        ["Change", "Mean", "Fewer", "Median", "Equal", "Other 53"],
        grid,
        [131, 73, 56, 74, 69, 79],
        dy=23,
        highlight=(0, 1),
    )
    b.caption(
        "Costs with one use of a handoff.",
        "Fewer counts issues with lower cost. The earlier named-file experiment appears last. We weight new input, cache reads, cache writes and output by 1, 0.1, 1.25 and 5. The amounts are estimates of work under the recorded cache behavior. They do not represent bills.",
    )
    b.head("An expensive search can end in a correct answer")
    example = [r for r in rows("unmarked-sessions") if r["id"] == "sympy__sympy-21702"]
    assert len(example) == 4 and all(r["resolved"] == "1" for r in example)
    assert {r["arm"]: int(r["calls"]) for r in example} == dict(
        absent=38, preserved=4, available=8, linked=8
    )
    b.para(
        "On a "
        + link("https://github.com/sympy/sympy/pull/21702", "symbolic matrix repair")
        + " all four programs passed. The reader with neither source made 38 tool calls and incurred 2.1 million cached input tokens. The reader with a note made four calls. Restoring the file on its own also shortened the run to eight calls. This was the largest cost reduction for both additions."
    )
    b.para(
        "The mean saving without a file was 36,142 units over 61 SymPy issues and 1,699 elsewhere (descriptive 95% interval for the latter change, −8,014 to +4,615). With a file the pooled saving was 4.0%. The median issue cost more. These results give little reason to budget a uniform saving across projects."
    )
    b.note(
        "The project check is exploratory. Even with the file absent a note cost more on 50 issues. Including the writer prevents a zero-cost abstention. The prices still omit maintaining, verifying and indexing a durable record."
    )


def grades(b):
    b.page("unmarked-breakdown", LABEL, "Costs and outcomes can move apart")
    b.lead(
        "A cheaper attempt that fails is a poor bargain. We counted the two outcomes together. We also checked whether the apparent economies required one condition to run first."
    )
    d = {(r["plus"], r["minus"], r["group"]): r for r in rows("repair-concentration")}
    grid = []
    for key, label in [
        ("grade 11", "Both pass"),
        ("grade 00", "Both fail"),
        ("grade 01", "Gain a repair"),
        ("grade 10", "Lose a repair"),
        ("order plus_first", "Note runs first"),
        ("order minus_first", "No note first"),
        ("order shared", "Abstention"),
        ("same_edit 1", "Identical patch"),
        ("trim 5 each", "Omit tails"),
    ]:
        z = [label]
        for p, s in [("preserved", "absent"), ("linked", "available")]:
            t = d[p, s, key]
            z.extend([t["n"], t["cheaper"], amount(float(t["mean"]))])
        grid.append(z)
    b.grid(
        ["Comparison", "Pairs", "Less", "No file", "Pairs", "Less", "File present"],
        grid,
        [120, 46, 45, 83, 46, 45, 97],
        dy=20,
        highlight=(0, 4, 7),
    )
    b.caption(
        "Adding a note, including its writer.",
        "Each side gives pairs, cases with lower cost and mean change in weighted units. The first four rows partition the 114 jobs by grade. The next three partition by execution order. Identical patch includes any shared nonempty submission. Omit tails drops the five highest and five lowest cost differences on each side.",
    )
    b.para(
        "Without a file the 78 pairs in which both passed account for about 1.61 million of the 2.29 million units saved. With a file, the 21 pairs that failed both ways contribute more to the saving than the 88 that passed both ways. Conditioning on the outcome describes these attempts only."
    )
    b.head("A different question about replacing a file")
    b.para(
        "When replacing a file by a note, the note cost less in eight of the nine pairs that lost a repair and in one of the four that gained one. The pooled cost difference for the swap combines success and failure. The data provide no guarantee of cheaper work at a fixed level of quality."
    )
    b.note(
        "These are checks after seeing results. The two sessions were run in a shuffled order within each issue. Order can affect cache reuse. Even a common patch can follow a different search. All project, omission, order and grade summaries are in repair-concentration.csv."
    )


def choices(b):
    d = data("comment-results")
    b.page("unmarked-decisions", LABEL, "Which choices could the note settle?")
    b.lead(
        "For fourteen of the 24 choices the archived note supplied a direct answer and the request did not. We set these fourteen aside before the new scores arrived. The full discussion also answered all fourteen."
    )
    grid = []
    for part, tag in (("extra", "14 direct"), ("others", "10 others"), ("all", "All 24")):
        for key, label in (
            ("lost", "Note without file"),
            ("kept", "Note beside file"),
            ("source", "Restore file"),
            ("source_with_note", "File beside note"),
        ):
            r = d[part][key]
            assert r["missing"] == 0 and r["resolved"] == r["double"]
            grid.append(
                [
                    tag,
                    label,
                    *[
                        q
                        for m in ("choice", "selector", "resolved")
                        for q in (r[m]["gain"], r[m]["loss"])
                    ],
                ]
            )
    b.grid(
        ["Group", "Change", "Rule +", "Rule −", "Test +", "Test −", "Job +", "Job −"],
        grid,
        [77, 119, 51, 50, 48, 47, 45, 45],
        align="llrrrrrr",
        dy=18.5,
        highlight=(0, 4, 8),
    )
    b.caption(
        "Changes within the same issues.",
        "Plus counts passes gained and minus counts passes lost. Rule checks the choice twice and Test checks the corresponding historical selector twice. Job scores the entire change. Requiring two complete passes gives the same counts. One uncertain decision check affects comparisons with neither source.",
    )
    b.head("Where could missing log text matter?")
    for k in ("lost", "kept"):
        m = d["all"][k]
        for field in ("matched", "edits"):
            assert m[field]["strict"] == m[field]["reviewed"]
            q = m[field]["strict"]
            assert (q["new"]["n"], q["intact"]) == ((14, [6, 7, 8, 24]) if k == "lost" else (2, []))
    b.para(
        "The 14 apparent additions without a file and two with it survive the manual readings. They also survive requiring an attempted edit on both sides, leaving 23 pairs on each comparison. When we count any logged clipping on either side as possible evidence, just four and zero additions remain. All four passed both ways."
    )
    b.para(
        "Without the file, new direct evidence coincided with two rule gains, two test gains and three additional repairs. With the file, neither of the two new returns nor the two replacements changed any of these outcomes. No pair lost direct support on adding the note."
    )
    b.note(
        "This sensitivity deliberately treats even a clipped directory listing as a possible explanation. It tests how far we can trace a unique statement. The policy comparison uses every assigned case regardless of what we could observe."
    )


def split(b):
    b.page("unmarked-review", LABEL, "Why the 19 verdicts split")
    r = data("comment-splits")
    assert r["contrasts"] == 19 and r["issues"] == 16
    b.lead(
        "A change in the repair grade can have little to do with the point we nominated. We read all four submissions, the failed checks and the proposals for every gain and loss on adding the handoff."
    )
    labels = [
        ("Different", "Test separates choices"),
        ("Shared", "Same choice, other failure"),
        ("Separate", "Test addresses another point"),
        ("Format", "No usable edit"),
        ("Open", "Unresolved"),
        ("None", "No nomination"),
    ]
    grid = []
    for key, tag in labels:
        grid.append(
            [
                tag,
                *[
                    r["counts"].get(f"{a}/{v}/{key}", 0)
                    for a in ("preserved", "linked")
                    for v in ("gain", "loss")
                ],
            ]
        )
    assert [sum(r[i] for r in grid) for i in range(1, 5)] == [8, 6, 2, 3]
    b.grid(
        ["Reading", "Gain, no file", "Loss, no file", "Gain, file", "Loss, file"],
        grid,
        [180, 83, 81, 69, 69],
        dy=20,
        highlight=(0,),
    )
    b.caption(
        "Explanations from one assessor with grades visible.",
        "Sixteen issues contributed 19 pairs. Different requires a disagreement about the nominated action and a failed check exercising it. This assessment covers implementation ideas as well as choices. It can reach more cases than the 24 separate probes. We give a competing explanation in every record.",
    )
    b.head("An actual disagreement about what to count")
    b.para(
        "The "
        + source(103, "Hypothesis discussion")
        + " proposed counting executions. Without the file, the worker with a note checked configured phases and explicit examples. The other tracked whether a test actually ran. Only the latter skipped correctly after an empty database. Both ignored the suggestion to use a pytest plugin."
    )
    b.para(
        "With the file both tracked execution. The linked reader alone checked again after trying the empty database and won. The very same handoff accompanied a loss on one comparison and a gain on the other."
    )
    b.head("A change of signature")
    b.para(
        "In "
        + source(108, "Click")
        + ", both comparisons lost a repair. All four passed extra arguments to a new completion context. Both note recipients preserved the prior order of arguments by adding an optional one at the end. The project’s test helper passed that argument second. Nineteen checks failed in each attempt."
    )
    b.note(
        "In another loss both readers named a missing variable. Quoting its name failed two exact string checks. Such failures count in the main outcome, even when they leave the contested decision unchanged."
    )


def repeat(b):
    b.page("unmarked-agreement", LABEL, "How often did a gain recur?")
    h = contrasts()
    z = data("unmarked-tests")
    b.lead(
        "An issue can appear to benefit in one round and tie or lose in another. We followed the same 114 jobs and the same handoff through an earlier packet, a checkout with an explicit path, and the new study."
    )
    grid = []
    for report, title in (("triage-repairs", "Packet"), ("tickets-sessions", "Named file")):
        for s, row in [(1, "Gain"), (-1, "Loss"), (0, "Tie")]:
            cells = []
            for item in ("lost", "kept"):
                counts = h[item]["earlier"][report]
                assert sum(counts.values()) == 114
                cells.extend(counts.get(f"{s}/{t}", 0) for t in (1, 0, -1))
            assert sum(cells[:3]) == sum(cells[3:])
            grid.append([title, row, sum(cells[:3]), *cells])
    b.grid(
        ["Earlier", "Note", "Jobs", "Gain", "Tie", "Loss", "Gain", "Tie", "Loss"],
        grid,
        [90, 59, 48, 49, 46, 49, 49, 44, 48],
        align="llrrrrrrr",
        dy=21,
        highlight=(0, 3),
    )
    b.caption(
        "New results for a note without the file, then with the file.",
        "A gain is one extra job passed in a pair. The first three outcome columns count gains, ties and losses without the file. The last three count the same changes with the file. Cases are repeated across blocks.",
    )
    b.para(
        "Of fourteen earlier packet gains, four recurred without the file and one with it. Of seven gains with the named file, one recurred with the unannounced file. The earlier sessions had different materials and draws. These overlaps cannot separate a stable benefit from ordinary variation."
    )
    b.head("Two executions of each submission")
    assert z["panels"]["unmarked"] == dict(
        checked=443, focus_checked=94, n=446, new_evidence=406, passed=342, unsubmitted=3
    )
    assert z["total"]["grade_change"] == 0 and z["total"]["state_change"] == 1
    assert z["differences"][0]["id"] == "hypothesisworks__hypothesis-3920"
    b.para(
        "Of the 446 distinct sessions, 443 supplied edits, yielding 406 distinct submissions within issues and 812 full test runs. In one Hypothesis submission a regression check changed on repeat. Other checks still failed. No overall verdict changed. The independent checks of particular decisions covered 94 submitted attempts out of 96."
    )
    b.para(
        "The runner exited without a grade on both file-present submissions for SymPy pull request 21602, twice each. We scored these as failures. Either result could move the comparison beside the file by one repair, giving a range from two lost to a tie. Unsubmitted attempts stayed failures."
    )
    b.note(
        "Two executions of an edit test the grader. They give no independent evidence about another solution the model might produce. The ticket workspaces were separate and inference used the normal service cache."
    )
