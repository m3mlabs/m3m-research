"""Main article. The extended reading adds recruitment details, audits and public cases."""

from .journal_assignment import ordinary, table
from .journal_citations import example
from .journal_design import introduction, matched, sample, writer_design
from .journal_end import abstract, caveats, interpretation
from .journal_results import core, public, repeats_example, upkeep
from .layout import data, rows
from .quantities import article as confirmation


def questions(a):
    a.head("Three tests of a handoff")
    a.p(
        "*Preservation.* A summary could supply a decision that the new worker cannot infer. "
        "It could also save an expensive search for something still there. We compare the same "
        "assignment with and without a current record, first with every source searchable and "
        "then after the loss of one source. Separate comparisons ask what a simple database "
        "query, a nearby comment and the writer’s own files achieve."
    )
    a.p(
        "*Upkeep.* If the worker trusts a statement after its basis changes, the result could be "
        "worse than silence. Stale advice might even turn a request for help into a release that "
        "passes existing tests. We check both the program’s behavior and what the team’s "
        "existing tests would accept."
    )
    a.p(
        "*Capture.* A note is useful only if someone could have written it in time. We give an "
        "earlier worker a separate coding task with the relevant evidence. We inspect what a "
        "future worker can recover and what happens to the later program. We then examine "
        "which dependencies recur in public projects and what happens on actual repairs."
    )
    a.head("What we measured", 2)
    a.p(
        "A unit is a customer history or a public assignment. Within a unit we change what the "
        "agent inherits, run fresh sessions in a shuffled order and compare outcomes in pairs. "
        "A search, a file read and an explicit query can all return the same statement. We "
        "check which evidence was present initially, which text arrived before an edit and "
        "what the resulting code did. We estimate the effect of providing the record across "
        "all assigned jobs. Receipt itself depends on the worker’s choices."
    )
    a.p(
        "Our interactive agents used Codex with gpt-6-astra and Claude Code with claude-opus-5-5, "
        "both at medium effort. Codex could use shell commands including ripgrep and Git. "
        "Claude Code could use Grep, Glob, Read and a shell. Both had m3m 0.1.2 with hooks "
        "and a command line interface in isolated local stores. We also tested fixed inputs, "
        "including runs on a local four-bit Qwen4-35B-A3B checkpoint on a 48 GB M5 Pro Mac.",
        (
            "MLX Community, “Qwen4-35B-A3B-4bit,” pinned checkpoint 8f55c0174e, December 2026.",
            "Qwen4-35B-A3B-4bit",
            "https://huggingface.co/mlx-community/Qwen4-35B-A3B-4bit/tree/8f55c0174eea7d6ee46ccaefdc1b59b219800209",
        ),
        " Direct delivery lets us vary one phrase without changing a tool call. It cannot tell "
        "us whether the model would have requested that information.",
    )
    a.p(
        "We fixed schedules and primary comparisons in a private repository before their runs. "
        "Earlier results motivated follow-ups. There was no external registration. We report "
        "paired mean differences in percentage points. We average repeated draws within job, "
        "use paired t intervals, retain nonanswers and compare exact sign tests. When every "
        "pair agrees, we bound the probability of seeing a difference on a new job. "
        "Comparisons within a study split a two-sided 5% error budget as specified for that study."
    )
    a.p(
        "Related tasks in one project can move together. We also examine each project or "
        "domain and the effect of removing it. A separate sensitivity calculation divides 5% "
        "among 40 estimates. It uses a mixture of nonnegative products to bound the mean "
        "of independent, bounded job differences.",
        19,
        " We specified this check after observing 27 estimates. It permits overlap between "
        "studies. It cannot fix dependence within projects or selection of questions "
        "after seeing earlier results.",
    )


