"""Read after assessment. A release can serve several jobs and vice versa."""

from collections import Counter

from .integration import LABEL, selected
from .layout import data, link, rows

MAIN = "13   /   Earlier changes in public projects"
PATHS = (
    ("Issue read", "issue_read"),
    ("Issue lookup", "issue_lookup"),
    ("Issue file", "issue_full"),
    ("Edit read", "edit_read"),
    ("Edit lookup", "edit_lookup"),
    ("Edit file", "edit_full"),
)


def props(need="preserve", group="all"):
    return data("author-results")["condition"][need + "_" + group]


def cells(x):
    return [x[k] for k in ("authors", "pairs", "jobs")]


def coverage(b):
    b.page("author-returns", MAIN, "How far did the writer’s notes travel?")
    p = props()
    q = p["stages"]
    y = p["issue_lookup"]["chosen"]
    assert y["strict"] == y["unresolved"]
    assert (y["strict"]["jobs"], y["extra"]["jobs"], y["deeper"]["jobs"]) == (26, 10, 10)
    b.lead(
        "Opus saved 700 notes. Using the new issue to decide where to look, explicit m3m queries returned a supported statement of an earlier choice to keep on 26 of 952 later jobs."
    )
    b.para(
        "We offered a second writer the decision to save after integration. Opus accepted on 700 of the 844 releases available to both authors. Qwen4 made seven valid saves on those releases. On the 131 with identical input text the counts were 102 and one. Both received an explicit choice to file or skip."
    )
    seq = [
        ("Known reason to preserve a choice", q["identified"]),
        ("Earlier release reached the writer", q["enrolled"]),
        ("A valid note", q["saved"]),
        ("All claims supported by the packet", q["supported"]),
        ("Also states the relevant distinction", q["strict"]),
        ("Also registered in m3m", q["chosen"]["usable"]),
        ("Also returned at the selected lines", y["strict"]),
        ("Also missed by the short search", y["extra"]),
    ]
    assert [x["jobs"] for _, x in seq] == [259, 255, 226, 196, 152, 152, 26, 10]
    b.grid(
        ["Requirement added", "Releases", "Pairs", "Jobs"],
        [[label, *cells(counts)] for label, counts in seq],
        [270, 73, 67, 72],
        dy=18.8,
        highlight=(0, 4, 6),
    )
    b.caption(
        "One earlier release paired with one later job.",
        "We fixed the support and content assessments before examining returns. We checked the 447 pairs in the release calendar where earlier readings identified a choice to preserve. Each row counts a job once if at least one pair still qualified.",
    )
    b.para(
        "The largest loss came after successful registration. Searching with the issue and looking up whole files instead of selected lines reached 59 jobs. Looking up the files someone eventually edited reached 115, with the benefit of hindsight. Automatic returns on the issue-selected reads reached none."
    )
    b.para(
        "On ten jobs lookup added at least one source the short search missed. All eleven appeared deeper in Git. In a follow-up, every one of the 29 qualifying returns also appeared at the far end of the file. These were file reminders. No worker attempted repairs from these notes."
    )
    b.note(
        "This comparison changes the model, client and output conditions. The second writer received screened inputs. Neither run measures spontaneous filing. The 259 jobs reflect known dependencies. Unreviewed pairs can hide other uses."
    )


