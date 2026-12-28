"""The difference between locating an old assertion and understanding why it mattered."""

import json

from .layout import DATA, TEAL, WARM, data, link

BASE = "https://github.com/helm/helm/"
PR = BASE + "pull/"
ISSUE = BASE + "issues/"
GIT = BASE + "commit/"
EDIT = "35434947a36d8859e16a81c0d4349266d35f0314"
WHY = "9dab6e977015cb92bf61c1f93a35316cae5e2462"
TEST = BASE + "blob/ca769df3693c1553c41c23ee55aa63ebbac36f24/pkg/action/lint_test.go#L147-L165"
ACCOUNT = PR + "33021#pullrequestreview-6287311055"
SECTION = "Case history   /   Helm"


def results(part):
    return [
        json.loads(line) for line in (DATA / ("helm-" + part + ".jsonl")).read_text().splitlines()
    ]


def strict(b):
    receipt = results("discussion")
    assert len(receipt) == 129
    b.page("helm-strict", SECTION, "A warning that broke valid builds")
    b.lead(
        "A Helm chart can rely entirely on child charts. Its own templates directory can be absent. Whether Helm warns about that choice determines whether a strict build can ship."
    )
    b.head("2020–23   /   Users explained the cost")
    b.para(
        f"An {link(ISSUE + '8033', 'issue opened in 2020')} described a warning in continuous integration. The next day a {link(ISSUE + '8033#issuecomment-622424403', 'reply')} explained why it mattered. Strict linting turns warnings into failures. A {link(ISSUE + '8033#issuecomment-1058952668', '2022 comment')} listed charts with dependencies, configuration and even a schema but no templates. In August 2023 {link(PR + '11586', 'a fix')} removed the warning."
    )
    b.head("July 2025   /   An apparent bug")
    b.para(
        f"The code still described templates as optional, with a return if the check failed. But the function ignored a file status error. The {link(PR + '31019', 'next change')} fixed that error handling. Its first version returned early. On July 6 a {link(PR + '31019#discussion_r2187994497', 'reviewer')} said the directory was required. A {link(PR + '31019#discussion_r2190606659', 'reply')} raised compatibility and suggested a warning."
    )
    b.para(
        f"On July 8 UTC, {link(GIT + EDIT, 'one commit')} added the warning and changed a strict test from expecting zero errors to expecting one. Four days later the {link(PR + '31019#discussion_r2202723745', 'review discussion')} acknowledged valid umbrella charts, considered the documentation and supported the warning. The edit landed July 17."
    )
    b.head("What the failing test could tell a reviewer")
    b.para(
        f"Within two hours of the merge, {link(PR + '31074', 'a follow-up')} described a failing test. It concerned a different chart whose fixture expected two errors. The new warning was a third message. The repair supplied an empty templates directory and the failure went away. We reproduced all three states."
    )
    b.para(
        f"The {link(PR + '31015', 'test itself')} had arrived on mainline just over two hours before the warning landed. The two branches were developed at the same time. On July 18 the next mainline commit added one empty file to keep that directory in the fixture. Production behavior stayed the same."
    )
    b.head("What two later reports added")
    b.para(
        f"Nearly eleven months later {link(ISSUE + '32206', 'a user report')} connected failing CI to the earlier decision. A {link(PR + '32208#issuecomment-6726999689', 'second user')} described disabling strict mode. In December, {link(PR + '33021#issuecomment-7561187363', 'review of the repair')} identified a second failure. The early return let invalid values escape validation in a dependency."
    )
    b.note(
        "We selected this example after reading the later fix. We have public reports, tests and versioned code. We have no private build logs, counts of affected installations or evidence of what any particular reviewer read."
    )