def releases(a):
    a.head("Can a later worker recover the missing rule?")
    matched(a)
    a.p(
        "We scored each field by requiring the exact type and value on eight hidden inputs. "
        "A complete release also needs the right keys and must leave the input unchanged. "
        "The three main comparisons score the fraction of correct target fields per job. "
        "At paired standard deviations of 30, 45 and 40 points, respectively, the design had "
        "91%, 86% and 89% power for differences of 10, 20 and 15 points. We also report "
        "whole releases. A single missing rule can block an otherwise correct export."
    )
    core(a, heading=None)
    a.head("Two alternatives to a second store", 2)
    a.p(
        "With all approvals available, the query that joined customer identities and the "
        "linked records both yielded 64 correct Opus releases in 64 comparisons. After expiry, "
        "keeping the exact same statements as comments on the six mapping lines yielded 64 "
        "correct releases. Keeping them as linked records yielded 48. The difference for "
        "links was −25.0 points (95% paired interval −35.9 to −14.1). One checkout with comments "
        "lacked two other files at submission. Counting that as a failure gives −23.4 points."
    )
    a.p(
        "In thirteen of the sixteen losses the log lacked a return of the needed statements. "
        "The reader had grouped several files in a single request. A background note on "
        "another file could prevent the contract record from appearing. Replaying a separate "
        "read recovered all six rules with both clients’ read decoders. The other three "
        "workers received the rules and declined to rely on an unverified proposal. The "
        "placement comparison assumes someone has already maintained the text by both routes."
    )
    a.head("When does upkeep change the outcome?")
    upkeep(a)
    confirmation(a)
    a.head("What to keep when a document will disappear", 2)
    a.p(
        "We gave Qwen4 nine displays for each of 640 further histories. October approvals "
        "governed two fields, one changed and one unchanged. With only July approvals for "
        "those fields, no program passed. Adding correct summaries filed on the contract "
        "lines produced 178 passes (27.8 points, 98.75% paired interval 23.4 to 32.3). "
        "Filing the signed text itself produced 369. Against the summary the copy gained "
        "216 and lost 25 (29.8 points, 24.5 to 35.2). It cost about 45 more input tokens "
        "per job. Both versions required evidence that the operator could keep and check."
    )
    a.p(
        "Suppressing just the two superseded hits while keeping the same summaries "
        "raised passes from 178 to 502. With October approvals in the worklog, a second "
        "copy and a summary yielded 516 and 510 passes. This 28.9-point swing in the effect "
        "of restating a rule (95% interval 24.2 to 33.6) makes the comparison depend on "
        "what else is in view. A linked record can preserve the evidence, yet the reader "
        "can still act on the older decision."
    )
    a.p(
        "Alongside current search, adding summaries raised passes from 440 to 510 "
        "(10.9 points, 98.75% interval 6.6 to 15.2). Narrowing the query to the two "
        "requested fields by itself yielded 472 (combined advantage 5.9 points, 2.1 to 9.8). "
        "Again the summary also increased well-typed errors, from 79 to 112. In all "
        "112 the job required rounding. In 103 the program met the alternative unit "
        "convention across all inputs. The worklog alone still came with an empty lookup "
        "message, and 66 of the 70 net extra passes came from the half of histories "
        "where the empty result appeared last."
    )
    a.head("The example that resolves an ambiguity", 2)
    a.p(
        "We tried a different handoff on 192 new histories. All approvals survived. One "
        "per customer stated a rounding rule but left the unit unspecified. Two customers could both "
        "round labor down to a quarter hour. One expects three blocks for 47 minutes "
        "and the other expects 45 minutes. A single acceptance record, 3 or 45 for an "
        "input of 45, settles the unit without disclosing which way to round."
    )
    a.p(
        "We scored both possible installations per history, with equal weight. A confirmed "
        "record of zero for zero yielded 176 passes in 384 installation tests. Changing "
        "that example to an informative one gave 220 (gain 11.5 points, 95% paired "
        "interval 7.4 to 15.5). In 55 of 66 gains the program under the zero example "
        "would have been exactly right for the other installation. We also lost 22 passes."
    )
    a.p(
        "Appending the same example to a worklog result gave 232 passes (linked minus "
        "indexed −3.1 points, 95% interval −8.6 to 2.3). The worklog produced fewer "
        "well-typed submissions but adapted to both installations on 71 jobs, compared "
        "with 47 through a link. In a post hoc comparison the worklog gained 42 such "
        "pairs and lost 18. With the link, the reader kept the same complete behavior "
        "despite the changed example on 97 jobs. An observation can settle the issue "
        "and still fail to change the implementation."
    )


