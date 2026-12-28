"""Same-issue handoffs and the limits of a successful decision check."""

from .figures import point, result
from .layout import DIM, HEAVY, INK, LINE, MONO, SANS, TEAL, WARM, L, R, ci, data, diff, link, rows


def source(i, text):
    note = rows("thread-effects")[i - 1]
    assert int(note["number"]) == i and note["target_ref"].startswith("https://github.com/")
    return link(note["target_ref"], text)


def triage(b):
    b.page("triage", "15   /   Issue discussion", "What was missing from the ticket?")
    b.lead(
        f"A {source(12, 'SymPy discussion')} asked whether a negative number of terms in an expansion should be an error. The ticket left room to return a better expression. Readers given the thread or a short handoff rejected the input. Two attempts with the base packet tried to correct the expression."
    )
    b.para(
        "For 114 of the 167 public jobs we recovered comments written before the pull request opened. We kept every eligible job. A fresh Opus writer read only the issue excerpt and its dated discussion. For each issue we ran three Opus repair conditions in random order. All received the same base packet as in P+."
    )
    b.grid(
        ["Addition to issue, code and search", "Solved", "Gains", "Losses", "Net, pp"],
        [
            ["None", 75, "-", "-", "-"],
            ["Full discussion", 85, 15, 5, "+8.77"],
            ["Handoff from triage", 85, 14, 4, "+8.77"],
        ],
        [212, 66, 64, 65, 75],
        highlight=(2,),
        dy=23,
    )
    b.caption(
        "Table 7.",
        "Gains and losses compare each addition with the new base. The two additions exchanged six wins apiece. The writer abstained five times. Each such handoff inherited the matching base response.",
    )
    x, y = point("triage-archive"), point("triage-source")
    assert (x["gained"], x["lost"], y["gained"], y["lost"]) == (14, 4, 6, 6)
    b.head("How strong is the evidence?")
    b.para(
        f"The paired 97.5% interval for the handoff against the base was {ci(x, 2)} percentage points. The t test gave p = 0.018. The exact paired test gave 0.031, above the two-comparison cutoff of 0.025. The more conservative bounded interval includes zero. We treat the direction as promising and the magnitude as uncertain."
    )
    b.para(
        f"Against the full discussion the handoff difference was zero, with an interval of {ci(y, 2)} points. The discussion itself gained 8.77 points against the base, with a descriptive 95% interval of 1.14 to 16.41. Counting zero effect for the 53 requests with no discussion would put both gains at 5.99 points across the 167."
    )
    b.head("Why this changes the product question")
    b.para(
        "The issue number already connects these comments to the work. Supplying the thread was competitive and cheaper for one reader. An extra record needs a reason to exist, such as a source that will lapse, a decision needed under another issue number, or enough reuse to repay the writing cost."
    )
    b.note(
        "J is a supplementary study of direct delivery across sessions on one issue. All readers received fixed search results and edit windows. This comparison bypasses discovery and the m3m client. It cannot establish the effect of deploying m3m."
    )


def behavior(b):
    b.page("decisions", "15   /   Issue discussion", "Which decisions reached the code?")
    b.lead(
        "Nine of the ten net gains with a handoff came from 45 issues where a comment distinguished two behaviors a caller could observe. That includes proposals the team had yet to settle."
    )
    tally = result("thread")
    matrix = []
    for label, s in [
        ("New choice", "choice"),
        ("How to implement", "approach"),
        ("Additional evidence", "evidence"),
        ("Already stated", "repeat"),
        ("Logistics", "logistics"),
    ]:
        r = tally["class/" + s]
        matrix.append(
            [label] + [r.get(k, 0) for k in ("n", "repeat_base", "archive", "source", "summary")]
        )
    b.grid(
        ["Point in discussion", "Jobs", "Old base", "Base", "Thread", "Note"],
        matrix,
        [154, 54, 74, 64, 73, 63],
        highlight=(0,),
        dy=19,
    )
    b.caption(
        "Whole repairs passing.",
        "The old base is P+ on the same jobs. We chose one point per issue before viewing the new edits, prioritizing observable behavior, then implementation and then evidence. These subdivisions are descriptive.",
    )
    b.head("A narrower, executable question")
    b.para(
        "In 24 of the 45, a target test directly enforced the choice. Before reading the submissions we wrote a small program for each. Could a keyword-only wrapper still receive the argument? Would an invalid test still point to the original function? Every program distinguished the starting tree from the accepted fix in two runs."
    )
    b.para(
        "The base passed 15 of 24 checks, with one more uncertain. The handoff and the full discussion passed the same 20. Each gained six and lost one against the base. Five gains also turned into complete repairs. The one loss also failed the whole task."
    )
    decision_strip(b)
    b.head("Change the code and test the explanation")
    b.para(
        "We added the implicated choice to each of the five failing base repairs and removed it from each of the ten successful counterparts. Four of the five bases then passed. All ten withdrawals failed. These checks establish which code mattered on these jobs. They cannot reconstruct the agent’s reasoning."
    )
    b.note(
        "Four of the five gains followed an unsettled suggestion. A suggestion can also mislead. In mpmath a proposed test for zero imaginary part changed a complex result to a real one. The reader of the full thread followed it and failed. The note reported the same idea, yet its reader kept the input-type check and passed."
    )