def routes(b):
    b.page("author-channels", LABEL, "Where did the note reappear?")
    d = data("author-results")
    p = props()
    b.lead(
        "Of 427 earlier notes returned by regional lookup on the issue search, 62 came from a release with a known choice to preserve for that job. Forty-two stated it. Twenty-nine passed the full support test."
    )
    b.para(
        "We examined the same stores three ways. A regional read passed a file excerpt through the Codex hook. A regional lookup asked m3m explicitly about those lines. A file lookup asked for everything on the file. We repeated all three near the eventual edit in another copy of the store."
    )
    tab = []
    for title, key in PATHS:
        g = p[key]["chosen"]
        r = d["return_bounds"]["chosen_" + key]
        tab.append(
            [
                title,
                r["retrieved"]["pairs"],
                g["total"]["pairs"],
                g["point"]["pairs"],
                *cells(g["strict"]),
                g["point"]["jobs"],
            ]
        )
    assert tab[1][1:] == [427, 62, 42, 17, 29, 26, 35]
    assert all(x["unassessed"]["pairs"] == 0 for x in d["return_bounds"].values())
    b.grid(
        ["Probe", "All", "Keep", "States", "Writers", "Strict", "Jobs", "Loose"],
        tab,
        [105, 49, 49, 56, 58, 51, 50, 64],
        dy=22,
        highlight=(1, 2),
    )
    b.caption(
        "Selected site, one observation per pair.",
        "All counts every return. Keep and States require a known choice and then an explicit account. Writers, Strict and Jobs count distinct releases, pairs and jobs after the whole note passes. Loose allows unsupported claims elsewhere in the note and counts jobs.",
    )
    b.head("A different denominator for a different question")
    b.para(
        "Of 193 fully supported pairs, regional lookup reached 29 or 15.0%. Of 427 pairs the query returned, those 29 represent 6.8%. Each source can count again on a different job. Some other returns could still provide useful clues. All returned pairs had an assessment, even on whole-file probes. Giving every unassessed return credit therefore adds zero jobs."
    )
    assert consistent(p)
    b.para(
        "Of the 29 pairs, 28 had no conflicting earlier classification. Requiring this left 25 jobs. Nine of the 29 sources were at least a year old at the later opening. All had a direct attachment at integration. None still carried the ordinary resolved status at lookup."
    )
    b.note(
        "Automatic delivery counts a full reason on the read. Merely starting a session, displaying a warning or returning a fragment would not qualify. Every portfolio kept its proposals active and unmaintained."
    )


def consistent(p):
    v = p["issue_lookup"]["chosen"]
    return (
        cells(v["stable_strict"])[1:] == [28, 25]
        and v["years"]["pairs"] == 9
        and v["specific"] == v["strict"]
    )


def placement(b):
    b.page("author-places", LABEL, "A different place for the same words")
    b.lead(
        "Moving the note from the first location in file order to the writer’s choice added six jobs and lost five on regional issue lookup. The difference in totals hides eleven changed outcomes."
    )
    d = data("author-traffic")
    assert [(d["links"][k]["saved"], d["links"][k]["retry"]) for k in ("first", "chosen")] == [
        (692, 49),
        (694, 52),
    ]
    b.para(
        "With 700 attempted saves, the first location required 49 retries and yielded 692 registrations. The chosen location required 52 retries and yielded 694. All 193 strictly supported statements to keep were registered in both. The same text went to separate stores. We left everything else in place."
    )
    tab = []
    full, several = props(), props(group="several")
    for title, k in PATHS:
        counts = full[k]["placement"]
        sub = several[k]["placement"]
        tab.append(
            [
                title,
                *[counts[c] for c in ("first", "chosen", "both", "gains", "loses")],
                *[sub[c] for c in ("first", "chosen")],
            ]
        )
    assert tab[1][1:] == [25, 26, 20, 6, 5, 17, 18]
    b.grid(
        ["Probe", "First", "Chosen", "Both", "In", "Out", "First*", "Chosen*"],
        tab,
        [109, 47, 65, 50, 40, 42, 60, 69],
        dy=22,
        highlight=(1, 4),
    )
    b.caption(
        "Jobs receiving at least one fully supported statement to preserve.",
        "Both means the same job received qualifying help from each placement. In and Out show the effect of switching to the chosen site. The last two columns require a release with several possible sites. A job can have both kinds of source.",
    )
    x = full["issue_lookup"]["placement"]
    assert x["projects"] == 51 and full["issue_lookup"]["chosen"]["projects"] == 11
    b.head("Would the result depend on a single project?")
    b.para(
        f"Eleven projects supplied the 26 jobs. Omitting one of the 51 projects at a time gave coverage from {x['level'][0]:.1%} to {x['level'][1]:.1%} of the remaining openings. The chosen site’s advantage ranged from {100 * x['omit'][0]:.2f} to {100 * x['omit'][1]:.2f} percentage points. Giving each project equal weight gave a difference of {100 * x['equal']:.2f} points."
    )
    b.para(
        "For an automatic read at the eventual edit, the first location reached fifteen jobs and the writer’s choice eight. The chosen site can be a natural place to explain the reason without predicting the lines the next worker will read."
    )
    b.note(
        "We cross-checked 15,306 edit-location pairs against the separate site experiment under each policy. We also checked 7,645 and 11,461 comparable file returns. No comparison disagreed. These checks concern explicit lookup."
    )