def probes(b):
    trials = results("lint")
    assert len(trials) == 128
    b.page("helm-charts", SECTION, "An invalid chart could also pass")
    b.lead(
        "We built the historical programs and changed a single value in a local chart. The child’s schema required a string for image.tag. Quoting 123 met the requirement. Removing the quotes gave a number."
    )
    labels = [
        (0, "2023   Before the first fix"),
        (1, "2023   Remove warning"),
        (9, "2025   Before the branch"),
        (10, "July 1   Return early"),
        (12, "July 8   Add warning"),
        (3, "July 17   Merge"),
        (15, "June 2026   Proposed fix"),
        (4, "December   Before repair"),
        (5, "December   Final repair"),
    ]
    table = []
    for i, label in labels:
        checks = [r for r in trials if r["order"] == i and r["layout"] == "missing"]
        bad, good = [r["tests"] for r in checks]
        assert checks[0]["case"] == "number"

        def grade(r, want):
            return ("Fail" if r["rc"] else "Pass", TEAL if bool(r["rc"]) == want else WARM)

        table.append(
            [
                label,
                grade(good["strict"], False),
                grade(bad["ordinary"], True),
                grade(bad["strict"], True),
                "Yes" if bad["strict"]["mismatch"] else "No",
            ]
        )
    b.grid(
        ["No parent templates", "Valid, strict", "Bad, ordinary", "Bad, strict", "Schema error"],
        table,
        [160, 76, 87, 72, 87],
        dy=19,
        highlight=(1, 8),
    )
    b.caption(
        "Pass and fail give process exit status.",
        "A bad chart should fail. On July 17 strict mode rejected the bad chart for the wrong reason. The final column checks for the child’s type mismatch. Green status words agree with the desired exit status. Orange ones disagree.",
    )
    b.head("Change one decision at a time")
    b.para(
        f"At the July merge and the December parent, reducing only the severity restored strict success for the valid chart. Both lint commands then accepted the bad chart. The {link(PR + '32208', 'unmerged June proposal')} made precisely this production edit at its own parent, with the same result. At the {link(PR + '33021', 'December repair')}, restoring only the warning broke the valid chart again but kept the type check."
    )
    b.para(
        "With an empty directory or an ordinary parent template, every version passed the valid case and caught the invalid one. Local rendering rejected the number and accepted the string throughout. When we put a regular file in place of the directory, the July 17 and December 12 versions reported a path error even for a valid string."
    )
    b.para(
        "The July 1 version is especially instructive. A reminder about strict CI alone could have appeared fully satisfied. The branch already let invalid values pass, a week before it introduced the warning."
    )
    b.note(
        "Sixteen builds, four path layouts, two inputs, three commands and two runs give 768 results. The repeated responses matched after normalizing scratch paths. These are controlled checks of selected versions, not independent observations of users."
    )


def assertions(b):
    selected = results("action")
    assert len(selected) == 50 and all(t["ordinary"] for t in selected)
    assert all(t["strict"] == (t["i"] == t["j"] and t["i"] not in [6, 7, 8, 15]) for t in selected)
    b.page("helm-assertions", SECTION, "The test already knew the answer")
    b.lead(
        f"The {link(TEST, 'old action test')} required a chart with no templates to pass in strict mode. Changing that expectation was part of the same commit that restored the warning."
    )
    b.para(
        "We exchanged tests in both directions, changing no production code. All four pairs used the same historical chart, byte for byte. The strict test passed against its own code on both sides of each change. It failed every time we exchanged them."
    )
    b.grid(
        ["Production change", "Expected errors", "Old test, new code", "New test, old code"],
        [
            ["2023 merge", "1 to 0", "Fail", "Fail"],
            ["2025 warning edit", "0 to 1", "Fail", "Fail"],
            ["2025 merge", "0 to 1", "Fail", "Fail"],
            ["2026 repair", "1 to 0", "Fail", "Fail"],
        ],
        [144, 100, 119, 119],
        dy=20,
    )
    b.caption(
        "Every ordinary subtest passed.",
        "The isolated July edit and its merge overlap. These eight crossings and 17 checks without exchanging tests each ran twice. The extra build is the immediate parent of the warning edit, after a branch merge.",
    )
    b.head("Tests can also disagree with each other")
    b.para(
        f"Both new rule tests in the {link(PR + '32208/files', 'June proposal')} passed. Its inherited action test still required one strict error and failed. None of those three tests required the linter to catch the invalid child value. The proposal closed without merging."
    )
    b.para(
        f"During {link(PR + '33021#discussion_r4871322105', 'December review')} the schema example prompted {link(PR + '33021#issuecomment-7585069699', 'a correction')}. The final changes cover the missing directory, a file in its place and the child schema. We ran those tests in each of the two chart packages. Reducing severity alone passed the first two and failed the third. All six passed on the final code."
    )
    b.head("Reproduction boundary")
    b.para(
        "We verified the unmerged branch against its public diff. We compiled screened Go sources with Go 1.27.5 for Apple silicon and verified the pinned modules. Chart commands and selected tests ran offline in disposable sandboxes with no cluster or user credentials. We used local dependencies and an empty client configuration."
    )
    b.note(
        "Earlier trial output with a missing configuration contained a timestamped warning. We supplied a configuration with no users, contexts or clusters uniformly. Test repeats retain hashes before and after masking durations and variable Go pointer addresses. We did not run the full suite or distribution binaries."
    )


