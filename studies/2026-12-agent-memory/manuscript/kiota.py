"""Two different explanations for why a developer asks for a decision that is on file."""

from .layout import data, link, rows

BASE = "https://github.com/microsoft/kiota/"
HELP = BASE + "issues/4893#issuecomment-2203864549"
EXAMPLE = BASE + "issues/3066#issuecomment-1702968851"
PIN = "0254c190104cc94ae800afeb63ba1d9ea6582674"
SEEN = BASE + "issues/4945#issuecomment-2214182148"
ANSWER = BASE + "issues/4945#issuecomment-2223104769"
TIP = "3fe38606f06a9e3158377c137290dfb61a3d277b"
COMMENT = BASE + "blob/" + TIP + "/src/Kiota.Builder/Plugins/PluginsGenerationService.cs#L916-L918"
TEST = (
    BASE
    + "blob/"
    + TIP
    + "/tests/Kiota.Builder.Tests/Plugins/PluginsGenerationServiceTests.cs#L314-L319"
)
SERVICE = BASE + "blob/" + PIN + "/src/Kiota.Builder/"


def extension(b):
    q = data("kiota-history")["extension"]
    raw = data("kiota-external")
    assert len(raw["messages"]) == 27 and q["opening"]["revision"] == PIN
    src = [r["url"] for r in raw["release"]]
    b.page("kiota-name", "Appendix   /   Recorded decisions", "An example that almost answers")
    b.lead(
        f"A Kiota user {link(HELP, 'reported giving up')} after reading the manual and two earlier issues. They could not find how to annotate a schema to supply an exception message. One of those discussions actually contained an example."
    )
    b.head("The difference was two hyphens and capitalization")
    b.para(
        f"In September 2023, {link(EXAMPLE, 'a proposed YAML example')} used <b>x-ms-primaryErrorMessage</b>. A follow-up used the same spelling. The other cited discussion contained neither spelling. The 27 bodies and comments, including one empty body, have update dates before the June 2024 report."
    )
    b.para(
        f"The last mainline version before the issue {link(SERVICE + 'Kiota.Builder.csproj#L47-L49', 'declared version 1.6.14')} of {link('https://www.nuget.org/packages/Microsoft.OpenApi/1.6.14', 'Microsoft.OpenApi')} and its {link('https://www.nuget.org/packages/Microsoft.OpenApi.Readers/1.6.14', 'reader')}. In the corresponding source the {link(src[0] + '#L21', 'name')} is <b>x-ms-primary-error-message</b>. The {link(src[1] + '#L100-L101', 'registration')} and {link(src[3] + '#L172-L183', 'lookup')} use the name as a key. Kiota {link(SERVICE + 'KiotaBuilder.cs#L1084-L1088', 'checks that key')} for a custom property and a typed extension."
    )
    b.grid(
        ["Search of the checkout", "Lines", "Files"],
        [
            [
                title,
                str(len(q["terms"][term][kind])),
                str(len({r[0] for r in q["terms"][term][kind]})),
            ]
            for title, term, kind in [
                ("Generated name as a word", "MessageProp", "word"),
                ("AddPrimaryErrorMessage", "AddPrimaryErrorMessage", "all"),
                ("PrimaryErrorMessage", "PrimaryErrorMessage", "all"),
                (
                    "OpenApiPrimaryErrorMessageExtension",
                    "OpenApiPrimaryErrorMessageExtension",
                    "all",
                ),
                ("Hyphenated key", q["forms"][1], "all"),
                ("Key in the issue", q["forms"][0], "all"),
            ]
        ],
        [302, 90, 90],
        dy=19,
    )
    b.caption(
        "Case-insensitive search.",
        "We searched tracked text for MessageProp as a whole word and used substrings for the rest. Shortening the name from the discussion exposes the extension type. Its definition sits outside the checkout.",
    )
    b.head("What a reader can verify")
    b.para(
        f"The {link(SERVICE + 'Writers/CSharp/CodePropertyWriter.cs#L61-L65', 'C# writer')} uses the selected property path when it can find one. Otherwise the exception falls back to the base message, precisely the behavior the developer had questioned. The {link(SERVICE + 'Writers/ProprietableBlockExtensions.cs#L42-L47', 'path search')} can use the marker that Kiota reads from the schema."
    )
    b.para(
        f"Git provided a shorter route once we had the type. Only {link(BASE + 'commit/' + q['commits'][0], 'one mainline change')} altered its occurrence count in source. The merge title itself contained the hyphenated key. The user’s {link(BASE + 'issues/4893', 'original bug')} was a separate naming collision that broke compilation."
    )
    b.note(
        "Static check only. We cannot tell what the user read, whether they tried the example or whether a better pointer would have retained them. Treating an early suggestion as the shipping rule would preserve a discrepancy."
    )