def addition(b):
    b.page("author-new", MAIN, "What did the search leave out?")
    z = data("author-access")["preserve_issue_lookup"]
    assert z["prior_jobs"] == 185 and z["first_job"]["jobs"] == 6 and z["beyond"]["pairs"] == 11
    assert z["depths"] == [6, 9, 10, 11, 20, 25, 26, 33, 36, 38, 50]
    assert z["line_gap"] == dict(within100=3, farther=7, elsewhere=1)
    b.lead(
        "On ten jobs the note gave a rule whose cited lines lay outside the excerpts and whose earlier change was missing from the short search. Six of those jobs had no lead to any known rule to keep."
    )
    b.para(
        "We used the request to choose three short file regions. The historical search supplied five discussion hits, earlier references, attribution of the selected lines and the last five changes to each file. It included a source of a choice to keep on 185 jobs. Adding the qualifying notes moved this to 191."
    )
    b.head("Two ways for a worker to miss the same point")
    b.para(
        "The ten jobs involved eleven additional pairs. One earlier release mattered twice. For three pairs the nearest line cited in our original assessment was within 100 lines of a returned excerpt. For seven, it was farther away on the same file. For one, the code we cited was in a different file."
    )
    b.grid(
        ["Depth in file history", "Pairs recovered", "Still outside", "Extra references"],
        [
            ["5 changes", 0, 11, "0"],
            ["20 changes", 5, 6, "19,852"],
            ["50 changes", 11, 0, "41,144"],
        ],
        [155, 110, 95, 122],
        dy=23,
        highlight=(1,),
    )
    b.caption(
        "Deeper history at all 952 openings.",
        "We deduplicate commit identifiers within each job. The earliest positions of the eleven sources across the three files were 6, 9, 10, 11, 20, 25, 26, 33, 36, 38 and 50. A reader can filter this list without reading every patch.",
    )
    b.head("A case from Intel’s ROHD project")
    b.para(
        "An "
        + link("https://github.com/intel/rohd/pull/184", "earlier repair")
        + " handled 64 binary digits with a high first bit. Parsing them as a positive machine integer could fail. The note warned against that shortcut. On a "
        + link("https://github.com/intel/rohd/pull/535", "conversion change")
        + " 796 days later, the search returned lines 715–735 of the relevant file. The code we cited was on line 1702. The earlier revision came 26th in file history."
    )
    b.note(
        "This comparison uses a fixed search, followed by a post hoc check on where the evidence was. Query reformulation could cost less. On this job regional lookup returned two notes totaling 119 words. There was no repair trial from either note."
    )