def writers(a):
    a.head("Can the earlier worker produce the benefit?")
    writer_design(a)
    a.p(
        "All 128 routine Opus intake jobs passed all 101 checks. With no prior export rules, "
        "Opus added no notes. With July rules, it added two intake notes and left all 192 "
        "obsolete rules in place. We found 173 of them in its tool results. We detected no "
        "benefit through the store. We observed four actual reader sessions for the two "
        "changed stores. Each unchanged store contributed a zero difference."
    )
    a.p(
        "In 64 additional intake sessions with no export rules, Astra left notes on every job. "
        "All 64 validators passed. Every note was tied solely to the new intake file, which "
        "was absent on the export branch. None gave a complete current conversion. Even "
        "when workers had to implement the conversions themselves, correct code could hide "
        "a maintenance failure. In 64 full-archive releases with July records, every release "
        "passed but 53 stores still carried superseded advice. In 27, an accurate rule and "
        "an obsolete one remained active for the same field."
    )
    table(a)
    a.p(
        "Among workers who owned the handoff without a tool instruction, 62 of 64 tried "
        "to write to m3m. The client denied every attempted write on ten jobs. Across "
        "the two handoff instructions, 100 of 103 denied write calls combined several "
        "operations. The observed differences include how workers recovered from those denials."
    )
    a.head("What the next worker submitted", 2)
    a.p(
        "When the store alone travelled, release completions rose from zero after routine "
        "intake to 48 of 64 after the named handoff (75.0 points, 95% interval 64.1 to 85.9). "
        "All eight domains improved. Readers solved 25 of 32 jobs starting without export "
        "records and 23 of 32 starting with July records. Accepted errors fell from 32 to five. "
        "Two stops became new accepted errors. The effect combines assigning responsibility "
        "and naming a tool."
    )
    a.p(
        "Eleven of the sixteen unsuccessful readers after a handoff cited both expired approvals "
        "and described both calculations. After grading we transcribed the calculations from "
        "their replies into the disputed lines. Implementing one alone fixed none. Implementing "
        "both fixed all eleven over 72 inputs twice. The original programs failed. These edits "
        "show why an additional retrieval call need not solve a failure."
    )
    a.p(
        "The handoff reduced weighted reader tokens by 9.1%. The writer’s extra work raised "
        "combined use by 65.2%, an additional 103,263 fresh input equivalents (95% interval "
        "95,246 to 111,280) per job. The comparison includes one later use. It assigns no "
        "price to waiting for an answer or shipping a mistake."
    )
    ordinary(a)


def projects(a):
    a.head("What carries over to public projects?")
    sample(a)
    a.p(
        "We followed 952 assignments in project order. Seven overlapping audits found 532 "
        "relationships where a past decision mattered to 302 later assignments. In 166 "
        "relationships at least a year had passed. Every one had at least a clue in the "
        "contemporary request, discussion or checkout. A reviewer with the solution can "
        "recognize a clue that a new worker might never think to seek. Decisions that left "
        "no public trace could not enter this count."
    )
    a.p(
        "From the issue alone we searched for the three most relevant code blocks on separate "
        "paths. The initial search included line attribution, recent file history and discussions. "
        "Explicit lookup at those locations surfaced 55 further decisions on 41 jobs in a "
        "review of 2,522 candidate pairs. All 55 also appeared deeper "
        "in the Git logs. Given the same number of records per job, ranked file history "
        "reached 38 jobs. The three-job difference vanished when we left out JuliaSyntax."
    )
    a.p(
        "On 59 of the reproducible repairs we gave fresh Opus workers the full checkout, "
        "the issue and its dated comments. Both workers could search the files, use read-only "
        "Git, edit production code and query m3m. We either left the store empty or linked "
        "pointers to intent and tests for earlier releases at up to eight production edits. "
        "The authenticated worker could not execute public project code. A separate grader "
        "required all designated failures to pass, the designated regressions to stay green "
        "and no failures in the tested files."
    )
    a.p(
        "For all 167 repairs we also supplied numbered windows around the historical edit, "
        "the issue and up to two earlier search excerpts. This privileges localization. "
        "We added either an excerpt from an earlier commit selected by line attribution "
        "or a Qwen4 summary of the same evidence. Each addition had a 460-token ceiling. "
        "The writer had no access to the new issue. We kept the fifteen jobs whose "
        "accepted repair did not fit the supplied windows."
    )
    public(a)
    a.head("A promising subgroup fails to repeat", 2)
    a.p(
        "After seeing the results, we noticed that a reminder of a relevant constraint "
        "gained six and lost none on 45 jobs. Notes about a related mechanism lost five "
        "and gained none on 62 jobs. The apparent advantage was 21.4 points. In three "
        "new rounds with the same input digests, the difference reversed every time. "
        "Across the 107 jobs the new estimate was −8.2 points (95% Welch interval −17.5 "
        "to +1.1). Claude Code advanced from 2.1.354 to 2.1.357 between studies. Across "
        "321 fresh pairs the notes gained seventeen repairs and lost sixteen."
    )
    a.p(
        "Can that near tie hide repeatable effects? For each job we compared pass or fail "
        "across different rounds. The verdict changed 3.4 percentage points more often "
        "when we also switched policies than when we repeated the same prompt (descriptive "
        "95% interval −0.2 to +7.0). Three jobs accounted for 18 of the 22 excess mismatches. "
        "The note won every round on those three. Our prior audit had found errors or "
        "unsupported claims in all three notes."
    )
    repeats_example(a)
    a.p(
        "On the local model, 823 of 978 calls reached the 2,560-token allowance without "
        "visible text. In a separate direct setting, Qwen4 solved 13 of 167 with the base "
        "packet, 19 with the earlier excerpt and 19 with the note. The original floor "
        "obscured the decision we wanted to measure. The shorter conversion tasks leave "
        "more room to observe that decision."
    )


