"""An overlapping Helm handoff where a reminder, omission and repair can all be checked."""

from .layout import data, link

SOURCE = "https://github.com/helm/helm/"
NOTE = SOURCE + "pull/10521"
THREAD = SOURCE + "pull/10527"
REVIEW = THREAD + "#pullrequestreview-851065911"
HINT = THREAD + "#discussion_r783502427"
REPORT = THREAD + "#discussion_r783512109"
BEFORE = "ee382eb169bab70a3b44571ce5c363b80f1399e1"
AFTER = "808a2d1908088137a16d086dd86802ece7bd13b3"
CHANGE = SOURCE + "commit/" + AFTER
R = "internal/resolver/resolver.go"
C = "internal/experimental/registry/client.go"


def matter(b):
    d = data("helm-evidence")
    assert len(d["probe"]["runs"]) == 32 and len(d["entries"]) == 6
    b.page("reminder", "13   /   Public histories", "The reminder was already written")
    b.lead(
        f"A developer {link(NOTE, 'left a note for reviewers')} about work that depended on a new API. A day after the change landed, a reviewer found the omission. The developer {link(REPORT, 'pointed back to the note')} and said they had forgotten."
    )
    b.head("A different build, returned without an error")
    b.para(
        "Helm lets people request a release by version. An OCI registry tag cannot contain the plus sign in 0.3.0+build.1, so Helm stores 0.3.0_build.1. When a new feature started listing registry tags, the team needed to undo that substitution before interpreting versions."
    )
    b.para(
        f"That step was missing. A {link(REVIEW, 'reviewer reported')} getting 0.3.0 when both builds existed. A {link(HINT, 'comment')} identified the conversion. The last {link(CHANGE, 'commit')} before merge added it. We ran the actual parsing and matching code from either side of that commit."
    )
    b.grid(
        ["Available registry tags", "Before conversion", "After conversion"],
        [
            ["Plain and build 1", "Plain", "Build 1"],
            ["Build 1 only", "No match", "Build 1"],
            ["Plain only", "Plain", "Plain"],
        ],
        [196, 143, 143],
        dy=23,
        highlight=(0,),
    )
    b.caption(
        "Request for build 1.",
        "A missing conversion silently dropped one option. When only the plain version existed, both programs still chose it. This comparison isolates the last edit. Earlier review work had already added exact matching.",
    )
    b.head("Why the repair landed in a different method")
    b.para(
        "The note told a future reader to convert tags in the dependency resolver. By the time that method received its list, a new registry method had discarded the affected tags. The downloader used the same registry method. The fix belonged upstream of both."
    )
    b.para(
        "A developer who knew to look for the underscore could already find the convention in the same file as the fix. Our replay found a resolver reminder when asking about the entire method. Asking about the faulty line alone missed every placement we tried."
    )
    b.head("What to carry forward")
    b.para(
        "A handoff could preserve a testable requirement across the change in design. Given both registry tags, asking for build 1 must select it, in either listing order. A plain request should still get the plain build. Both outcomes can be checked before review, wherever the conversion ends up."
    )
    b.note(
        "This case was selected after reading the discussion. The two changes overlapped. Review caught the mistake before integration. We can demonstrate the failure and where a reminder could appear. We cannot count a prevented production incident."
    )