def traffic(b):
    b.page("author-traffic", LABEL, "How much did the query return?")
    volume = rows("author-volume")
    d = data("author-traffic")["traffic"]
    b.lead(
        "Asking about the entire file reached 33 more jobs with a supported statement to keep. The reader would see 1,415 records instead of 427, counting a repeat on another opening again."
    )
    b.para(
        "A line in the table counts all earlier notes returned on the selected route, including those without a known dependency. Each job counts a given earlier record only once. We separately counted the words in each returned reason, excluding the added identifier, release reference, command output and warnings."
    )
    tab = []
    for side, label in (("chosen", "Author"), ("first", "First")):
        for title, route in PATHS[:3]:
            g = d[side + "_issue"]
            channel = route.split("_")[1]
            r = g[channel]
            tab.append(
                [
                    label + "   /   " + title.split()[1],
                    g["jobs_" + channel],
                    f"{r['total']:,}",
                    f"{r['mean']:.2f}",
                    r["p95"],
                    r["maximum"],
                    props()[route][side]["strict"]["jobs"],
                ]
            )
    b.grid(
        ["Site and route", "Jobs", "Notes", "Mean", "95th", "Max", "Strict"],
        tab,
        [135, 56, 63, 55, 51, 53, 69],
        dy=21,
        highlight=(1, 2),
    )
    b.caption(
        "Mean, 95th percentile and maximum records per opening.",
        "The last column counts jobs where a returned statement met the strict content requirement for a choice to keep. It measures the opportunity to help. Each of the six distributions includes 952 jobs and has a median of zero.",
    )
    words = [sum(int(r[k + "_words"]) for r in volume) for k in ("read", "lookup", "full")]
    assert words == [1916, 24203, 79949] and max(int(r["lookup_words"]) for r in volume) == 504
    b.head("Words and warnings")
    b.para(
        "For the chosen sites, automatic reading supplied 1,916 words of note text across the calendar. Explicit regional lookup returned 24,203 words. Whole-file lookup returned 79,949. The heaviest regional return contained 504 words of reasons. The heaviest file return contained 905."
    )
    b.para(
        "The automatic channel added 92,676 characters on reads, including warnings and record metadata. Only 32 jobs received a complete reason. A mention of a release always included its whole note in these issue reads. No complete note arrived at startup."
    )
    b.note(
        "A longer list can prompt better follow-up or conceal a relevant result. Retrieval counts alone give no conversion from words into tokens, attention or cost. We measured these separately when workers actually implemented changes."
    )


def lines(b):
    b.page("author-evidence", LABEL, "A reference is different from a line")
    a = data("author-access")
    contacts = rows("author-lines")
    assert len(contacts) == 520 and sum(int(r["cited"]) for r in contacts) == 585
    assert sum(r["support"] == "code" for r in contacts) == 409
    b.lead(
        "For 27 of the 29 qualifying returns at the issue-selected lines we had identified the supporting point in the opening code. Only one of those 27 pairs exposed any of the exact lines we cited."
    )
    b.para(
        "After the replay we reconstructed 585 cited lines for all 409 code-supported pairs. We verified the dated file and the particular line against the earlier evidence hashes. All 334 pairs from the previous check agreed on both issue and edit locations. We added the 75 other pairs. We kept request and discussion evidence separate."
    )
    tab = []
    for name, k in PATHS:
        x = a["preserve_" + k]
        tab.append(
            [
                name,
                x["qualified"]["pairs"],
                x["support"].get("request", 0),
                x["support"].get("discussion", 0),
                x["code"]["pairs"],
                x["view"].get("inside", 0),
                x["beyond"]["pairs"],
                x["first_job"]["jobs"],
            ]
        )
    assert tab[1][1:] == [29, 2, 0, 27, 1, 11, 6]
    b.grid(
        ["Route", "Pairs", "Req.", "Talk", "Code", "Seen", "Extra", "New job"],
        tab,
        [112, 51, 44, 45, 53, 51, 56, 70],
        dy=21,
        highlight=(1, 2),
    )
    b.caption(
        "All rows require a fully supported note stating the relevant rule.",
        "Req., Talk and Code give the earlier assessment’s first source. Seen counts code pairs where a cited line appeared in that row’s excerpts. Extra counts pairs the issue-based historical search missed. New job counts distinct openings with no other lead from that search to a source of any known rule to preserve.",
    )
    b.head("Keep the comparison anchored to the issue")
    b.para(
        "For the last three rows we moved the m3m probe to locations revealed by the eventual edit. We left the ordinary search at the original issue locations. A higher count there can reflect the extra hint about where to work. In the edit-read row all eight notes had at least one cited line in that new excerpt."
    )
    b.para(
        "A cited line is a piece of the case for a decision. Seeing it can leave the reason open. Failing to see it can leave a duplicate or an equally good clue in view. We restricted this comparison to the particular evidence selected in the earlier readings."
    )
    b.note(
        "These lines are exact intersections with the scripted windows. A retrieved note, a commit identifier, a line of code and a reader selecting the right implementation remain distinct observations. See paper/author-evidence.md."
    )


