"""Recovering earlier decisions before developers answered questions about them."""

import json

from .layout import DATA, data, link, rows


def discussion(n, word, side="reference"):
    r = rows("before-flow")[n - 1]
    assert int(r["number"]) == n
    return link(r[side + "_url"], word)


def witness(n, key, title):
    matches = [
        v["url"]
        for v in map(json.loads, (DATA / "directed-files.jsonl").read_text().splitlines())
        if v["number"] == n and v["key"] == key
    ]
    assert len(matches) == 1
    return link(matches[0], title)


def example(b):
    d = data("intent-results")["primary"]["all"]
    assert [d[k] for k in ("n", "tasks", "projects")] == [198, 185, 38]
    b.page("why-asked", "13   /   Public histories", "Who still knows why?")
    b.lead(
        f"A {discussion(123, 'Serverless contributor', 'question')} wanted to understand an earlier choice about logging. The {discussion(123, 'reply')} explained that several deployments could need the same role. Where was that decision recorded?"
    )
    b.para(
        f"We could find code for a {witness(123, 'lib/plugins/aws/customResources/resources/apiGatewayCloudWatchRole/handler.js:18-30', 'custom resource')}. A {witness(123, 'W310890488:1-5', 'prior change')} led to an {witness(123, 'W306798511:1-10', 'older discussion')} explaining the risk. In the same account and region, deleting one stack could remove a role needed by another. The older discussion survived. Neither of our short automatic searches supplied that reason."
    )
    b.head("Look for uncertainty as well as citations")
    b.para(
        "A person who cites a decision has found some trace of it. To look for difficulties, we also searched 33,434 public messages from 2,902 assignments. We identified 198 distinct requests about older choices in 185 assignments. We followed each through its own issue and review."
    )
    counts = d["outcome"]
    table = []
    for label, codes in [
        ("Earlier reason or decision reported", "LPCO"),
        ("Explanation of current behavior or new decision", "E"),
        ("Disagreement or continuing uncertainty", "V"),
        ("No resolution observed", "Z"),
    ]:
        count = sum(counts[c] for c in codes)
        table.append([label, count, f"{100 * count / 198:.1f}%"])
    b.grid(
        ["Best answer we observed", "Requests", "Share"],
        table,
        [314, 86, 82],
        dy=22,
        highlight=(0,),
    )
    b.caption(
        "A question could carry its own answer.",
        "We included explicit reports of earlier uncertainty. We counted each topic once per assignment. The 76 reports concern 73 assignments in 24 projects. We could not define a reference answer about the past for the other 122 requests.",
    )
    b.para(
        "Among the 76, a discussion cited an existing source 26 times, invoked experience eight times and reconstructed a reason from current behavior 18 times. Twenty-four reports gave no identifiable basis. We treated each report as a claim to check."
    )
    b.para(
        "Across all 198, on 21 occasions participants described a consequence of uncertainty or misunderstanding. Eleven mentioned a missing source or failed search. These counts can overlap. Silence tells us little about private conversations, time spent or work abandoned."
    )
    b.note(
        "We used an English wording screen and one assessor. The 185 assignments represent 6.4% of this particular collection. Selection, missed requests and judgment errors preclude using that percentage as a rate of memory failure."
    )


def evidence(b):
    p = data("directed-results")["panels"]
    b.page("dated-recovery", "13   /   Public histories", "Did the answer already exist?")
    b.lead(
        "We worked backward from 76 reports of earlier decisions. We could verify 52 in dated sources. In 43 of those, Git alone had enough evidence. Finding that evidence with the question alone was much harder."
    )
    b.para(
        "We fixed the claim before searching. A claim about a reason needed an explicit explanation. A constraint could be demonstrated by a dependency. A contract needed an expectation, test or example. We searched only material older than both the question and the reply."
    )
    table = []
    for label, key in [
        ("Reason", "reason"),
        ("Constraint", "constraint"),
        ("Contract", "contract"),
        ("All reports", "all"),
        ("No answer suggested", "clear"),
        ("Outside SymPy", "other_projects"),
    ]:
        t = p[key]
        table.append(
            [label, *[t[k] for k in ("n", "request", "informed", "either", "prior", "verified")]]
        )
    assert table[3][1:] == [76, 8, 27, 30, 32, 52]
    b.grid(
        ["Request", "Cases", "Asked", "Informed", "Either", "+ Thread", "Directed"],
        table,
        [143, 48, 53, 64, 50, 63, 61],
        dy=21,
        highlight=(3, 4),
    )
    b.caption(
        "Earlier support found.",
        "Asked uses the question and nearby words. Informed uses terms chosen after reading the exchange. Each gets three results per collection. Either credits both searches together. The next column adds earlier messages of the same task. Directed is a separate investigation that also follows references. The last two rows are overlapping subsets.",
    )
    b.head("What a useful record could save")
    b.para(
        "The directed investigation found 21 additional witnesses and withdrew one earlier credit. It often took a symbol, a prior name or a reference from the reply to get there. Two witnesses needed the dated event archive and seven needed additional public conversations. In 24 cases we found useful leads without verifying the exact point."
    )
    b.para(
        "A more realistic question for retrieval is one that does not give away the answer. In 47 such cases, searching the question directly produced four answers. Following the investigation through its sources produced 31. In the Serverless case, a short link from the resource to the earlier discussion could supply a missing search term and the original authority."
    )
    b.note(
        "The directed reading had access to the answer and no fixed reading limit. It establishes that evidence survived in those cases. The difference from the question search is neither a measure of time saved nor an effect on agent performance."
    )


