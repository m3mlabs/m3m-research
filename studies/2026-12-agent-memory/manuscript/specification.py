"""One test per public repair and the point at which its requirement was expressed."""

from .layout import data, link, rows

SYM = "https://github.com/sympy/sympy/"
XP = "https://github.com/pydata/xarray/pull/"
HP = "https://github.com/HypothesisWorks/hypothesis/"
TIMES = [
    ("Request", "request"),
    ("With comments", "comments"),
    ("Later", "later"),
    ("Unstated", "uncited"),
]
PANELS = [("Earlier change", "strong"), ("Issue packet", "triage"), ("Checkout", "ticket")]


def grades():
    return {
        (r["labels"], r["panel"], r["group"], r["endpoint"]): r
        for r in rows("specification-grades")
    }


def timing(b):
    d = data("specification-results")["first"]
    a = d["all"]
    assert (a["prior"], a["added"], a["decisions_added"]) == (97, 24, 6)
    b.page("decision-time", "15   /   Issue discussion", "Was the decision available in time?")
    b.lead(
        "A handoff can preserve something a team knows. A test written during review can require a choice the team has yet to make. We looked at one test for each of the 167 public repairs."
    )
    b.para(
        "We picked one originally failing test by a hash of its name and the assignment. We described the behavior at the failure before comparing it with the issue and review. A specific proposal counted, even when someone disagreed. We recorded the first source that specified the behavior."
    )
    tab = []
    for group, label in (
        ("thread", "Earlier comments"),
        ("none", "No comments"),
        ("all", "All repairs"),
    ):
        r = d[group]
        tab.append([label, r["n"], *[r["counts"]["timing"].get(k, 0) for _, k in TIMES]])
    b.grid(
        ["Issue history", "Jobs", "Request", "+ Comments", "Later", "Unstated"],
        tab,
        [131, 54, 74, 89, 60, 74],
        highlight=(2,),
        dy=24,
    )
    b.caption(
        "First direct support in retained text.",
        "The first two sources predate the pull request. Later includes its description and the discussion through integration. Unstated allows partial clues and contrary proposals. Code, tests and external sources could still resolve the question.",
    )
    b.head("When comments supplied the distinction")
    b.para(
        "For 32 repairs the comments supplied a requirement the request alone left open. In the fixed packet, adding a note gained six repairs and lost none, moving passes from 21 to 27. Adding the comments themselves yielded 26. One base evaluation was uncertain."
    )
    b.para(
        "On those same 32 jobs in the checkout, search readers already passed 29. Linking the note gained none and lost one. Appending the discussion gave 30. These descriptive groups come from a retrospective audit. We knew earlier outcomes when we designed it."
    )
    b.head("When the choice came later")
    b.para(
        f"In 24 cases the first direct support appeared later. In six we also found an explicit choice between alternatives. For example, the {link(SYM + 'issues/21659', 'SymPy request')} asked for a better error if the caller reversed two inputs. Four days later, after someone had implemented a clearer error, the team {link(SYM + 'pull/21662#issuecomment-870631528', 'chose to accept both orders')}. The linked worker supplied the requested error and failed."
    )
    b.note(
        "The 24 include ordinary documentation of choices. A timestamp on a saved message cannot tell when someone first knew a rule. We kept all jobs and grades. The appendix distinguishes the later requirements from rules already present in the code."
    )


def method(b):
    d = data("specification-results")
    r = d["first"]
    a = r["all"]
    assert (a["request_events"], a["comments_events"], a["late_events"]) == (167, 485, 905)
    assert data("specification-calibration")["match"] == {"1": 167}
    b.page("spec-method", "Appendix   /   Requirements", "Reading the tests against the record")
    b.lead(
        "One repair had 43 target tests. Another 121 had one each. We gave each job a single vote. The audit describes a sample of test obligations within these repairs."
    )
    b.para(
        "Among checks failing before and passing after the integrated change, we took the lowest SHA-256 digest of job, null byte and test name. Each opening failure reproduced with the eventual tests in place. We matched 165 requirements to a reported line. In Hypothesis 3152 the trace named the enclosing context. In 3920 we used the definition of a generated example."
    )
    b.para(
        "We hid the current conversation and reader results when identifying the requirement. We saved these descriptions, then inspected the retained texts by phase. We counted inline examples, explicit proposals and their endorsements. Each body entered at its latest creation, edit or review submission time. Reading by phase can miss earlier versions."
    )
    t = []
    for label, tag in (
        ("Requests", "request"),
        ("Comments", "comments"),
        ("Together", "early"),
        ("Later", "late"),
    ):
        q = a["counts"][tag]
        t.append([label, *[q.get(z, 0) for z in ("D", "B", "P", "X", "N")]])
    b.grid(
        ["Phase", "Direct", "Both", "Partial", "Contrary", "None"],
        t,
        [118, 71, 69, 73, 87, 64],
        dy=21,
        highlight=(2,),
    )
    b.caption(
        "167 assignments per row.",
        "Both includes a competing course. Contrary has only a competing course. Two jobs needed the request and comments together. None includes an absent discussion. We read 167 requests, 485 early comments and 905 later events.",
    )
    b.head("Record coverage")
    b.para(
        "There were 164 surviving pull request descriptions. Forty assignments had only that description after opening. Among the 127 with additional discussion, 23 had direct support only later. Seven of all 24 later cases had only contrary advice earlier. Removing SymPy left 46 early, ten later and 34 unstated across 90 jobs."
    )
    b.para(
        "One AI assessor made all judgments. We repeated 31 cases with a direct conflict or recorded choice and 40 others selected by digest. With earlier labels hidden, early support agreed on 69 of 71, new late support on 70 and the exact timing group on 67. Replacing the 71 ratings gives 99 early and 23 newly supported later."
    )
    b.note(
        "Excluding support the assessor marked sensitive to a narrower reading leaves 66 early and 28 newly supported later. This is sensitivity to interpretation. It cannot bound errors by the same reader."
    )