def alternatives(b):
    b.page("author-expansion", LABEL, "What if the worker kept searching?")
    b.lead(
        "All eleven additional sources appeared within 50 file changes. Whole-file lookup added two more sources missing even from the complete path logs. Both had supporting code just outside the excerpts."
    )
    b.para(
        "We examined the sensitivity after seeing where these leads were. Start with supported notes that stated a choice to keep. Exclude a lead if the request or discussion had already supplied the point, a cited line was in the issue excerpts, or the earlier change appeared in the short search."
    )
    a = {
        (r["route"], int(r["log_depth"]), int(r["expand"])): r for r in rows("author-alternatives")
    }
    tab = []
    for d, w in ((5, 0), (5, 20), (5, 100), (20, 0), (20, 100), (50, 0), (50, 20), (100, 0)):
        x, y = [a[route, d, w] for route in ("lookup", "full")]
        tab.append(
            [
                d,
                w,
                f"{int(x['all_references']):,}",
                f"{int(x['all_lines']):,}",
                x["pairs"],
                x["jobs"],
                y["pairs"],
                y["jobs"],
            ]
        )
    assert [z[4:] for z in (tab[0], tab[5], tab[6])] == [
        ["11", "10", "23", "17"],
        ["0", "0", "2", "2"],
        ["0", "0", "0", "0"],
    ]
    b.grid(
        ["Depth", "Pad", "More IDs", "More lines", "Line P", "Line J", "File P", "File J"],
        tab,
        [54, 43, 78, 85, 55, 55, 55, 57],
        dy=19,
        highlight=(0, 5, 6),
    )
    b.caption(
        "Still outside both alternatives.",
        "Depth is the number of file changes considered, Pad adds lines on each side, and the two cost columns measure expansion across all 952 jobs. P and J count remaining pairs and jobs for regional and whole-file returns. The records are held fixed. An expanded Git list receives credit for the source identifier alone.",
    )
    b.para(
        "In "
        + link("https://github.com/clap-rs/clap/pull/5873", "Clap")
        + ", the old parser had moved. The note warned that arguments left after a bad flag need not be valid UTF-8. The relevant parser line was 1550. The excerpt stopped at 1533. In "
        + link("https://github.com/serverless/serverless/pull/5635", "Serverless")
        + ", the scheduling path had also changed. Omitting the enabled flag had to leave an event active. The excerpt stopped three lines before the cited line."
    )
    b.para(
        "The original search exposed 59,208 lines and the five-entry file logs supplied 10,610 distinct revision leads across jobs. Extending to 50 only on the ten jobs in the regional comparison would add 551 identifiers, far fewer than expanding globally. A worker would need a way to choose those jobs."
    )
    b.note(
        "These are different units of potential reading. They do not price an adaptive query, summarize the contents of a revision or establish equal access to a decision. Depth 50 was chosen with the maximum observed rank in view."
    )