def decision_strip(b):
    paired = {}
    for r in rows("choices-study"):
        if r["number"] != "38":
            paired.setdefault(int(r["number"]), {})[r["side"]] = r["trial1"] == "pass"
    codes = sorted(
        [(int(v["archive"]), int(v["summary"]), n) for n, v in paired.items()],
        key=lambda z: [(1, 1), (0, 1), (0, 0), (1, 0)].index(z[:2]),
    )
    assert len(codes) == 24 and all(v["source"] == v["summary"] for v in paired.values())
    assert [r[:2] for r in codes] == [(1, 1)] * 14 + [(0, 1)] * 6 + [(0, 0)] * 3 + [(1, 0)]
    b.text(L, b.y + 10, "TEST OF THE CHOICE", HEAVY, 8.2, DIM, track=0.35)
    b.text(
        R, b.y + 10, "Each column is one issue    /    Dark squares pass", SANS, 8.6, DIM, "right"
    )
    for i, desc in enumerate(["Base", "Thread or handoff"]):
        y = b.y + 23 + 15 * i
        b.text(L, y + 5, desc, SANS, 9.4, INK)
        for j, row in enumerate(codes):
            x = L + 103 + j * 15.9
            color = (TEAL if i else INK) if row[i] else LINE
            b.rect(x, y - 4, 11, 11, color)
    b.space(52)
    b.note(
        "Fourteen passed in both conditions. The six gains include one uncertain base result. Three passed in neither. The final column is the loss."
    )


def sources(b):
    b.page("thread-source", "Appendix   /   Issue discussion", "How much did the discussion add?")
    b.lead(
        "The 114 threads contained 485 comments. The first comment preceded the pull request by a median 6.4 days and the last by 0.89 days. A job often picked up an active conversation."
    )
    b.para(
        "We included only material that existed before opening, using the later of creation and last modification. A missing or edited-away remark is unobservable. The earliest eligible comment was at least a week old in 56 jobs. A different set of 56 exceeded the 460-token handoff allowance. The two groups shared 31 jobs."
    )
    tasks = rows("triage-writers")
    scores = {r["id"]: r for r in rows("thread-effects")}
    cases = []
    for key, bound, lo, hi in [
        ("lead", 604799, "Under a week", "At least a week"),
        ("count", 1, "One comment", "Several comments"),
        ("source_tokens", 460, "Up to 460 tokens", "Above 460 tokens"),
    ]:
        for flag, description in enumerate((lo, hi)):
            group = [scores[t["id"]] for t in tasks if (int(t[key]) > bound) == bool(flag)]
            solved = [sum(int(t[v]) for t in group) for v in ("archive", "source", "summary")]
            cases.append(
                [description, len(group), *solved, diff((solved[2] - solved[0]) / len(group))]
            )
    b.grid(
        ["Issue history", "Jobs", "Base", "Thread", "Note", "Net, pp"],
        cases,
        [155, 53, 55, 71, 58, 90],
        dy=19,
        highlight=(1, 5),
    )
    b.caption(
        "Prespecified splits.",
        "Net is the handoff gain over the base. Each pair of rows counts all 114 jobs once. We did not randomize arrival times or thread length. A difference between rows can reflect the kinds of tasks that generate extended discussion.",
    )
    b.head("How much help came close to an answer?")
    b.para(
        "Eighty discussions contained a specific code proposal or algorithm. On those jobs the base solved 53, the thread 62 and the note 64. On the other 34 the counts were 22, 23 and 21. A proposed implementation can supply most of the solution. This is a serious limit on interpreting the gain as transfer of a general rule."
    )
    b.para(
        "For 29 nominations a historical failing test enforced the distinction. In 55 the suggestion fit the solution without such a test. Fifteen conflicted with the solution or tests, three were uncertain and 12 offered no new point. These distinctions require hindsight. A writer at the time could not use this filter."
    )
    b.para(
        "Among the 15 conflicts the base solved ten, the full discussion eight and the note eleven. Fourteen of the 15 notes stated the nominated point. The submission itself determined whether a questionable proposal became an error."
    )
    b.note(
        "Enrollment and content stages are in triage.md and triage-content.md. The assessor had seen related tasks and some historical patches. The initial nominations preceded the formal comparison to the accepted changes. All three ratings, including handoff fidelity, were sealed before J repair grades were opened."
    )