def method(b):
    d = data("helm-evidence")

    def code(f, which, label):
        return link(SOURCE + "blob/" + BEFORE + "/" + f + "#L" + which, label)

    b.page(
        "reminder-method", "Appendix   /   Recorded decisions", "Where could the reminder appear?"
    )
    b.lead(
        "We saved a paraphrase of Helm’s earlier note at three sites in separate local stores. It named the resolver in every version. We asked about the code just before the correction."
    )
    b.para(
        f"The earlier integration was January 11, 2022. The tag listing work has an earlier author date and a later commit date. We do not know when the author read the note. On January 12 the reported failure preceded the final {code(C, '605-L622', 'faulty version')}. The suggestion to restore plus signs came between that commit and its correction. The acknowledgment followed."
    )
    table = []
    for i, placement in enumerate(
        ["Resolver declaration", "Resolver OCI branch", "Client explanation"]
    ):
        proposed, confirmed = d["entries"][2 * i : 2 * i + 2]
        assert proposed["lookup"] == confirmed["lookup"]
        assert not proposed["prior"] and not confirmed["prior"]
        assert proposed["review"] == [["proposals"]] and not confirmed["review"]
        table.append(
            [
                placement,
                *[
                    "Yes" if proposed["lookup"][x] else "·"
                    for x in (R + ":148", R + ":58-203", R, C + ":607", C + ":577-624", C)
                ],
            ]
        )
    b.grid(
        ["Saved at", "Call", "Resolve", "R file", "Parse", "Tags", "C file"],
        table,
        [150, 47, 65, 59, 54, 51, 56],
        dy=23,
    )
    b.caption(
        "A dot means no return.",
        "Read the call in Resolve, its full method or the entire resolver file. Repeat for the faulty parse in Tags and the client file. Both proposed and confirmed states gave the same lookup results. Review of the branch listed every proposal and raised no confirmed record. Neither state had a prior warning.",
    )
    b.para(
        f"The {code(R, '146-L150', 'new call')} sat outside the old linked lines. Searching Go sources for underscore returned 11 lines, including the {code(C, '46-L51', 'explanation')}. The underlying issue number appeared twice. The earlier pull request number appeared nowhere in those files. We already knew these terms. Search here establishes availability only."
    )
    b.head("What the checks executed")
    b.para(
        "The ordinary checkout check rejected test fixtures containing external links. We mounted the 12 regular files in the complete branch diff with Git’s sparse checkout, checking every byte at each stage. The operator used m3m 0.1.2 with a fresh store for each site and state. A proposal on an edited file can appear for review even if its lines never changed."
    )
    b.para(
        "We extracted the loop after registry access and the entire version matcher. We used Go 1.26.5 with the historical module versions and checksums. Two revisions, four tag lists including both orders, two requests and two repetitions gave 32 runs. All repeats agreed. The plain request chose the plain tag whenever present. With build 1 alone the plain request changed from an error to that build."
    )
    b.note(
        "No live registry or full Helm command ran. The first execution stopped in the macOS loader. We gave the test access to system libraries and caches, retaining the block on network access. See helm-reminder.md and helm-evidence.json."
    )


def lifetime(b):
    d = data("helm-history")
    f = d["flag"]
    revs = f["series"]
    moved = data("helm-move")
    assert moved["cases"][0]["runs"] == moved["cases"][1]["runs"]
    note = SOURCE + "blob/" + revs[692] + "/pkg/cmd/repo_update.go#L74-L76"
    end = SOURCE + "blob/" + revs[-1] + "/pkg/cmd/repo_update_test.go#L176-L182"
    b.page(
        "reminder-life",
        "Appendix   /   Recorded decisions",
        "Two messages outlive a flag",
    )
    b.lead(
        f"The {link(SOURCE + 'pull/10024', '2021 update')} to Helm let users opt into an error when a repository failed. An {link(note, 'inline comment')} said to revisit the flag in Helm 4. The {link(SOURCE + 'pull/30699', '2025 change')} made failures an error by default and removed the flag."
    )
    b.para(
        "The later author reported that a note had been left. The comment, issue link and declaration survived together for 1,306 days and 692 intervening mainline changes, including a file move. First-parent Git attribution found the old integration directly. Which record the developer actually consulted is unknown."
    )
    b.para(
        f"Two failure messages in a test still said the flag was set. We followed the command and test over 1,498 revisions. The flag name was absent from the command file in all 805 revisions from removal to the pinned tip. Both {link(end, 'test messages')} named it throughout. The text could mislead someone reading a future failure. The assertions still required an error."
    )
    b.head("One move, two places to save the same reminder")
    b.para(
        "We replayed a confirmed reminder about this transition, tied either to the declaration with its comment or to the first test message. m3m found the move at both sites. A direct lookup worked on the new lines even without upkeep. Did review of the later removal flag the note?"
    )
    b.grid(
        ["Earlier link", "Response to move", "Prior warning", "At removal"],
        [
            ["Declaration", "None", "Moved", "Absent"],
            ["Declaration", "Confirm", "None", "New warning"],
            ["Test message", "None", "Moved", "Old warning"],
            ["Test message", "Confirm", "None", "Absent"],
        ],
        [112, 138, 112, 120],
        highlight=(1,),
        dy=21,
    )
    b.caption(
        "Range review.",
        "Without confirmation the deleted span could no longer resolve to its new file. A full drift scan still reported it missing. Confirmation updated the path. The now broken link appeared in review. In the test, the linked line stayed intact and only the prior warning about the move could bring it back.",
    )
    b.para(
        "The two cases without action motivated the confirmation comparison. We repeated all four with the two affected files and with every regular file present. We excluded four symbolic links per tree. All results matched. These placements were chosen in hindsight. No developer or participant received a warning in this replay."
    )
    b.note(
        "The team correctly retired the inline comment. A separate memory could prompt a review, but confirming a move cannot update an untouched message whose meaning has changed."
    )