def revisit(b):
    b.page("author-risk", LABEL, "An old rule on a day it needs revision")
    p = props("revise")
    q = p["stages"]
    b.lead(
        "The earlier writer sometimes gave advice that would be wrong to follow literally on a later job. On the main regional lookup route both of the qualifying notes called attention to a relevant boundary."
    )
    cases = [r for r in rows("author-cases") if r["evidence"] == "revise" and r["strict"] == "1"]
    keys = ("boundary", "check", "neutral", "carry")

    def tab(name, keep):
        hits = [r for r in cases if not keep or r[keep] == "1"]
        c = Counter(r["scope"] for r in hits)
        return [name, len(hits), len({r["id"] for r in hits}), *[c[k] for k in keys]]

    table = [tab("All statements", None)] + [tab(name, "chosen_" + k) for name, k in PATHS]
    assert table[0][1:] == [15, 14, 4, 7, 1, 3] and table[2][1:] == [2, 2, 2, 0, 0, 0]
    assert [cells(q[k]) for k in ("identified", "enrolled", "saved", "supported", "strict")] == [
        [65, 73, 65],
        [62, 70, 62],
        [52, 59, 55],
        [36, 41, 39],
        [14, 15, 14],
    ]
    b.para(
        "We knew of 73 pairs requiring reconsideration from 65 releases on 65 jobs. Seventy reached the earlier writer. There was a valid note for 59 pairs and a fully supported one for 41. In fifteen pairs the note also stated the specific earlier choice. All fifteen were registered. They came from fourteen releases."
    )
    b.grid(
        ["Route", "Pairs", "Jobs", "Boundary", "Check", "Neutral", "Carry"],
        table,
        [123, 48, 50, 76, 56, 68, 61],
        dy=19.5,
        highlight=(0, 2),
    )
    b.caption(
        "The last four columns count pairs.",
        "Boundary identifies a relevant limit. Check asks the reader to verify the point. Neutral describes the old choice without a useful warning. Carry asks for it to continue unchanged. All categories were assigned before inspecting returns.",
    )
    b.head("Where a conflict could appear")
    b.para(
        "A "
        + link("https://github.com/serverless/serverless/pull/5166", "Serverless deployment change")
        + " accepted numeric values from YAML by converting them to strings. The earlier note called for string inputs and a consistent validation check. It reached an automatic read near the eventual edit. It missed all three routes selected from the issue."
    )
    b.para(
        "A "
        + link("https://github.com/JuliaLang/JuliaSyntax.jl/pull/538", "JuliaSyntax change")
        + " needed to allow for trailing comments. The earlier instruction to keep a saved stream position was available on both file lookups. A "
        + link("https://github.com/google/yamlfmt/pull/50", "YAML lint change")
        + " replaced a test for an empty report with an explicit count. The old advice to preserve that test never returned."
    )
    b.note(
        "Following an old instruction could obstruct the new work. A reader may recognize that the new task supersedes it. We did not measure an accepted error or a reader’s response to any of these three statements."
    )