def probes(b):
    b.page(
        "thread-probes", "Appendix   /   Issue discussion", "A choice can pass in a failed repair"
    )
    b.lead(
        "Of 102 handoffs with a nominated point, 92 stated it, eight weakened it and two omitted it. Accurately recording a proposal can preserve an error."
    )
    b.para(
        "Of 109 nonempty notes, all identified a dated source. Eighty-nine reproduced a comment identifier. Of 24 choices checked directly, 22 were stated, including 20 with the nominated identifier. We found four clear unsupported claims and 37 uncertain cases across the full panel. Inferring a speaker’s authority was a recurring problem."
    )
    b.para(
        f"For example, a note about {source(103, 'Hypothesis issue 3328')} accurately summarized a proposed counter. It also said nobody had specified a desire to skip the test. Both the title and the report had done so. A precise link lets a reader check an assertion even when the summary gets it wrong."
    )
    group = result("choices")["groups"]
    table = []
    for key, label in [
        ("earlier", "Earlier base"),
        ("archive", "New base"),
        ("source", "Discussion"),
        ("summary", "Handoff"),
    ]:
        r = group["all/" + key]
        table.append(
            [
                label,
                group["agreement/yes/" + key]["correct"],
                group["agreement/open/" + key]["correct"],
                r["correct"],
                r["focal"],
                r["resolved"],
            ]
        )
    b.grid(
        ["Reader", "Settled / 14", "Open / 10", "All / 24", "Target test", "Whole task"],
        table,
        [100, 80, 77, 66, 76, 83],
        dy=21,
        highlight=(2, 3),
    )
    b.caption(
        "24 of 45 choices.",
        "Fourteen of 21 settled and ten of 24 open choices had a target test. The first three numeric columns count passes on the narrower programs. The fourth counts the nominated historical test. The last requires the entire grader. The new base had one unclassified exception on a mixed skip and failure.",
    )
    b.head("Six partial successes on two jobs")
    b.para(
        "All four xarray 3228 submissions named the missing variable and explained the problem. All failed on literal wording in two test files. All added quotation marks. One also expanded the explanation."
    )
    b.para(
        f"In {source(42, 'dataclasses-jsonschema issue 54')} only the handoff and discussion readers implemented the proposed class keyword. Their output dictionaries passed our check. The schemas lacked the read-only flag or omitted the computed properties altogether."
    )
    b.para(
        "These were the only choice passes without complete success. We traced all six, five distinct edits, to the same failed tests on rerun. A score for the full task alone would hide both partial implementation and sensitivity to wording."
    )
    b.note(
        "We adjusted three programs on the reference trees alone. The changes were an older import path, enabling the affected deadline wrapper and checking the correct callback argument. All final controls passed twice. We requested 120 words. Seventeen notes exceeded that target. None reached the 460-token hard limit."
    )