def searching(b):
    (source,) = results("search")
    assert source["search"][0]["sites"]["implementation"] == [WHY] * 4
    b.page("helm-blame", SECTION, "Which version of history?")
    b.lead(
        f"A {link(ACCOUNT, 'later account by a maintainer')} emphasized the issue discussion and ambiguous documentation. We found the CI rationale in ordinary line history as well."
    )
    b.para(
        f"At the branch base and again just before the 2025 merge, ordinary Git blame attributed all four changed validation lines and three lines of the strict test to {link(GIT + WHY, 'the earlier branch commit')}. Its message linked issue 8033 and explained how strict CI could fail. The {link(GIT + source['commits'][2]['head'], 'mainline merge')} named the review and the missing-directory warning. It omitted the reason."
    )
    b.grid(
        ["At the July 1 base", "Ordinary Git", "First parent"],
        [
            ["Rank in validation file history", "16", "13"],
            ["Rank in action test file history", "3", "3"],
            ["Search the exact old status condition", "1", "1"],
            ["Messages with template and warning", "3", "1"],
            ["Messages with template and --strict", "1", "None"],
            ["Blame the controlling call and comment", "No", "No"],
        ],
        [294, 94, 94],
        dy=19,
    )
    b.caption(
        "Hindsight queries.",
        "The two target commits represent the same integration. Message terms are case-insensitive substrings across all earlier commits. File history is newest first. At the merge parent the validation ranks became 17 and 14. Both versions still recovered the implementation lines.",
    )
    b.head("What the contemporary evidence supports")
    b.para(
        "We inspected 129 current entries across eight public issues and reviews, including 14 empty reviews. In the 2025 proposal body and its seven nonempty replies we found no literal 8033, 11586, --strict or schema. A later edit can change what survives. The warning and the test expectation were explicit in the patch. Whether anyone anticipated the downstream costs remains unknown."
    )
    b.head("How often did the omitted branch change the reading?")
    d = data("secondary")["engineering"]
    assert d["ceiling"] == 224 and d["new_points"] == 17
    b.para(
        "Only 33 of our 986 engineering pairs had a merge at either end. Reading the branch histories yielded 17 new or higher-priority points. Two added a match and one displaced a goal that had returned. The total moved from 197 to 198. Even crediting all 33 gives 224. This bound is conditional on our mainline citation screen."
    )
    b.note(
        "We also examined ten rollbacks involving a merge. Their inclusion brought the supplemental reading to 246 branch messages. The rollback count with a recurring point moved from 31 to 32 of 184. None of the extra messages postdated its integration."
    )