def definition(b):
    v = data("intent-sample")
    q = data("intent-results")
    a = q["readings"]
    assert [v[k]["messages"] for k in ("population", "screen", "control", "assessed")] == [
        33434,
        2236,
        512,
        2748,
    ]
    assert a["reread_n"] == 678 and a["candidates"]["n"] == 555
    b.page("uncertainty", "Appendix   /   Requests about the past", "How to recognize a request")
    b.lead(
        "Start from the discussions available by integration for 2,902 distinct assignments, including seven partial histories. What kind of message would justify looking for an earlier decision?"
    )
    b.para(
        "The frame covers 72 projects. We deduplicated by event URL and used the latest recorded version time, including edits and review submissions. We included issue bodies, pull request descriptions, comments, reviews and inline remarks. A user account can represent a bot."
    )
    b.para(
        "An English expression picked up words about purpose, intention, memory and compatibility in the body of 2,236 messages. We mixed them with 512 nonmatches selected by hash. First we read excerpts with nearby words and expanded tentative positives. We withheld subsequent messages and answers."
    )
    b.head("Distinguishing an old rule from a request for a new one")
    b.para(
        "A question had to concern the intention, continued need or origin of something already in use or previously agreed. We excluded requests about a new proposal, ordinary usage, debugging without a question of intent, suggestions and repeated quotations."
    )
    b.para(
        "The second reading mixed possible questions with 128 negatives from the first. We read all 678 in full with the first answers hidden. In 233 the request was clear both times. Five of the repeated negatives moved to uncertain. We checked 555 candidates in context across 408 assignments with 9,218 events."
    )
    b.grid(
        ["Definition", "Requests", "Jobs", "Projects", "Earlier report"],
        [
            [label, *[q[k]["all"][key] for key in ("n", "tasks", "projects")], q[k]["report"]["n"]]
            for label, k in [
                ("Clear twice, in context", "primary"),
                ("Also tentative, in context", "broad"),
            ]
        ],
        [176, 76, 60, 71, 99],
        dy=21,
        highlight=(0,),
    )
    b.caption(
        "One question per topic and assignment.",
        "Eighteen of the 233 repeated positives duplicated a topic. Other exclusions included questions about new work, assertions and doubtful timing. The broader rule admits contextually clear requests missed or uncertain in one of the isolated readings, including earlier occurrences.",
    )
    b.para(
        "Two strict questions appeared in the 512 nonmatches. The screen misses some requests. We used no extrapolation. The same assessor read both times, could recognize well-known issues and knew other results on these projects."
    )
    b.note(
        "The evidence archive keeps the screen, the two decisions, the contextual explanation and the addresses used to follow the discussion. See intent.md, intent-context.md and intent-follow.csv."
    )