def revisiting(a):
    a.head("Can a writer anticipate a future dependency?")
    f = data("forecast-results")
    assert f["stored"] == {"first": 9, "chosen": 9} and f["keep"]["identified"]["jobs"] == 212
    a.p(
        "We returned to the project histories. At each integration with an eligible location, "
        "Qwen4 could see the request, earlier discussion, a test excerpt and up to eight sites "
        "on the merged change. It could save one explanation or skip. Among 867 opportunities "
        "the model skipped 677, produced 180 invalid replies, reached its limit once and saved "
        "nine notes. Of 212 later jobs with an identified rule to preserve, six had even a "
        "potentially useful note. Only one had a fully supported one. The selected read and a "
        "lookup of those lines both missed it. Whole-file lookup recovered it."
    )
    a.p(
        "Accepting the menu label Site 2 wherever a number such as 2 was required increased "
        "valid saves from nine to 29. In a separate diagnostic, we supplied the start of the "
        "save command on all 867 menus. At the model’s preferred location, regional lookup "
        "reached 119 of 347 earlier decisions judged worth preserving, against 106 expected "
        "by uniform placement. We used the eventual edits to choose which lines to look up. "
        "These tests establish an opportunity to recover a decision. They give no repair credit."
    )
    release_authors(a)
    a.head("A second source of evidence from developers", 2)
    example(a)
    g = data("statement-gaps")["all"]["all"]
    assert (g["n"], g["first"], g["direct"], g["wider"]) == (197, 128, 137, 40)
    a.p(
        "We set aside the issue filters and scanned the full set of 78 pinned histories. "
        "References to changes at least a week old appeared in 1,430 of 93,737 mainline "
        "commits dated 2021–2025 and 653 of 23,979 in the available part of 2026. We assessed "
        "one reference per citing commit. Among 986 repairs, revisions and precedents, "
        "a reason or goal visible in the earlier message was explicitly sustained in 160 "
        "and qualified in 37. These 197 cases require a surviving citation. This selection "
        "favors discoverability."
    )
    a.p(
        "Using the actual new patch and hiding its message, we combined file history, line "
        "attribution, commit text and patch search. The first five Git results included the "
        "cited change on 128 of the 197 cases. Other results in that list or nearby code "
        "supported another nine. Expanding the search after inspecting the misses left eight "
        "unresolved. When we supplied two phrases per case with the answers in view, all eight "
        "sources ranked in the first three. Only two patches contained both phrases. The "
        "historical record had survived. Asking the right question was harder."
    )
    a.p(
        "Before matching the 2026 references, we applied a filing rule that favored stated "
        "reasons, multi-file edits and changes with tests. It selected 5,139 of 79,011 eligible "
        "commits since 2020. Of 247 later engineering references it anticipated 25, compared "
        "with 13.1 expected from uniform sampling at the same volume within project. Of 93 "
        "references outside Git’s first five, it anticipated nine. Two returned at review. "
        "Both warnings had already been active before the new change. Missing checkouts "
        "counted as no return."
    )
    locations(a)
    recognition(a)
    outside(a)