def strata(b):
    g = grades()
    b.page("spec-strata", "Appendix   /   Requirements", "How did the repairs change?")
    b.lead(
        "We compared both the selected test and the full evaluation. The same jobs can appear in all three experiments, with different information and different interventions."
    )
    matrix = []
    for label, panel in PANELS:
        for pos, (title, group) in enumerate(TIMES):
            key = ("first", panel, group)
            r = g[key + ("full",)]

            def passes(test):
                row = g[key + (test,)]
                return " / ".join(row[a] for a in ("archive", "summary", "source"))

            matrix.append(
                [
                    label if pos == 0 else "",
                    title,
                    r["n"],
                    passes("selected"),
                    passes("full"),
                    r["summary_vs_archive_win"],
                    r["summary_vs_archive_loss"],
                ]
            )
    b.grid(
        ["Study", "First support", "N", "Test", "Job", "Up", "Down"],
        matrix,
        [90, 93, 35, 90, 90, 38, 46],
        dy=18.3,
        highlight=(1, 5, 9),
        align="llrrrrr",
    )
    b.caption(
        "Passing edits in base / note / source order.",
        "Source gives an earlier excerpt in the first study and the discussion in the others. Up and Down compare full repairs with a note against base. The checkout makes the same discussion available even on base. Its linked readers can also choose to seek it out.",
    )
    b.head("Checks on the six gains")
    b.para(
        "In the highlighted packet row, six additional repairs passed with a note. Removing the gain on the uncertain run leaves five. Four correspond to our separate code interventions on skip handling, enum validation, keyword dispatch and recursive comparison. The other two concern a type alias and a limit. With second readings substituted, the group has 30 jobs and the packet rises from 20 to 25. The checkout falls from 27 to 26."
    )
    b.para(
        "The estimates retain all five missing edits, two in the earlier excerpt, one in the discussion packet and two with the link in the checkout. We shared responses for 12, five and five duplicate assignments respectively. The selected test states agreed across both executions wherever an edit was available."
    )
    b.note(
        "These splits were made after seeing outcomes. Most readers could infer some requirements from code. A grade change can be due to another test. We did not use these counts to select a new primary comparison."
    )