def routes(b):
    rows = results("routes")
    turns = results("confirm")
    assert len(rows) == len(turns) == 23
    assert turns[9]["move"]["action"] == "confirm"
    b.page("helm-placements", SECTION, "One decision, four places to file it")
    b.lead(
        "We asked where a 2023 explanation would surface during the 2025 review. We supplied the same reason in each store. It explained why strict checks must pass. It said nothing about child schemas."
    )
    b.head("February   /   The path changed")
    b.para(
        f"The intended warning fixture was empty after the 2023 fix, so it had no selectable line. We used an error fixture changed in the same patch. In {link(GIT + turns[9]['head'], 'a directory move')}, review raised the record even though the selected line was identical. We compared copies of the same store. In one we confirmed the new address after reading the line. In the other we left the move pending."
    )
    b.head("July   /   A line disappeared")
    cells = []
    for key, label in [
        ("validation", "Validation function"),
        ("call", "Call and comment"),
        ("leave", "Fixture, still pending"),
        ("act", "Fixture, move confirmed"),
        ("assertion", "Strict assertion"),
    ]:
        pool = rows if key in ("validation", "call") else turns
        field = key + "_confirmed" if pool is rows else key
        changes = [r["records"][field] for r in pool]
        alerts = ["Yes" if changes[n]["step"] else "–" for n in (15, 19, 22)]
        count = sum(bool(t["aggregate"]) for t in changes[15:21])
        cells.append([label, *alerts, f"{count} / 6"])
    b.grid(
        ["Record location", "July 1", "July 8", "Merge", "Branch"],
        cells,
        [220, 63, 63, 61, 75],
        dy=19,
    )
    b.caption(
        "Where review raised a confirmed record.",
        "Each date compares a commit with its first parent. The last column compares each of six successive branch tips with its merge base. The six reviews accumulated many of the same changes.",
    )
    b.para(
        "Once the line disappeared, the pending record lost its match. Its twin still referred to the right path. A reviewer could now see the reason even with the line gone. The assertion stayed precisely located through both edits and first raised a warning when the expected answer changed."
    )
    b.head("The price of an early warning")
    b.para(
        "Before July, lookup at the call missed the validation note and vice versa. Both production selections broke on the first edit. Lookup then returned the note even at line one of the file. Leaving either note as a proposal had already made it appear as a proposal on all twelve earlier changes to that file, without a change alert."
    )
    b.note(
        "Two fresh runs agreed for each design. We used m3m 0.1.2 on exact Git files across 23 visits. All full trees failed our link screen. We first exposed three files and then added the assertion file. The fixture control agreed on all 221 common queries. We selected these placements with knowledge of the later edits."
    )


def hooks(b):
    rows = results("hooks")
    assert len(rows) == 128 and all(r["codex"] == r["claude-code"] for r in rows)
    b.page("helm-hooks", SECTION, "The same search with a path")
    b.lead(
        "At the base of the July branch, both searches for validateTemplatesDir found the same two lines. Only the command naming the file also brought the earlier decision into view."
    )
    b.head("Two searches in the same working tree")
    b.para(
        "We ran rg -n validateTemplatesDir with and without pkg/lint/rules/template.go as an argument. We passed the shell command and its real output to each m3m adapter. We also tried searches for the assertion and the fixture. Each record lived in its own store."
    )
    items = []
    for name, label in [
        ("file", "Read a whole file"),
        ("top", "Read line one"),
        ("lines", "Read specific lines"),
        ("explicit", "Search a named file"),
        ("project", "Same search, no path"),
        ("history", "Search Git at HEAD"),
    ]:
        selected = [
            r
            for r in rows
            if r["read"] == name
            or (name == "lines" and r["read"] in {"strict", "fixture", "validation", "control"})
        ]
        n = len(selected)
        shown, hints = [
            sum(r["codex"]["returned"][k] for r in selected) for k in ("reason", "suggestion")
        ]
        items.append([label, str(n), str(shown), str(hints), str(n - shown - hints)])
    b.grid(
        ["Command", "Trials", "Reason", "Hint", "Silent"],
        items,
        [197, 66, 82, 64, 73],
        dy=19,
    )
    b.caption(
        "Response per adapter.",
        "Five placements at four points in history. The production placements each had two relevant line ranges. Claude Code and Codex adapters agreed in two runs. No reason appeared at session start.",
    )
    b.head("A suggestion leaves another decision")
    b.para(
        "Of 68 file and line reads, 25 returned the reason and 34 suggested a lookup. Explicit lookup at those same file and line addresses returned the reason 49 times. In 24 cases a reader would need to ask. Nine were line one after the selected text had broken. Returning a file-wide match there could distract the reader."
    )
    b.head("How to count an opportunity")
    b.para(
        "A log entry saying that an agent used search would collapse three different events. The command can locate the code, the tool can suggest another request, and the explanation can actually reach the agent. The study records these separately. A reader can also deliberately ask about the file without ever issuing a text search."
    )
    b.note(
        "The path comparison uses four files. Git searched the full committed tree and also changed the syntax. Two searches naming the fixture found no lines. We called the hook anyway and one returned a reason. Among successful named searches alone, 16 of 18 returned it. These scripted calls establish delivery opportunities, without measuring agent behavior or a gain in repairs."
    )