def release_authors(a):
    a.head("What if the writer usually saves something?", 2)
    p = data("author-results")["condition"]["preserve_all"]
    assert [p["stages"][k]["jobs"] for k in ("identified", "saved", "supported", "strict")] == [
        259,
        226,
        196,
        152,
    ]
    assert [p["issue_" + k]["chosen"]["strict"]["jobs"] for k in ("read", "lookup", "full")] == [
        0,
        26,
        59,
    ]
    hits = [r for r in rows("local-queries") if r["strict"] == "preserve" and int(r["old_lookup"])]
    assert len(hits) == sum(int(r["far_lookup"]) for r in hits) == 29
    a.p(
        "We offered Opus the same choice. On 844 integrations available to both writers, "
        "Opus made 700 valid saves and Qwen4 seven. We screened inputs for Opus. On 131 "
        "unchanged prompts the counts were 102 and one. Clients and generation limits "
        "differed. In a sample of 256 integrations drawn before writing, Opus saved 198 notes. "
        "The original evidence supported every claim in 155. A spacing error in collection "
        "affected three notes, putting this count between 153 and 156."
    )
    a.p(
        "Was Opus selective? Of 680 releases with five later openings in the project, "
        "112 contained a known choice to preserve in that period. Opus filed notes on 566 "
        "releases and covered 87 of the 112. Filing uniformly at the same volume in each "
        "project would average 91.8 (central 95% of draws, 86–98). Some dependencies may "
        "have escaped assessment. Restricting the test to a set of 677 fully assessed "
        "pairs gave 67 of 86 against an expectation of 70.2."
    )
    a.p(
        "Across 952 later openings, we knew of 259 jobs with an earlier rule to keep. "
        "On 226 the relevant author saved a note, on 196 a fully supported one and on "
        "152 one that also stated the rule. We registered the notes where Opus asked. "
        "Using the issue alone to find three passages, automatic reads delivered such a "
        "rule on no job, explicit lookup on 26 and whole-file lookup on 59. All 29 "
        "qualifying returns on the 26 jobs also appeared at the far end of the file. "
        "The tool reported 28 broken links and one ambiguous one."
    )
    a.p(
        "On ten jobs the regional query added eleven sources beyond a short historical "
        "search. None of the lines we had cited for those decisions was visible in the "
        "three excerpts. All eleven changes were still in file history, six to fifty "
        "changes back. The records supplied a possible shortcut. We did not measure "
        "whether a reader would use these reminders or make a better repair."
    )