def splits(b):
    b.page("thread-splits", "Appendix   /   Issue discussion", "Why did two readers disagree?")
    b.lead(
        "The three readers all succeeded on 68 jobs and all failed on 21. Exactly one reader differed on each of the remaining 25. That creates 50 unequal pairs, two per job."
    )
    d = data("thread-splits")
    assert d["jobs"] == 25 and d["pairs"] == 50
    counts = d["counts"]
    items = []
    for label, code in [
        ("Tested choice differs", "Different"),
        ("Same choice", "Shared"),
        ("Other requirement", "Separate"),
        ("No new point", "None"),
        ("No usable edit", "Format"),
        ("Evidence unclear", "Open"),
    ]:
        line = [label]
        for pair in ("summary_minus_archive", "source_minus_archive", "summary_minus_source"):
            line.append(
                " / ".join(str(counts.get(pair + "/" + code + "/" + k, 0)) for k in ("win", "loss"))
            )
        items.append(line)
    b.grid(
        ["Why they split", "Note vs base", "Thread vs base", "Note vs thread"],
        items,
        [151, 103, 114, 114],
        dy=19,
        highlight=(0,),
    )
    b.caption(
        "Wins / losses for the first reader.",
        "The judgment uses the edits, earlier comments and failing tests. The five gains on the first line concern the same five jobs in both comparisons against the base.",
    )
    b.head("One repeat can change the interpretation")
    b.para(
        "The same base prompt in P+ passed 77 jobs. Against that sample the fresh base won five and lost seven. The mean shift was -1.75 points with a 95% interval from -7.79 to 4.28. Eight of the 25 split jobs switched base grade. Only four retained an identical parsed base edit."
    )
    b.para(
        f"In {source(74, 'Hypothesis 3455')}, all the attempts stopped on a skip. Only the new base left earlier failures in the queue. The handoff and the thread both specified that they should be dropped. The first base had found that rule without either source."
    )
    b.head("Precision and test stability")
    b.para(
        "Giving each of eight projects equal weight yields a handoff gain of 10.16 points over the base and -1.64 against the thread. Leaving out one project at a time gives 7.61 to 11.32 and -2.17 to 0.95, respectively. Five projects favored the handoff over the base and three tied. Reversing signs by project gives a tail of 0.0625."
    )
    b.para(
        "The distribution-free interval under job independence runs from -3.36 to 22.38 points against the base and -11.30 to 11.30 against the discussion at 97.5%. Allowing for all 16 comparisons together widens these to -6.05 to 25.17 and -13.89 to 13.89. The exact and bounded analyses temper the job-level t result."
    )
    b.note(
        "Two test runs agreed on all 288 distinct applicable edits, including 56 with existing reruns. One base collection error bounds the handoff gain at 7.89 to 8.77 points on these tasks. The 31 separate failure traces reproduced every verdict. Hypothesis 3920 showed four failing tests in the trace and five in both original evaluations."
    )


def interventions(b):
    b.page("thread-changes", "Appendix   /   Issue discussion", "Remove a decision and test again")
    d = data("triage-trial-results")
    assert sum(r["result"] for r in d["add"]) == 4 and not any(r["result"] for r in d["remove"])
    assert all(v["stable"] for group in d.values() for v in group)
    b.lead(
        "We knew the outcomes when we selected these cases. We then froze 23 changes, limited them to the original edit locations and ran the historical grader on each twice. All verdicts repeated."
    )
    b.para(
        "For each gain tied to a nominated choice, we added it to the failing base and withdrew it independently from the two passing submissions. The narrow program identified the same four rescues. The fifth raised an unclassified exception. Every withdrawal changed just one historical test result."
    )
    b.grid(
        ["Job", "Change tested", "Add to base", "Remove from both"],
        [
            [12, "Reject a negative count", "Pass", "Both fail"],
            [41, "Preserve keyword dispatch", "Pass", "Both fail"],
            [67, "Recurse on nested equalities", "Pass", "Both fail"],
            [74, "Discard earlier failures on skip", "Pass", "Both fail"],
            [86, "Accept the option name", "Fail", "Both fail"],
        ],
        [40, 210, 94, 138],
        dy=20,
        align="llrr",
        highlight=(4,),
    )
    b.caption(
        "Issue schedule numbers.",
        "Case 41 repeats a known variant from the P+ inspection. Case 86 tests the public keyword by itself. Allowing the name leaves the unknown value handling unresolved as well as an earlier union regression.",
    )
    b.head("A precise but unsafe shortcut")
    b.para(
        f"In {source(65, 'mpmath 854')}, testing whether the input was complex in addition to checking the imaginary part reproduced the handoff edit exactly. Omitting that guard reproduced the discussion edit. Only the test of log1p changed. A suggestion and its faithful summary left the same trap for both workers."
    )
    b.head("Where our own attempt failed")
    b.para(
        f"Both additions in {source(72, 'Hypothesis 2970')} supplied the requested handle but pointed it at a wrapper. Changing the fuzz target in each repaired the fuzzing test alone. In four other variations we tried to refer to the original function. Our edit introduced a NameError because the helper only received its name. The accepted solution also changed the caller. None of the six variations passed."
    )
    b.note(
        "Those four failures expose a defect in our attempted intervention. They say nothing about the effect of correctly passing the original function. We retained all of them under the no-retry rule. The evidence archive preserves the frozen plan, the changed test identifiers and both outcomes."
    )