def lifespan(b):
    d = data("kiota-history")["trace"]
    assert d["spans"][-1][1] == 6302 and len(d["blobs"]) == 110
    b.page("kiota-life", "Appendix   /   Recorded decisions", "A reason that stopped applying")
    b.lead(
        f"Another Kiota contributor {link(SEEN, 'asked why')} plugin generation stripped response data. They already had a commit, a pull request and the original request. We checked all three."
    )
    b.head("May and June 2024   /   The reason was there")
    b.para(
        f"The {link(BASE + 'issues/4672', 'request')} said an orchestrator would not use those responses and they could enlarge the document. The {link(BASE + 'commit/f3d039d093cbf5a8e284bacabaceff966e8b9025', 'work in progress')} identified cleanup. The {link(BASE + 'pull/4748', 'review description')} explained the size objective. The code substituted a single text response. Two assertions required just one result."
    )
    b.head("July and August   /   The assumption changed")
    b.para(
        f"The {link(ANSWER, 'answer')} made the assumption precise. Copilot returned text and needed a shorter description to plan calls. A {link(BASE + 'issues/4945#issuecomment-2224256649', 'planned consumer')} needed structure for cards. A {link(BASE + 'issues/4945#issuecomment-2274160978', 'second report')} described a current requirement for JSON. The team agreed to stop replacing responses. The implementation had moved in the meantime."
    )
    b.grid(
        ["Change", "Behavior under test", "Mainline versions"],
        [
            ["June 4   #4748", "Keep one text response", "150"],
            ["July 26   #5028", "Move the same rule to a visitor", "69"],
            ["Aug 9   #5118", "Preserve response counts", "519"],
            ["Nov 28   #5842", "Remove an error response", "2,111"],
        ],
        [110, 229, 143],
        dy=22,
        highlight=(2,),
    )
    b.caption(
        "Through December 21, 2026.",
        "Each interval includes its first change. These are the 2,849 mainline snapshots of one project. The linked tests cover two example operations. We inspected code and assertions without running the generator.",
    )
    b.head("When the comment became misleading")
    b.para(
        f"The {link(COMMENT, 'comment at the call site')} still described a single empty 2XX after {link(BASE + 'pull/5118', 'the reversal')}. We checked all 2,629 later changes. The wording persisted through {link(BASE + 'pull/5842', 'a narrower filter')} on 4xx and 5xx responses. The {link(TEST, 'assertions')} changed from one result to the original count, then to one fewer in each example."
    )
    b.para(
        "Only 110 distinct file versions needed inspection across this history. We followed the service, visitor and test by path, with Git object identity for the intervening snapshots. Most changes concerned other files. A long interval does not mean that thousands of people inspected the comment."
    )
    b.note(
        "Asking for the reason is compatible with having found it. A durable record would be more useful if it named the dependency, making a new consumer a reason to reopen the decision."
    )