def locations(a):
    d = data("file-summary")["full"]
    z = d["separate"]
    assert (z["n"], z["git"]["hit"], z["patch"]["hit"]) == (199, 4, 59)
    assert (z["offered"], z["saved_neighbor"], z["saved_read"]) == (16, 0, 3)
    a.head("When the work crosses files", 2)
    a.p(
        "In 199 of the 986 references the patches shared no file path. Our combined Git "
        "ranking found four of the 199 sources within five places. Patch search alone "
        "found 59. A ranking that rewards agreement between several methods can favor "
        "a file that both history and line attribution already know about. After seeing "
        "this difference, we reserved one of the five places for a patch match from "
        "another file. Across all 986 cases we gained 33 citations and displaced 20."
    )
    a.p(
        "Could an earlier writer know where else to leave a pointer? We used the frequency "
        "with which files had changed together in the preceding history.",
        42,
        " If we had saved every source and assumed perfect persistence at the file level, "
        "up to five extra links per source would have reached 30 of 199 later edits. The "
        "filing rule selected sixteen of the 199. None overlapped the 30. Looking up to five "
        "related files at review would instead have reached 48, including three of the "
        "sixteen. Predicting what will matter and where it will matter must succeed on "
        "the same job.",
    )
    x = data("extra-counts")
    z = x["forward_all_5_full"]["all"]["hits"]
    assert (z["git"], z["pool"], z["prioritized"]) == (708, 714, 679)
    assert x["enriched_all_5_full"]["all"]["hits"]["prioritized"] == 739
    a.p(
        "We tested the actual lookups in two separate stores per project. Across 986 "
        "reviews, the forward rule selected the cited change 104 times. Of these, 102 "
        "could be filed and 77 came back on affected or related production files. Git "
        "had already found 61 in its first five. Finding the sixteen additional sources "
        "by reading every extra result would mean examining 8,128 candidates."
    )
    a.p(
        "We then kept the original five and gave each method five more places. Continuing "
        "in Git order reached 708 citations. Alternating through the four underlying lists "
        "reached 714. Prioritizing pointers, starting with those also in Git’s first twenty, "
        "and filling from Git reached 679. Giving the writer advance knowledge of which "
        "additional changes to file raised this to 739. Even with that advantage, among "
        "the 197 references that sustained or qualified an earlier point, pointers reached "
        "155 and alternating the Git lists reached 157. Discovery of a cited source gives "
        "us no direct measure of the value of the information inside it."
    )
    checked = data("record-filters")["enriched"]["all"]["all"]
    assert (checked["filed"]["n"], checked["missed"]["n"], checked["missed"]["here"]) == (
        838,
        291,
        142,
    )
    a.p(
        "We also checked each record directly by identifier. When every cited change "
        "received a filing attempt, 838 reviews had a registered target. File lookup "
        "missed 291 of these. In 142 of the misses every linked passage still matched "
        "at its original path. Requiring every passage to match, even after a move, "
        "would also have removed 44 of 106 returns where the developer sustained an "
        "earlier point. It would have retained sixteen of 27 where the developer "
        "qualified one. Matching text alone cannot decide when advice needs review."
    )


def recognition(a):
    s = data("slate-results")
    earlier = s["past"]["frame"]["note"]
    assert (earlier["n"], earlier["gained"], earlier["lost"]) == (739, 50, 24)
    assert s["recent"]["frame"]["note"]["after"] == 105
    a.head("Choosing what to read first", 2)
    a.p(
        "On 606 of the 986 reviews the cited change appeared in the first five Git results. "
        "We had Qwen4 summarize each distinct candidate from its own log and patch. A fresh "
        "Qwen4 reader saw the later patch and chose one of the five changes to inspect. We "
        "averaged conditional digit probabilities across opposite list orders. The other "
        "380 reviews counted as misses. We credit the cited precedent. Other choices could "
        "be useful."
    )
    a.p(
        "With a 96-token allowance per candidate beyond its heading, the writer’s note "
        "raised correct first choices from 281 to 307 of 739 in 2021–2025 (3.5 points, "
        "97.5% interval 0.9 to 6.1). Django accounted for 23 of the 26 net gains. A test "
        "that reversed signs by project gave p = .336. In 2026 the note moved 108 to 105 "
        "of 247. Adding the note to everything its writer saw moved 306 to 306 in the "
        "earlier period and 108 to 111 later."
    )
    a.p(
        "Among the 197 references that sustained or qualified an earlier statement, we "
        "required both first place and direct support for that statement. The short excerpt "
        "met both criteria 96 times, the note 85. Following every selected note back to its "
        "source would raise that count to 104. This is a projection. Our choice of the first "
        "explicit reason or goal in an earlier message favored the opening excerpt."
    )