def original(b):
    b.page("author-original", LABEL, "Two writers on the first 411 pairs")
    c = data("author-results")["author"]["coverage"]
    b.lead(
        "The first study used 347 pairs requiring preservation and 64 requiring revision. We kept that selection separate. It helps explain why writing more often did not translate directly into exposure."
    )
    b.para(
        "Use the eventual edits to choose where to look, as in the earlier study. Treat the nine pairs withheld from Opus as lacking a note. A second comparison omits those nine pairs from both writers. The restricted comparison leaves 339 to preserve and 63 to revisit."
    )
    old = rows("forecast-cases")
    new = {(r["id"], r["earlier"]): r for r in rows("author-cases")}
    tab = []
    for need, name in (("preserve", "Keep"), ("revise", "Revisit")):
        left = [r for r in old if r["kind"] == need]
        right = [new[r["id"], r["earlier"]] for r in left]
        assert len(left) == (347 if need == "preserve" else 64)
        for source, model, items in (("earlier", "Qwen4", left), ("new", "Opus", right)):
            z = c[source + "_" + need]
            strict = [r for r in items if int(r["strict"])]
            assert z["strict"]["pairs"] == len(strict)
            assert z["strict"]["jobs"] == len({r["id"] for r in strict})
            tab.append(
                [
                    name + "   /   " + model,
                    len(items),
                    sum(r["status"] == "save" for r in items),
                    len(strict),
                    z["strict"]["jobs"],
                    z["chosen_read"]["jobs"],
                    z["chosen_lookup"]["jobs"],
                ]
            )
    assert [row[3:] for row in tab] == [
        [1, 1, 0, 0],
        [151, 124, 8, 54],
        [0, 0, 0, 0],
        [12, 11, 4, 6],
    ]
    b.grid(
        ["Need  /  writer", "Pairs", "Saved", "Strict", "Jobs", "Read", "Lookup"],
        tab,
        [139, 48, 59, 53, 54, 56, 73],
        dy=23,
        highlight=(1, 3),
    )
    b.caption(
        "Same earlier criteria, same later edit windows.",
        "Saved counts pairs with a note. Strict also requires the entire earlier note to hold and the choice to be explicit. Jobs counts the later openings served if such notes all reached the right worker. The last two columns count jobs reached on an automatic read and on explicit regional lookup at the chosen placement.",
    )
    b.para(
        "Omitting the nine withheld pairs leaves the strict results unchanged. The number of jobs with known preservation needs falls from 212 to 211 and with revision needs from 56 to 55. We have only six pairs where Qwen4 saved, all in the first group. Those six represent just two earlier releases."
    )
    b.para(
        "Across the larger assessment the 109 extra pairs supplied 42 additional supported statements to keep, but no additional jobs reached through regional edit lookup. The initial screen favored contacts near the later change. The broader screen also used issue-driven search."
    )
    b.note(
        "The two authors faced the same project calendar. Nine pairs trace to screened-out releases. The withheld releases do not explain the large difference in writing between these configurations."
    )


def examples(b):
    b.page("author-six", LABEL, "The two releases both writers covered")
    p = selected()[:6]
    q = {(r["id"], r["earlier"]): r for r in rows("forecast-cases")}
    o = {(r["id"], r["earlier"]): r for r in rows("author-cases")}
    assert all(q[x]["status"] == o[x]["status"] == "save" for x in p)
    assert all(q[x]["transfer"] == o[x]["transfer"] == "states" for x in p)
    b.lead(
        "Both writers picked exactly the same lines on both releases. Both stated the relevant distinction on all six applications. We required the rest of the statement to hold as well."
    )
    b.para(
        "In "
        + link("https://github.com/HypothesisWorks/hypothesis/pull/2783", "Hypothesis 2783")
        + ", state for capping a draw had to be local to a thread. The "
        + link("https://github.com/HypothesisWorks/hypothesis/pull/2889", "later fix")
        + " restored a previous cap on nested draws. Both notes preserved thread isolation. Both attached at lines 33–49 of recursive.py. The first candidate was line 16."
    )
    tab = []
    for x, label in zip(
        p,
        [
            "Restore the cap",
            "Discriminator flags",
            "Dictionary output",
            "Class option",
            "Serialization flags",
            "Schema cache",
        ],
        strict=True,
    ):
        t = o[x]
        assert (q[x]["chosen_lookup"], q[x]["first_lookup"]) == (
            t["chosen_edit_lookup"],
            t["first_edit_lookup"],
        )
        tab.append(
            [
                x[0].rsplit("-", 1)[-1],
                label,
                *[
                    int(t[k])
                    for k in (
                        "chosen_edit_lookup",
                        "first_edit_lookup",
                        "chosen_issue_lookup",
                        "first_issue_lookup",
                        "chosen_issue_full",
                        "chosen_edit_full",
                    )
                ],
            ]
        )
    assert [row[3] for row in tab] == [0, 1, 0, 1, 0, 0]
    assert [row[6] for row in tab] == [0, 0, 1, 1, 1, 1]
    b.grid(
        ["Job", "Later use", "Edit", "First", "Issue", "First", "IF", "EF"],
        tab,
        [48, 155, 50, 50, 53, 50, 38, 38],
        align="llrrrrrr",
        dy=20,
        highlight=(0,),
    )
    b.caption(
        "One means the note came back, before applying the support check.",
        "Edit and Issue use regional lookup at the chosen site. Each First repeats it at the first site. Both writers had the same Edit results. Issue uses Opus. IF and EF are whole-file issue and edit lookup at the chosen Opus site.",
    )
    b.para(
        "The other five applications concern "
        + link(
            "https://github.com/s-knibbs/dataclasses-jsonschema/pull/86",
            "Dataclasses JSON Schema 86",
        )
        + ". Both writers said that one leading underscore remained available for user fields. Both chose line 282. The first candidate was lines 175–177. It would have reached two edits that line 282 missed."
    )
    b.para(
        "The Qwen4 note suggested a configurable exclusion rule that the evidence did not show. Opus said only double-underscore names were excluded. The same code could also exclude base fields. Both notes failed the strict check on these five pairs."
    )
    b.note(
        "We named these pairs in advance in paper/writer-examples.md because they contain all strict-format saves by Qwen4 on the first 411 pairs. A format pass alone says nothing about the truth of a statement."
    )