def article(a):
    a.head("When someone has already found the source", 2)
    a.p(
        "In July 2024 a Kiota contributor named a commit, a review and an earlier request and still asked why plugin generation replaced responses with a single string.",
        (
            "Microsoft Kiota, question about response data, July 8, 2024.",
            "question about response data",
            SEEN,
        ),
        " The request already said the orchestrator would ignore the responses and the document could become too large.",
        (
            "Microsoft Kiota, original request 4672, May 16, 2024.",
            "original request 4672",
            BASE + "issues/4672",
        ),
        " A reply made the assumption concrete. Copilot then needed only text. Other participants described uses requiring more structure, including a consumer that needed JSON. A month later the team reversed the policy.",
        (
            "Microsoft Kiota, issue 4945, July and August 2024. See also change 5118.",
            "issue 4945",
            ANSWER,
        ),
    )
    a.p(
        "The comment at the call site still described a single response. It survived all 2,629 subsequent mainline changes we examined, including the introduction of a narrower filter. The tests changed with both decisions.",
        (
            "Microsoft Kiota, generation service at the pinned tip, December 21, 2026.",
            "generation service",
            COMMENT,
        ),
        " The question exposed a change in what the team needed. A record of the original conclusion alone would have preserved the wrong answer.",
    )
    a.p(
        "We replayed those changes with the same statement linked at different locations. After we dealt with a refactor, a link to the test drew attention to both policy changes during review. A link to the comment missed both. A person following the comment could still find a confirmed, obsolete rule. This example uses hindsight to choose the sites and supply repairs.",
    )


def play(b):
    visits = rows("kiota-results")
    assert len(visits) == 112 and sum(int(r["writes"]) for r in visits) == 48
    assert sum(r["refusal"] == "same" for r in visits) == 6
    b.page("kiota-play", "Appendix   /   Recorded decisions", "Which line would raise the alarm?")
    b.lead(
        "We placed the original Kiota decision at four alternative locations in m3m. The test alone would have prompted both checks. A record on the comment could look clean through both policy changes."
    )
    b.para(
        "At each change we ran review on the parent diff, scanned all drift and tried lookup at the three current locations. We then maintained the record with full knowledge of the new policy, even without a warning. We visited all three parents and the final checkout too."
    )
    results = []
    for key, title in zip(
        ["comment", "operation", "test", "joint"],
        ["Comment", "Implementation", "Assertion", "All three"],
    ):
        items = [x for x in visits if x["arm"] == "follow" and x["place"] == key]
        marked = ["Yes" if x["review"] == "1" else "–" for x in items if x["when"] == "review"]
        assert items[-1]["current"] == "1" and len(marked) == 3
        results.append([title, *marked, str(sum(int(x["writes"]) for x in items))])
    b.grid(
        ["Linked to", "Refactor", "Preserve", "Filter", "Writes"],
        results,
        [146, 86, 86, 86, 78],
        dy=22,
        highlight=(2,),
    )
    b.caption(
        "Each yes means the record appeared in review before the operator acted.",
        "The columns follow changes 5028, 5118 and 5842. Writes include confirmation after each successful replacement or update, excluding the initial link and confirmation. We repeated the replay with fresh stores. All observations matched.",
    )
    b.head("Why one operation missed the filter")
    b.para(
        "The replacement logic had moved from the service into a visitor. We followed it there and the reversal triggered a review. The new filter then appeared in the service. Looking up the new filtering line missed the maintained visitor record. The old assertion changed again and exposed the decision."
    )
    b.head("Why a clean record can still be wrong")
    b.para(
        "In a second branch the operator tried replacement only. On the comment, both policy changes left the selections the same. The CLI refused both attempts and suggested an in-place update. At the tip the outdated record was still confirmed and returned by lookup. The drift scan was empty. Following the suggestion corrected both statements. Each branch also saw a harmless refusal to replace the unchanged assertion at the refactor."
    )
    b.para(
        "Leaving the original record alone produced a different failure. All four versions were stale at the tip, all four had pending drift, and lookup found the joint one at each current location. Conversely the maintained test and joint records drew drift alerts at the tip despite stating the current rule."
    )
    b.note(
        "A review result flags a relationship for inspection. It cannot establish whether a claim is still true. These are scripted alternatives for one known decision, with sites chosen in hindsight."
    )