def costs(b):
    b.page(
        "thread-costs", "Appendix   /   Issue discussion", "Would a second reader repay the note?"
    )
    q = data("triage-cost")
    r = q["reference"]
    assert round(r["one"]) == 16502 and r["source"]["first"] == 7
    b.lead(
        "One writer and one reader cost 16,502 input-equivalent tokens per issue. Sending the discussion cost 12,069. The difference was 4,433, with a paired 95% interval from 3,975 to 4,891."
    )
    b.para(
        "Writing the note used 5,218 units. A reader with a note used 11,284, saving 785 against the thread, with an interval of 251 to 1,319. Relative to the base at 11,963 the reader saved 678, with an interval from an increase of 333 to a saving of 1,690. The calculation charges for one writer even on abstentions."
    )
    table = []
    for label, key in [
        ("All", "reference"),
        ("Up to 460 tokens", "shorter"),
        ("Above 460 tokens", "longer"),
    ]:
        item = q[key]
        m = item["source"]
        table.append(
            [
                label,
                item["n"],
                f"{item['mean']['writer']:,.0f}",
                f"{m['reader_saving']['mean']:,.0f}",
                m["first"] or "None",
            ]
        )
    b.grid(
        ["Discussion length", "Jobs", "Writer cost", "Saving per read", "Uses to cover"],
        table,
        [133, 51, 90, 109, 99],
        dy=22,
        highlight=(0,),
    )
    b.caption(
        "Hypothetical repeated use.",
        "Divide the mean writing cost by the mean reader saving and round up. This assumes the same number of uses for every issue, stable savings, no new editorial work and no delivery cost. The threshold ranges from four to 14 across six sets of token weights.",
    )
    savings(b, r["source"]["cost_saved"])
    b.head("The projection is uncertain")
    b.para(
        "With eight comparable readers the point estimate favors writing by 1,061 units, but a paired interval runs from a cost of 2,911 to a saving of 5,033. We applied the multiplier to each observed difference. We observed one reading per condition. These data provide no estimate of actual reuse or of changes to the source between readings."
    )
    b.para(
        "For short threads even the reader alone was 124 units more expensive on average. For long threads, a mean saving of 1,726 units per reader could pay for the writer in four uses. This difference may reflect the questions people debate at length. The split uses Qwen tokens, while cost uses the hosted client’s accounting."
    )
    b.note(
        "Post hoc sensitivity in triage-cost.json. At an illustrative penalty of 50,000 per unresolved job, the single-use margin against the base was -154 units with an interval of -3,752 to 3,445. Equal mean pass rates against the full thread leave the point estimate unchanged. We use assumed weights throughout."
    )


def savings(b, saved):
    start = L + 88

    def at(n):
        return start + 278 * (n + 6000) / 23000

    b.space(3)
    b.text(L, b.y + 7, "USES", HEAVY, 8, DIM)
    b.text(start, b.y + 7, "MORE COSTLY", HEAVY, 8, WARM)
    b.text(at(0) + 13, b.y + 7, "CHEAPER THAN THE THREAD", HEAVY, 8, TEAL)
    b.text(R, b.y + 7, "MEAN SAVING", HEAVY, 8, DIM, "right")
    b.line(at(0), b.y + 11, at(0), b.y + 89, DIM, 0.5)
    for j, i in enumerate([1, 2, 4, 8, 16]):
        r = saved[str(i)]
        y = b.y + 20 + 15 * j
        b.text(L, y + 3, f"{i} reader" + ("s" if i > 1 else ""), SANS, 9.2, INK)
        b.line(at(r["lower"]), y, at(r["upper"]), y, INK, 1.1)
        col = TEAL if r["mean"] > 0 else WARM
        b.dot(at(r["mean"]), y, 2.7, col)
        b.text(R, y + 3, format(r["mean"], "+,.0f"), MONO, 9.2, col, "right")
    b.space(95)
    b.note(
        "Projected saving per issue, including one writer. Lines show paired 95% intervals. The vertical rule marks zero."
    )