def argo(b):
    b.page("author-argo", LABEL, "Two successive repairs to a label")
    p = selected()[-2:]
    cases = {(r["id"], r["earlier"]): r for r in rows("author-cases")}
    first, second = [cases[k] for k in p]
    assert (first["scope"], second["scope"]) == ("check", "boundary")
    assert (first["grade"], second["grade"]) == ("supported", "exceeds")
    b.lead(
        "Both earlier notes named a test to rerun. Each test protected a useful example. Neither test set out all the conditions for a valid creator label."
    )
    home = "https://github.com/argoproj/argo-workflows/pull/"
    b.head("3758 to 4643")
    b.para(
        "After "
        + link(home + "3758", "Argo capped the label length")
        + ", Qwen4 returned an invalid reply. Opus saved the only site on lines 17–21 of creator.go. The note said to keep the last 63 characters of a long subject and to verify the result as a label. It left open what might happen at the cut."
    )
    b.para(
        "The "
        + link(home + "4643", "next repair")
        + " showed the failure. The suffix could begin with a hyphen. The note correctly stated the existing choice and asked for a check. Only a lookup on the whole file at the later edit returned it."
    )
    b.head("4643 to 4881")
    b.para(
        "Qwen4 declined to save on 4643. Opus chose line 22 over line 6. The new note explained the leading hyphen fix and suggested looking at trailing characters too. The "
        + link(home + "4881", "subsequent change")
        + " needed to handle both ends. But the earlier packet did not establish the asserted order of trimming and truncation. The note failed the strict support check."
    )
    tab = []
    for t, site in ((first, "17–21"), (second, "22")):
        for x, title in (("chosen", site), ("first", "First")):
            tab.append(
                [
                    t["earlier"].split("-")[-1] + "   /   " + title,
                    *[t[x + "_" + k] for _, k in PATHS],
                ]
            )
    b.grid(
        ["Source  /  site", "I read", "I lines", "I file", "E read", "E lines", "E file"],
        tab,
        [122, 59, 63, 54, 61, 66, 57],
        dy=20,
        highlight=(2,),
    )
    b.caption(
        "Every return, even if another claim in the note failed.",
        "I uses the incoming issue and E uses the eventual edit. Lines and file are explicit queries. On 3758 First is the same site. On 4643 it is line 6. Both notes were active when the next worker would have needed them.",
    )
    b.note(
        "These two transitions complete the eight examples selected before the second writer ran. Earlier readings of these issues had already identified the successive qualifications. No repair result is attributed to seeing the advice."
    )