def article(a):
    a.head("When the old test was already there", 2)
    a.p(
        "A Helm chart can rely entirely on its dependencies. In 2023 Helm stopped warning when the chart lacked a templates directory. A warning alone made strict checks fail in continuous integration. Two years later Git blame still led directly from the affected lines to that explanation.",
        (
            "Helm, change removing the missing-directory warning, July 9, 2023, merged August 1.",
            "change removing the missing-directory warning",
            GIT + WHY,
        ),
        " The project also had a test that required strict success.",
    )
    a.p(
        "In July 2025 a contributor corrected a file check that ignored errors. In review, participants discussed compatibility, the documentation and valid charts with no templates.",
        (
            "Helm, review of pull request 31019, July 12, 2025.",
            "review of pull request 31019",
            PR + "31019#discussion_r2202723745",
        ),
        " The commit restoring the warning also changed the test to require one error.",
        (
            "Helm, change to the warning and strict assertion, July 8, 2025 UTC.",
            "change to the warning and strict assertion",
            GIT + EDIT,
        ),
        " We rebuilt both versions. Each passed its own test and failed the other’s on the same chart.",
    )
    a.p(
        "A user reported failing CI in June 2026.",
        ("Helm, issue 32206, June 11, 2026.", "issue 32206", ISSUE + "32206"),
        " An unmerged proposal lowered the severity. Both its new tests passed. The inherited strict assertion failed. More importantly, the proposal still accepted invalid values in a dependent chart. A reviewer pointed out the gap during a second attempt in December.",
        (
            "Helm, discussion of child schema validation in pull request 33021, December 9–10, 2026.",
            "discussion of child schema validation",
            PR + "33021#issuecomment-7561187363",
        ),
    )
    a.p(
        "We varied these decisions separately. Lowering severity alone let a valid chart pass but missed a number where the child required a string. Restoring validation while keeping the warning caught the number but rejected the valid string in strict mode. In fact the first July branch version had already lost validation a week before it added the warning. A handoff that protected strict success alone could have missed this second problem."
    )
    a.p(
        "We placed the 2023 explanation in separate m3m stores. One copy referred to a test fixture that moved in February 2025. We checked the selected line and confirmed its new address in one store. When the line disappeared in July, review raised that record. The copy left pending at the old address stayed silent through the merge. Placing the same reason on the strict assertion brought it up on the day that assertion changed. We chose the sites knowing the history. These are opportunities to intervene. We cannot say how the reviewers would have responded."
    )
    a.p(
        "Even the form of a search mattered. In a four-file checkout at the base of this branch, searching for validateTemplatesDir found the same two lines with or without the file argument. Only the command naming the file also brought up the reason. Across five placements and four dates both m3m adapters returned the note for 16 of 18 successful searches naming a file and for none of 20 searches without that argument."
    )