def choices(b):
    d = data("specification-results")
    a = d["first"]["all"]
    assert (a["decision_any"], a["reversal"], a["reversals_added"]) == (8, 4, 2)
    b.page("spec-review", "Appendix   /   Requirements", "A proposal can change in review")
    b.lead(
        "We asked for two pieces of evidence to call something a decision in review. Someone had to consider a competing course and explicitly choose the tested behavior. A merge alone was insufficient."
    )
    b.para(
        "Of eight such decisions, six concerned a requirement with direct support only later. Four changed course after a proposal, including two where the eventual behavior had already been suggested before review. A reversal in the conversation can restore the original request."
    )
    b.head("Where an old answer would be incomplete")
    b.para(
        f"In {link(XP + '3527#discussion_r346391603', 'xarray 3527')}, a request for a group quantile operation left open what to do with its scalar coordinate. After discussing its consistency with other outputs, the author {link(XP + '3527#discussion_r346400861', 'kept the coordinate')} and changed the tests."
    )
    b.para(
        f"In {link(HP + 'pull/3063#discussion_r692163705', 'Hypothesis 3063')}, a reviewer suggested checking all the base types for compatibility. A counterexample persuaded the reviewer that {link(HP + 'pull/3063#discussion_r692241825', 'one matching type could suffice')}. We counted that generalization as sensitive to the reading of the example."
    )
    b.head("Where review returned to a prior answer")
    b.para(
        f"In {link(XP + '3649#issuecomment-568067947', 'xarray 3649')}, the motivating example used default filling. The author favored rejecting by default during review, {link(XP + '3649#issuecomment-568109804', 'then agreed')} to keep the stricter check optional. A record of one intermediate proposal would have pointed the next reader the wrong way."
    )
    b.para(
        f"Explicit support can coexist with a serious alternative. For {link(SYM + 'issues/22626', 'SymPy 22626')} the discussion supplied a reason to retain the default for existing callers. A later {link(SYM + 'pull/23580#issuecomment-1262555508', 'choice of name and default')} settled how to expose the option. Treating every earlier mention as authorization would collapse those two events."
    )
    b.head("Where the assessor disagreed with the first reading")
    b.para(
        f"A {link(SYM + 'pull/26546#issuecomment-2079526144', 'SymPy correction')} counted as a decision only on the first reading. A {link(XP + '4248', 'comparison of two names in xarray')} qualified only on the second. In {link(HP + 'pull/2970', 'Hypothesis 2970')} each reading found an explicit preference for the original function. Only the second treated it as a reversal."
    )
    b.note(
        "Substitution leaves eight decisions but five reversals. The file specification-language.csv gives the request, first cited addresses, supporting and competing evidence, selections, test and assessor’s reasoning. specification-again.csv retains the second readings."
    )


def arguments(b):
    d = {(r["id"].split("-")[-1], r["arm"]): r for r in rows("order-cases")}
    assert len(d) == 17 and all(
        r["stable"] == "1" and r["matches"] != "0" and r["lost"] == "0" for r in d.values()
    )
    b.page("spec-arguments", "Appendix   /   Requirements", "Two ways to handle a reversed call")
    b.lead(
        "In the same vector library, the same symptom led to different decisions. Reusing the first answer in the second method produced the expected derivative. That violated the second contract."
    )
    b.para(
        f"On June 25, 2021, a user asked for a clearer error in {link(SYM + 'issues/21659', 'orient_axis')}. A contributor {link(SYM + 'pull/21662#issuecomment-870221720', 'reported implementing one')}. Reviewers then {link(SYM + 'pull/21662#issuecomment-870605616', 'proposed swapping the inputs')} internally. On June 30 they {link(SYM + 'pull/21662#discussion_r661162208', 'caught a vacuous check')} comparing two empty returns. The revised test compared rotation matrices."
    )
    b.para(
        f"In April 2022, 616 first-parent steps after integration, {link(SYM + 'issues/23366#issuecomment-1099652947', 'another issue')} asked for a better error in Vector.diff. The {link(SYM + 'pull/23372', 'new test')} required a particular subclass of TypeError. The earlier test for accepting either order in orient_axis was still in the repository."
    )
    b.grid(
        ["Checkout reader", "Orientation", "Grade", "Differentiation", "Grade"],
        [
            ["Search", "Swap inputs", "Pass", "TypeError", "Fail"],
            ["Linked", "TypeError", "Fail", "VectorTypeError", "Pass"],
            ["Expanded", "TypeError", "Fail", "VectorTypeError", "Pass"],
            ["Integrated", "Swap inputs", "Pass", "VectorTypeError", "Pass"],
        ],
        [119, 104, 58, 140, 61],
        align="lllll",
        dy=21,
        highlight=(3,),
    )
    b.caption(
        "Two selected disagreements.",
        "Each opening version raised AttributeError on the reversed example. The successful code in each comparison matched the accepted syntax tree. All edits worked on the correctly ordered inputs.",
    )
    b.head("Changing only the disputed action")
    b.para(
        "We switched the swap and the explanatory error in all three rotation edits. In differentiation we added or removed a guard that raised a plain TypeError before the existing validator. Every change reversed its grade without breaking another test. In a seventh intervention we swapped the arguments to the derivative. The call computed the right vector and failed the required rejection."
    )
    href = (
        SYM
        + "blob/2e33d0d37ee1f55539e99f56d8d3558f5782c7b6/sympy/physics/vector/frame.py#L1450-L1453"
    )
    b.para(
        f"All three differentiation readers received {link(href, 'the specific exception in the validator')} through Grep before editing. No note supplied its name. The search reader still put its own exception first. Knowing where the old code was did not dictate a choice."
    )
    b.note(
        "We ran both tests and independent calls twice on 17 versions. All outcomes repeated. These post hoc changes identify the consequence of the code. They cannot establish why a worker wrote it."
    )