def quality(b):
    x = data("intent-results")
    d = x["primary"]["all"]
    assert d["request"] == dict(R=120, I=75, M=3)
    b.page(
        "uncertainty-detail",
        "Appendix   /   Requests about the past",
        "Which discussions yielded a lead?",
    )
    b.lead(
        "A request to explain a decision seldom included an explicit statement that a person had forgotten an agreement. Most asked about a reason or whether existing behavior was intentional."
    )
    b.para(
        "We saw 120 questions about a reason or continuing need, 75 about intent or a contract and three about an earlier agreement. We also kept a separate record of reported searches, missing sources, consequences and corrections."
    )
    table = []
    for label, kind, panel in [
        ("Issue", "primary", "issue"),
        ("Review or pull request", "primary", "review"),
        ("All, strict", "primary", "all"),
        ("All, broader", "broad", "all"),
    ]:
        y = x[kind][panel]
        v = y["outcome"]
        table.append([label, y["n"], sum(v[z] for z in "LPCO"), v["E"], v["V"], v["Z"]])
    b.grid(
        ["Where asked", "Total", "Earlier", "Current", "Doubt", "Silent"],
        table,
        [156, 67, 64, 72, 63, 60],
        dy=22,
        highlight=(2,),
    )
    b.caption(
        "Resolution of the identified point.",
        "Earlier includes a link or citation, recalled experience, reconstruction or an assertion without an identified source. Current includes a new decision. Doubt requires evidence of continuing uncertainty. Silent means we saw no resolution. The first two rows partition the strict total.",
    )
    b.head("Signals of difficulty")
    b.para(
        "Eighty-five discussions of a point included an explicit inspection or search. We marked 28 corrections to an earlier understanding. We required an explicit link to the misunderstanding to mark a consequence, such as rework or a change withheld. Of 21 such reports, 12 also had an account of the older decision."
    )
    b.para(
        "Eleven requests identified a missing record or an unsuccessful search. Four still found an earlier reason by citation, four received a present explanation or new resolution and three remained unsettled. A failed search at one point does not imply that all other sources were absent."
    )
    b.head("Variation across projects")
    b.para(
        "SymPy accounted for 64 requests and Xarray for 26. Omitting one project at a time put the fraction of assignments with a strict request between 5.3% and 6.5%. The fraction of requests with an earlier account ranged from 35.8% to 39.6%."
    )
    b.note(
        "The 198 requests include several topics from the same assignment. We did not identify speakers across messages. A report in a single message can combine the question, the answer and the consequence."
    )


def protocol(b):
    d = data("before-results")
    q = data("before-search")["all"]
    assert q["distinct_windows"] == 1744 and q["same_thread_events"] == 471
    b.page("before-replies", "Appendix   /   Requests about the past", "Search before the answer")
    b.lead(
        "One question asked about a conversion, another about the purpose of an API. To judge a search fairly we first wrote down the smallest earlier fact that would settle the reported point."
    )
    b.para(
        "We set the cutoff at the earlier recorded time of question and answer. Starting at the parent of the integration, we moved back to the latest mainline entry strictly before that time. We had to step back in 62 of 76 cases. In 41 histories some dates ran out of order. We dropped simultaneous and later messages and patches. Git dates are a proxy for availability."
    )
    b.para(
        "Each search had three places per collection. We used text files in the checkout, reachable Git messages, additions in first-parent patches and discussions of other assignments in the same project. We skipped large and binary files. A two-million-byte cap shortened at least one historical patch in 62 cases."
    )
    b.para(
        "We ranked 1,200-character windows starting 900 characters apart with BM25. We kept one per document. For a question we included its line, up to 500 preceding and 250 following characters, plus up to 800 from a distinct earlier issue body. The second query used terms chosen with the benefit of the reply."
    )
    t = d["panels"]["all"]
    table = []
    for k, label in [
        ("request", "Question"),
        ("informed", "Terms from discussion"),
        ("either", "Both searches together"),
        ("earlier", "Earlier in the same task"),
    ]:
        a = t[k]
        table.append([label, *[a["highest"].get(code, 0) for code in "DJPN"], a["contrary"]])
    b.grid(
        ["Input", "Direct", "Joint", "Lead", "None", "Contrary"],
        table,
        [183, 59, 55, 51, 61, 73],
        dy=20,
        highlight=(2,),
    )
    b.caption(
        "All 76 propositions.",
        "Joint credits only a complete constraint shown across identified passages. Lead narrows the investigation. Contrary can coexist with other labels. We read 471 earlier entries in the same tasks separately. These are 457 distinct events because tasks can contain several requests.",
    )
    b.para(
        "We read 1,744 distinct windows in shuffled order within questions with ranks, methods and path metadata hidden. In 16 repeated questions the strongest label agreed every time. Of 369 windows, 53 changed between lead and no support. No direct or contrary credit changed."
    )
    b.note(
        "All judgments came from one assessor, who knew the discussions. Descriptions inside a window can reveal their source. Reading the same material twice cannot measure independent agreement."
    )