def outside(a):
    reports = {int(r["n"]): r for r in rows("channel-updated")}
    assert len(reports) == 55 and sum(int(r["has_reason"]) for r in reports.values()) == 37
    assert data("channel-updated")["all"]["original"]["explanations"] == 30
    fixed = data("renew-results")
    assert [fixed["methods"][m]["displays"] for m in ("old", "shown")] == [284, 66]
    a.head("Knowledge that came from outside the repository", 2)
    a.p(
        "We looked for developers reporting a decision made in another venue. Searching "
        "33,434 issue and review messages and 117,716 mainline messages, then assessing "
        "1,882 candidates and controls, yielded 55 distinct project choices. In 37 the "
        "writer gave a reason. We set the report aside. The change itself preserved eight "
        "reasons. Searching code and discussion with the claim in hand brought this to 22. "
        "Recovering missing pull requests and checking branch histories brought it to 30. "
        "Seven of the eight newly recovered explanations echoed the report. A poor archive "
        "can make a new memory look indispensable. A good one can owe its usefulness to "
        "someone having written the decision down twice."
    )
    a.p(
        "We found later actions on 25 of the 55 choices, including 21 with a reason. "
        "Only three of those 21 still lacked a second explanation in the material we "
        "inspected. In one, a Swift reviewer said why a feature test could never distinguish "
        "two configurations. The code kept the version test without this explanation.",
        (
            "Swift Syntax, review of pull request 2429 on feature testing.",
            "review of pull request 2429",
            reports[1337]["url"],
        ),
        " In a second case, a ticket linked from the code described the SDK workaround "
        "without mentioning the accelerated uploads that prompted its use here.",
        (
            "AWS SDK for JavaScript, reply on the upload issue, July 10, 2017.",
            "reply on the upload issue",
            "https://github.com/aws/aws-sdk-js/issues/281#issuecomment-314048964",
        ),
        " In the third, a linked Fedora discussion documented an upstream package change.",
        (
            "Red Hat Bugzilla, report on updated dependencies, May 3, 2023.",
            "report on updated dependencies",
            "https://bugzilla.redhat.com/show_bug.cgi?id=2180842#c5",
        ),
        " Counting both leads as adequate would leave only the Swift case.",
    )
    a.p(
        "We restored the reports and searched with the first later patch. A merged list of "
        "five results led to the right change in 18 of 25 cases and showed the original "
        "message in nine. We also put one short statement per choice in isolated m3m stores "
        "where the choice had landed and the tool accepted a link. Querying the whole file "
        "before the later change added four routes to the 18. Querying near up to three edits "
        "added one. We had often found the examples by looking for changes to the linked file.",
    )
    a.p(
        "A different set of 37 choices fully reached the project. We replayed 1,928 edits "
        "to the original files and checked seven known actions elsewhere. Seven records "
        "needed amendment or retirement. We could register 33 records, each on one line. "
        "New warnings caught four amendments in 15 reviews. Repeating unresolved warnings "
        "at every file edit caught six in 284. Using hindsight to clear or relocate "
        "records retained the same six in 66 reviews and 32 writes. We stopped each count "
        "when the advice first clearly needed revision. Two records accounted for 165 "
        "of the 218 avoided reviews."
    )
    a.p(
        "Upkeep could make a retrieval score look worse. We replayed the same 1,646 file "
        "edits with and without maintenance, reading up to three short regions per edit. "
        "The number of complete statements on explicit lookup fell from 188 to 107. "
        "Automatic delivery during an ordinary read rose from 38 to 65. A broken link "
        "appeared on explicit queries at both ends of a file. Repairing its address could "
        "place the record outside the passages in view or put it directly on a line the "
        "worker opened. Two histories accounted for 25 of the 27 additional automatic "
        "returns. We used the actual patch to select the lines. No agent acted on the replay."
    )
    a.p(
        "In other cases the advice remained good while the implementation changed. The "
        "mkosi project had explained why recent Fedora installations could omit file lists.",
        (
            "systemd/mkosi, Fedora file list decision, May 4, 2023.",
            "Fedora file list decision",
            reports[1655]["url"],
        ),
        " A cleanup later reinstated the request. The first attempted fix removed the "
        "explicit argument. We initially credited it.",
        (
            "systemd/mkosi, change to the Fedora call, January 15, 2024.",
            "change to the Fedora call",
            "https://github.com/systemd/mkosi/commit/87d1da198d48a3995e02f08a8b33722a5b707b0d",
        ),
        " Checking the helper showed that its default kept the request in force through "
        "another 42 integrations. At five decision points the term *filelists* ranked "
        "the original Git message in the top three. Searching changed lines for that "
        "term missed it every time. We did not run the historical installers.",
    )