def spelling(b):
    d = data("tuple-results")
    assert (d["all"]["syntax_passed"], d["all"]["syntax_full"], d["all"]["distinct"]) == (
        19,
        16,
        13,
    )
    b.page("spec-tuple", "Appendix   /   Requirements", "What does a failed example mean?")
    b.lead(
        "All 17 Opus attempts at one bug failed. Sixteen passed the full file when a single check accepted a second spelling of the same Python assignment."
    )
    b.para(
        f"In {link(HP + 'issues/3236', 'Hypothesis 3236')}, a generated reproduction failed to expose the bug. A call returned a wrapper containing one value. The printed example assigned the entire wrapper to a variable. The report and {link(HP + 'issues/3236#issuecomment-1046901110', 'a proposed change')} showed how a comma would unpack it."
    )
    b.grid(
        ["Assignment", "Bound value", "Exact check", "Syntax check"],
        [
            ["v1 = multiple(42)", "Wrapper", "Fail", "Fail"],
            ["v1, = multiple(42)", "42", "Fail", "Pass"],
            ["(v1,) = multiple(42)", "42", "Pass", "Pass"],
        ],
        [162, 100, 107, 113],
        align="llll",
        highlight=(1,),
    )
    b.caption(
        "Reduced program.",
        "We used the actual wrapper and a check that the value differed from 42. Only the first line hid the failure. In the tested output the right side calls state.populate_bundle(). The integrated test required parentheses.",
    )
    b.head("Replaying all the attempts")
    b.para(
        "We collected every assignment of this job across seven studies, including repeats. All 17 Opus submissions and both usable Qwen edits printed the comma without parentheses. Seven other Qwen outputs could not be applied. The 19 submitted repairs represented 13 distinct file versions."
    )
    b.para(
        "In a second evaluation we compared the parsed assignment with the expected syntax tree, ignoring positions. We kept the other 69 tests unchanged. All 19 passed that comparison. One Opus repeat still failed eight other tests. The two Qwen edits also added a comma for ordinary results. They still failed three and four other tests."
    )
    b.para(
        "Both grading versions and the independent example repeated on every distinct submission and both controls. No other test verdict changed. The search, note and discussion copies in the checkout each went from failing to passing."
    )
    b.head("Why the distinction matters for training")
    b.para(
        "A reward for passing this file would penalize the proposed solution even with perfect recall. A reward for reproducing the example alone would accept three submissions with other failures. The two signals answer different questions. We would keep both when assessing a handoff."
    )
    b.note(
        "One deliberately selected issue. A project can require a precise display format. The diagnostic separates agreement with that format from reproducing the bug. We retained the exact test in all original comparisons."
    )


def article(a):
    a.head("Could an earlier worker have known the answer?", 2)
    a.p(
        "After seeing the results we audited one originally failing test per repair, chosen by digest. We recorded its requirement before comparing it to the discussion. Of 167 obligations, 65 had direct support in the opening issue and 32 more with the early comments. Another 24 first appeared after the pull request opened, including six explicit choices between alternatives. The other 46 had no direct support in the retained prose. A proposal counted even with competing advice. There could still be evidence in code."
    )
    a.p(
        "On the 32 jobs where comments added a missing requirement, the fixed packet gained six repairs with a note and lost none, rising from 21 to 27. One base run was uncertain. With the source openly available in the checkout, passes went from 29 to 28. This split is exploratory. One assessor repeated 71 ratings. Substituting those readings left 30 such jobs and changes of five and minus one."
    )
    a.p(
        "Two requests to the same SymPy library asked for better errors when arguments were reversed. In the first, reviewers decided to accept either order.",
        (
            "SymPy, change of approach to reversed rotation inputs, pull request 21662, June 29, 2021.",
            "reversed rotation inputs",
            SYM + "pull/21662#issuecomment-870605616",
        ),
        " The linked reader supplied the requested error and failed. In the second the team required a particular exception.",
        (
            "SymPy, error on a reversed differentiation call, pull request 23372, April 2022.",
            "reversed differentiation call",
            SYM + "pull/23372",
        ),
        " All three checkout readers received the line raising that exception through ordinary search. The search reader put a generic error before it. We reversed the disputed action in each of the six edits. All six grades flipped. Applying the neighboring rule of accepting either order produced the correct derivative and failed the test.",
    )
    a.p(
        "A test can also enforce the spelling of a solution. For a bug in Hypothesis, a proposed correction added a trailing comma to unpack a single result.",
        (
            "Hypothesis, example of unpacking a multiple result, issue 3236, February 21, 2022.",
            "unpacking a multiple result",
            HP + "issues/3236#issuecomment-1046901110",
        ),
        " All 17 Opus attempts did that. The new test also required parentheses. When we allowed the same Python syntax tree, 16 passed the entire file. One still failed eight other tests. This is one selected issue with repeated solutions. We kept the exact tests in all comparisons.",
    )