def follow(b):
    t = data("directed-results")
    p = t["panels"]
    assert t["by_source"] == dict(event=15, file=241, message=38, web=25)
    b.page(
        "historical-witness",
        "Appendix   /   Requests about the past",
        "Follow the reply to its source",
    )
    b.lead(
        "We followed citations and identifiers, looked for counterexamples and inspected historical source and tests. A reply could tell us where to look. The witness still had to predate it."
    )
    b.para(
        "The audit records 319 locations. These include 241 file passages, 38 Git messages, 15 events from the original archive and 25 additional public conversations or items within them. For additional GitHub material we checked creation and last update. Each credited Git object had to belong to the dated checkout’s ancestry."
    )
    table = []
    for label, key in [
        ("Reason", "reason"),
        ("Constraint", "constraint"),
        ("Contract", "contract"),
        ("All", "all"),
        ("No answer suggested", "clear"),
        ("Same event", "same_event"),
        ("Distinct, in order", "strict_time"),
    ]:
        r = p[key]
        table.append([label, r["n"], *[r["levels"][k] for k in "GAWI"]])
    b.grid(
        ["Group", "Cases", "Git", "Archive", "Other host", "Partial"],
        table,
        [152, 59, 50, 73, 85, 63],
        dy=20,
        highlight=(3,),
    )
    b.caption(
        "Strongest historical basis in the sources inspected.",
        "We credit Git first, then the dated archive and then other public GitHub material. Partial means we had a lead. Distinct and in order excludes ten same-event answers and two replies dated before the recorded version of the question.",
    )
    b.para(
        f"In Xarray, an {discussion(80, 'answer about dropping variables')} depended on which year the reader consulted. The {witness(80, 'doc/whats-new.rst:3867', '2015 recommendation')} deprecated drop_vars in favor of drop. By {witness(80, 'doc/whats-new.rst:75-80', '2019')} drop_vars was the preferred method for variables. The project kept drop for compatibility. Both recommendations survived in one file."
    )
    b.para(
        f"In SymPy a {discussion(173, 'question about callable symbols')} led to a {witness(173, 'ed20a72942@sympy/parsing/tests/test_sympy_parser.py:101-107', 'test change')}. A general conversion had disappeared. The {witness(173, 'sympy/parsing/sympy_parser.py:561-568', 'parser retained a special case')}. A record tied only to the removed implementation might suggest that the behavior had disappeared everywhere."
    )
    b.note(
        "We flagged narrower scope in 34 accounts, contrary evidence in 11 and changed rules in ten. These annotations reflect what we happened to notice. They were not a systematic search for stale information."
    )


def distance(b):
    d = data("expand-results")
    assert [d["git"][k]["n"] for k in ("request", "code", "informed")] == [128] * 3
    b.page(
        "window-distance",
        "Appendix   /   Requests about the past",
        "Finding the file can be insufficient",
    )
    b.lead(
        f"SymPy’s {witness(149, 'sympy/printing/printer.py:20-39', 'printing module')} explained a design choice. A search informed by the reply found the file second. The first excerpt stopped just before the explanation."
    )
    b.para(
        f"A {discussion(149, 'discussion of printer methods')} concerned why so many methods live together. The file describes the difficulty of keeping printing code scattered across classes. The cited passage spanned lines 20–39. The excerpt ended during line 26. Another 667 characters would cover the rest."
    )
    b.para(
        "In 42 of 43 cases supported by Git, we cited at least one file passage from the exact checkout. We checked the locations of all 128 such ranges, including redundant evidence and qualifications. We added a query that recognized code identifiers, backticks and paths using only words available to the asker."
    )
    table = []
    for p, label in [("git", "All 42"), ("git_clear", "Subset of 22")]:
        for k, title in [
            ("request", "Question"),
            ("code", "Code terms"),
            ("informed", "With reply"),
        ]:
            x = d[p][k]
            table.append(
                [
                    label,
                    title,
                    x["top3"]["located"]["any"],
                    *[x[width]["full"]["any"] for width in ("top3", "expanded", "top9", "top30")],
                ]
            )
    b.grid(
        ["Group", "Query", "File", "Three", "Wider", "Nine", "Thirty"],
        table,
        [99, 91, 49, 59, 64, 57, 63],
        align="llrrrrr",
        dy=20,
        highlight=(1, 4),
    )
    b.caption(
        "At least one complete range per question.",
        "File asks only whether one of the first three files was right. Three, Nine and Thirty use one 1,200-character excerpt per file. Wider adds up to 1,200 characters on either side of the first three. The subset excludes questions suggesting the answer or following it in time.",
    )
    b.para(
        "For the code query we found the right file in 23 cases and a complete range in 13. Opening more of those files raised the latter figure to 18. Reading nine short results gave 16. Wider windows averaged 9,390 characters per question, nine short results 10,565."
    )
    b.note(
        "The unit here is presence of an investigator’s citation. Other sources can answer the question. Some ranges only qualify a claim. This retrospective diagnostic changes no support grade."
    )