def parallel(b):
    d = data("helm-history")["parallel"]
    a = SOURCE + "issues/9332#issuecomment-"
    b.page(
        "reminder-parallel", "Appendix   /   Recorded decisions", "A fix landed in another thread"
    )
    b.lead(
        f"One contributor asked again for a review in August. Later that day they {link(SOURCE + 'pull/9333#issuecomment-905306959', 'reported finding the repair')} in the main branch. It had landed in June."
    )
    b.head("February   /   Is this a bug?")
    b.para(
        f"A Helm subchart could change settings in its parent. A developer {link(a + '774162748', 'quoted the manual')}. It ruled out this behavior, but the text went back to version 2. Had the rule changed in version 3? A reply {link(a + '774170509', 'recalled no deliberate change')}. Both the document and the recollection were available early."
    )
    b.head("May   /   Who can settle the question?")
    b.para(
        f"A {link(a + '847972479', 'maintainer reported')} that the group had reached no consensus on intent. The answer would affect both documentation and whether a code change could break compatibility. A contributor argued from the patch that the problem looked accidental. That is evidence about a likely cause. It does not identify an earlier decision."
    )
    b.head("June   /   A new source of authority")
    b.para(
        f"A {link(SOURCE + 'pull/9756', 'separate change')} had now addressed the behavior. We checked the {link(SOURCE + 'commit/' + d['patch'], 'cited patch')} against the first-parent integration. It prevented a value from being written over the merged result in the example and added a test for a value present in the child and absent in the parent."
    )
    b.head("August   /   A different task remains")
    b.para(
        f"The contributor reported finding the correction on rebase, almost 85 days after its integration. Across 48 intervening mainline changes the two relevant files stayed byte for byte the same. The {link(SOURCE + 'pull/9333', 'later integration')} simplified the control flow and added 12 more checks of settings at different levels."
    )
    b.para(
        "A team tracking intent at the start might save the unresolved question. After June a reader needed a pointer to the new test and the status of the competing change. An answer about what the original author meant was no longer necessary to see that the tested behavior had changed."
    )
    b.note(
        "The dates measure the time between the merge and the report. They do not measure time spent searching or show that the developer worked on the issue continuously. The same paths were involved. Checking the current branch was sufficient to find the change."
    )


def article(a):
    a.head("When the reminder is in the wrong place", 2)
    a.p(
        "Helm contributors had already written a reminder. A January 2022 pull request "
        "told reviewers that a forthcoming feature would have to restore plus signs in "
        "version tags in the dependency resolver.",
        ("Helm, pull request 10521, note for reviewers, January 2022.", "pull request 10521", NOTE),
        " In the overlapping change a reviewer reported that a request for 0.3.0+build.1 "
        "returned plain 0.3.0 when both existed. The developer pointed back to the earlier "
        "note and said they had forgotten.",
        (
            "Helm, pull request 10527, acknowledgment in review, January 12, 2022.",
            "acknowledgment in review",
            REPORT,
        ),
    )
    a.p(
        "A registry client had filtered out the affected tags before the resolver saw them. "
        "We replayed the historical parser and matcher on either side of the final correction. "
        "Restoring the plus sign in the client changed which build came back, in either listing "
        "order. A plain request succeeded throughout when both tags existed.",
        (
            "Helm, change to tag parsing, January 12, 2022. We used the recorded module versions and artificial registry lists.",
            "change to tag parsing",
            CHANGE,
        ),
    )
    a.p(
        "The convention was searchable in the same file. In isolated m3m stores, asking about "
        "the whole resolver method recovered a reminder linked to its declaration or its old "
        "registry branch. Asking about the faulty parsing line missed all three placements, "
        "including a link to an explanation elsewhere in the client. We selected this example "
        "after reading the discussion. The team caught it before merge. A reminder could have "
        "moved discovery earlier. Its added value would depend on where a reader looked."
    )
    a.p(
        "A second Helm handoff survived in the code. In 2021 a comment beside a temporary flag "
        "pointed to the issue and called for a change in Helm 4. The text survived a file move "
        "and 692 intervening mainline changes. In 2025 the new default landed and the flag "
        "disappeared. The author mentioned an earlier note. We cannot tell which one they used.",
        ("Helm, pull request 30699, March 21, 2025.", "pull request 30699", SOURCE + "pull/30699"),
        " Two messages in the corresponding test still said that the flag was set. Their "
        "wording survived all 804 subsequent mainline changes through December 21, 2026.",
        (
            "Helm, test failure messages in the pinned revision, lines 176 and 182.",
            "test failure messages",
            SOURCE
            + "blob/271f54b908259b3d20a242bba8b42be140c40f96/pkg/cmd/repo_update_test.go#L176-L182",
        ),
    )