def discussion(a):
    a.head("What if a decision is still being made?")
    a.p(
        "In 114 issues there were 485 comments by the time the pull request opened. "
        "A new Opus worker received the issue excerpt and its entire dated discussion. "
        "It wrote a handoff of up to 460 tokens on 109 issues and abstained on five. "
        "An abstention shares the no-handoff response. The comparison crosses sessions "
        "within a single issue. It measures a different use of memory from carrying "
        "a rule across separate assignments."
    )
    a.p(
        "In one SymPy discussion, a reply asked whether a negative number of terms "
        "should count as invalid input.",
        (
            "SymPy, comment on negative series orders, issue 26856, July 25, 2024.",
            "comment on negative series orders",
            "https://github.com/sympy/sympy/issues/26856#issuecomment-2249131808",
        ),
        " Two base readers tried to fix the expansion. A reader given the discussion "
        "and one given a note both rejected the input and passed. The proposal was "
        "still open at triage.",
    )
    a.p(
        "With fixed edit windows, Opus solved 75 of 114 with the new base, 85 with "
        "the raw discussion and 85 with its summary. The summary gained fourteen and "
        "lost four versus the base (8.8 points, 97.5% paired interval 0.5 to 17.1). "
        "The paired t test gave p = .018 and the exact test "
        "gave .031 against a cutoff of .025. Five projects favored the note and three tied. "
        "The summary and the raw discussion exchanged six gains each."
    )
    m = data("ticket-results")["comparisons"]["summary_archive"]
    assert m["observed"]["net"] == 1 and m["observed"]["n"] == 114
    a.p(
        "In full checkouts where we named the discussion file, adding the same note as an "
        "m3m link to the issue moved passes from 89 to 90 (seven gains, six losses, 95% "
        "interval −5.4 to +7.2 points). The entire discussion reached every reader before "
        "editing or stopping. On 24 choices with a calibrated test, the note gave direct "
        "evidence for sixteen. Ordinary tool results covered all sixteen and three more. "
        "Linked readers used 7.9% fewer weighted tokens. Including the writer left a "
        "difference of −985 units (95% interval −6,624 to +4,653)."
    )
    a.head("When the file was left for readers to find", 2)
    u = data("unmarked-results")
    assert u["observed"] == 446
    assert [
        u["contrasts"][key]["observed"][metric]
        for key in ("lost", "kept")
        for metric in ("base", "treated")
    ] == [84, 86, 91, 90]
    a.p(
        "We repeated the 114 issues in 446 new Opus sessions. This time no prompt mentioned "
        "the discussion file. We varied whether the file was present and whether the same "
        "triage note was linked. Without the file, the link moved passes from 84 to 86 "
        "(eight gains, six losses, 97.5% interval −5.7 to +9.2 points). With the file, "
        "it moved 91 to 90 (two gains, three losses, −5.3 to +3.6). The advantage of the "
        "link when the file was missing was 2.6 points (95% interval −4.5 to +9.8). "
        "The complete discussion reached 98 readers before editing or stopping with "
        "the file alone and 75 with both sources."
    )
    a.p(
        "Every offered note arrived on a file read. Without the file, fourteen of the "
        "24 choices gained direct evidence. Eleven already passed the separate decision "
        "check. Two began passing and one still failed. Both new wins had clipped tool logs. "
        "In one, our probe on the comparison edit raised an unclassified exception. The "
        "historical test failed twice. On another issue, the reader gained a clue and passed. "
        "The original discussion alone also yielded all three gains."
    )
    a.p(
        "One of the two direct gains illustrates the value of a concrete reply. A request proposed a "
        "decorator. A reply proposed a class keyword instead. The handoff gave the keyword "
        "and its two permitted forms. Only the worker with neither source implemented a "
        "decorator. The other three workers implemented the keyword and passed."
    )
    a.p(
        "Without the file, adding the note cut mean weighted tokens by 20.2% including "
        "the writer. A subsequent check traced nearly all the saving to SymPy, which "
        "supplied 61 issues. With the file, the mean saving was 4.0% and the median issue "
        "cost more. Recovery of the original file alone also reduced mean cost. The "
        "clearest public examples support keeping a decision accessible through either route."
    )


ORDER = (
    abstract,
    introduction,
    questions,
    releases,
    writers,
    projects,
    revisiting,
    discussion,
    interpretation,
    caveats,
)