def terms(b):
    q = data("expand-results")
    b.page(
        "control-reply",
        "Appendix   /   Requests about the past",
        "If the answer itself were indexed",
    )
    b.lead(
        "Suppose someone had already written the reply. If a search could retrieve that very message, would it appear among the first results?"
    )
    b.para(
        "We scored the reply against other earlier events under each query. We held the index and its word frequencies fixed. One question had no earlier discussion candidates. We compared a complete event with its highest scoring normal window. Both use the actual later reply, an intentional exception only for this test."
    )
    table = []
    for group, label in [("all", "All 75"), ("all_clear", "Subset of 47")]:
        for key, tag in [
            ("request", "Question"),
            ("code", "Code terms"),
            ("informed", "With reply"),
        ]:
            h = q[group][key]
            table.append(
                [
                    label,
                    tag,
                    *[h["reply_" + t][str(k)] for t in ("whole", "excerpt") for k in (3, 9)],
                ]
            )
    b.grid(
        ["Group", "Query", "Whole 3", "Whole 9", "Window 3", "Window 9"],
        table,
        [100, 91, 70, 69, 76, 76],
        align="llrrrr",
        dy=22,
        highlight=(0, 3),
    )
    b.caption(
        "Number of answers that would rank inside each cutoff.",
        "The 47 questions in the subset give no strong indication of their answers. A reader would still need to identify the correct item and interpret it. We gave no credit in the earlier historical checks for this artificial presence of the reply.",
    )
    b.head("The words that start a search matter")
    b.para(
        "For the 47 questions, each of the two queries available to the original asker ranked 19 whole replies among the first three. Terms chosen with the reply raised that count to 40. In the real earlier material, using informed terms across all four collections gave only 11 answers among the same 47."
    )
    b.para(
        "A code identifier can help find a file. It may do little for a discussion that uses an older name or describes the decision in terms of a user. One possible handoff is a link connecting the two vocabularies. That would still need its own test against a stronger search that expands identifiers."
    )
    b.note(
        "A reply may quote the question, be exceptionally long or be in the same event as the question. The informed query may contain its exact answer. This control measures neither ordinary use of a linked record nor a worker’s ability to write one."
    )


def clocks(b):
    b.page(
        "authority-clock", "Appendix   /   Requests about the past", "When is a source old enough?"
    )
    b.lead(
        "A public post can describe a much older decision. The source we can inspect today may have changed since the question. We kept the cutoff even when a plausible source would improve coverage."
    )
    b.head("Click   /   A dated announcement")
    b.para(
        f"A {discussion(63, 'reply about Python 2')} described support plans for Click 8. A Pallets {link('https://palletsprojects.com/blog/ending-python2-support/', 'announcement dated December 17, 2019')} names the release explicitly. We could verify the history of the copy only to an import in August 2024. A {witness(63, 'click/core.py:136-139', 'code comment')} anticipated the transition without specifying a release. We retained partial support."
    )
    b.head("Serverless   /   An earlier compatibility check")
    b.para(
        f"An early return remained in place after log group creation became explicit by default. That sequence fits the {discussion(115, 'reported explanation')}. Yet explicit creation had been an option while the guard already existed. We found no earlier statement that established why the guard remained."
    )
    b.head("SymPy   /   A paper and an implementation")
    b.para(
        f"A {discussion(160, 'discussion of square roots')} referred to an older {link('https://www.cs.toronto.edu/~bor/Papers/decreasing-nesting-depth-for-expressions.pdf#page=2', 'algorithm paper')}. Borodin and colleagues define depth relative to a base field, with elements of that field at depth zero. A square root adds a level. Treating the imaginary unit as the square root of minus one can matter for this choice of field."
    )
    b.para(
        f"The {witness(160, 'sympy/simplify/sqrtdenest.py:18-44', 'source')} refers to extensions. The implementation and an earlier discussion assigned depth zero to four plus the imaginary unit. An external paper was outside the three classes of witness. We kept this case partial, then tested the consequence of changing just that depth."
    )
    b.head("Evidence we could check")
    b.para(
        "A working example can establish that removing an operation would break something today. It cannot tell us that a particular author introduced it for that reason. Conversely, an explicit older explanation may describe a dependency that has since been removed. The dates and the distinction between a reason and a constraint belong in the record."
    )
    b.note(
        "We include direct links for inspection. The archive retains the earlier cutoff, source identifiers, passage hashes and a short reading. A missing or changed host page can make an interpretation difficult to repeat."
    )
