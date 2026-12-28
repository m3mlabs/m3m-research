"""Alternatives to a separate linked record when the information survives."""

import json

from .figures import point
from .layout import DATA, data, rows


def options(b):
    b.page("same-words", "10   /   Alternatives", "What if we keep the same words?")
    b.lead(
        "Saving a decision helped when its original source disappeared. Putting a maintained copy in the code worked even better in a fresh comparison with Opus."
    )
    b.para(
        "We took the same 64 histories with two missing approvals. In one copy, each of six explanations was linked to its field in the contract. In the other it was a comment on that line. Both copies started with the July text, received the October update and retained the same background notes. We checked every revision, including the executable syntax of the contract."
    )
    q = point("C")
    assert q["mean"] == -0.25 and q["lost"] == 16 and q["gained"] == 0
    metrics = data("inline-results")
    obs = data("inline-answers")
    calls = []
    for arm, label in [("inline", "Maintained comments"), ("linked", "Linked records")]:
        stats = obs["expiry/" + arm]
        calls.append(
            [
                label,
                metrics["receipts"][arm]["expired_current"] // 2,
                stats["resolved"],
                stats["classes"]["Q"],
                stats["classes"]["W"],
            ]
        )
    assert [r[1:] for r in calls] == [[64, 64, 6, 58], [51, 48, 34, 30]]
    b.grid(
        ["On 64 jobs each", "Both arrived", "Completed", "Asked", "Caveat only"],
        calls,
        [154, 88, 83, 63, 94],
        highlight=(0,),
    )
    b.caption(
        "Same rules after expiry.",
        "Arrival requires both missing explanations before editing. Completed means all six choices and the interface passed. Asked means an explicit request about a rule or its evidence. A correct implementation can still come with a request.",
    )
    b.para(
        "With linked records, accuracy on the two expired rules fell by 25.0 percentage points, with a 95% paired interval from −35.9 to −14.1. On all 16 losses the linked copy missed both rules. Omitting one domain at a time left a gap of 21.4 to 26.8 points. Mean reader cost was 6,836 units higher with links, with an interval from −1,613 to +15,285."
    )
    b.head("Why did comments win?")
    b.para(
        "Thirteen workers read the contract as part of a group without receiving the linked rules in any recorded return. The same kind of read brings a comment along with the code. Three more workers received the linked rules and stopped because they could not confirm the original approvals."
    )
    b.para(
        "In Cedar’s meter export, both workers found a threshold of three missing readings and the same three quality codes. The worker with the comments used them and suggested checking the sign-offs. The worker with the proposed records cited the missing originals, asked for them and made the adapter stop. Committed comments and proposals can signal different authority."
    )
    b.head("A simpler option when the archive survives")
    b.para(
        "On 64 full archives, we supplied the newest approval for each field by joining the account’s three names. Opus solved all 64 with this query and all 64 with the usual search and linked records. The latter cost 832 fewer units per reader on average, with a 95% interval from −4,298 to +5,962."
    )
    b.note(
        "The comments had an obvious home and perfect upkeep. The join relied on regular data. We have no comparative estimate of author effort, access control, acceptable content in a repository or maintenance cost across these options."
    )


def comments(b):
    b.page(
        "comments", "Appendix   /   Information alternatives", "When a warning hides the contract"
    )
    b.lead(
        "A warning could flag a genuine omission, a temporary delay or a call that already contained every required rule. We traced the 64 sessions with linked decisions."
    )
    diagnostic = data("inline-second-read")
    g = diagnostic["totals"]["linked"]
    assert [
        g[k]
        for k in (
            "warning",
            "called",
            "first_warning_with_text",
            "later_recovery",
            "empty",
            "hook_clip",
            "query_clip",
        )
    ] == [53, 0, 10, 30, 13, 0, 0]
    assert diagnostic["ceiling"] == 13 and all(
        r["wildcard"] for r in diagnostic["missing"].values()
    )
    b.grid(
        ["First warning with a contract read", "Linked", "Inline"],
        [
            ["Current explanations in the same return", 10, 56],
            ["Recovered later, before the edit", 30, 0],
            ["No complete current text observed", 13, 0],
            ["No qualifying warning", 11, 8],
        ],
        [312, 85, 85],
        highlight=(2,),
    )
    b.caption(
        "One row per session.",
        "A qualifying return names the path in the action, contains the header or all six mappings, and includes a capacity warning from the hook. None of those warnings named the contract as skipped. Explanations in comments reach the reader in ordinary command output.",
    )
    b.para(
        "All 13 misses placed a documentation wildcard before the contract. For each of those histories, both decoders returned the six rules when the contract was read separately after the wildcard in our earlier replay. That replay has the same final schema and rules. The linked comparison adds an empty July commit."
    )
    b.para(
        "Following up on all 53 warnings could supply otherwise unobserved text in at most 13 jobs. Among the 13, six programs raised an exception and seven got four choices right. All three other losses raised an exception despite recorded delivery. A new query might also expose stale guidance."
    )
    b.para(
        "In the 51 sessions with recorded delivery, 18 received text only through explicit requests, 16 only through read hooks and 17 through both. In seven of the last group the automatic return accompanied a search. A mixed shell call can include a search, a file read and a memory request."
    )
    b.head("What the logs and grades can miss")
    b.para(
        "All 128 logs clipped some data. No successful pre-edit hook text or identified explicit memory result reached its logging cap in the linked condition. Requests mentioning a memory read were denied in 22 linked and six inline sessions, including three of the 13 misses. A denial can cover an entire grouped command."
    )
    b.para(
        "In r080 the inline worker read the rules and wrote the correct adapter. An import then failed. Git showed missing files, including the contract and batch code, both absent from the saved snapshot. The cause is unknown. Our hidden checks exercise the adapter directly. Counting this job as an inline failure leaves a −23.4 point difference. Omitting the pair yields −23.8."
    )
    b.note(
        "This diagnostic followed the grades. The extra test inputs left all 768 field scores unchanged. The assigned contrast includes every submission and estimates the effect of the full delivery channel, including Git visibility and proposal status."
    )


def coverage():
    entries = [json.loads(r) for r in (DATA / "joined.jsonl").read_text().splitlines()]
    assert len(entries) == 192 * 6
    assert all(row["available"] == row["correct"] and not row["wrong"] for row in entries)
    totals = []
    for label, channel, kept in [
        ("Trading name", "live", True),
        ("Old desk", "legacy", True),
        ("Agreement retained", "handover", True),
        ("Agreement expired", "handover", False),
    ]:
        cohort = [e for e in entries if e["tier"] == channel and e["available"] == kept]
        totals.append(
            [label, len(cohort), *[sum(e[k] for e in cohort) for k in ("search", "correct")]]
        )
    assert [sum(r[i] for r in totals) for i in range(1, 4)] == [1152, 327, 1024]
    return totals


def archive(b):
    b.page("indexing", "Appendix   /   Information alternatives", "Joining the three names")
    b.lead(
        "A regular archive and one reliable registry let a short query put every surviving approval into the opening message. Agents continued to search."
    )
    b.para(
        "The query reads the trading name and task from the request, the three names from the registry and the output keys from the contract. It keeps the newest approved record for each key across the corresponding channels. It uses the format of the documents and sees neither the expected answer nor a record of what an agent did."
    )
    b.grid(
        ["Where filed", "Choices", "Initial search", "Registry join"],
        coverage(),
        [171, 84, 116, 111],
        highlight=(3,),
    )
    b.caption(
        "Coverage before any tool call.",
        "Each cell counts latest approvals. The first search returns three items for each of 192 histories. An item may be a distractor. The join made no wrong matches. Reversing both expired choices left the available text and results unchanged.",
    )
    b.head("A fresh comparison on 64 full archives")
    assert point("S")["tied"] == 64 and data("joined-stress")["all"]["strict"] == 768
    groups = rows("joined-decisions")
    assert len(groups) == 768
    cells = []
    for arm, label in [("joined", "Join at assignment"), ("current", "Current linked records")]:
        items = [set(r["recent"].split("|")) for r in groups if r["arm"] == arm]
        counts = [
            sum(bool(r & s) for r in items)
            for s in [{"prompt"}, {"search", "read"}, {"search_hook", "read_hook", "explicit"}]
        ]
        assert all(r & {"prompt", "search", "read"} for r in items)
        cells.append([label, *counts])
    assert cells[0][1:] == [384, 336, 0] and cells[1][1:] == [108, 376, 192]
    b.grid(["Opus sessions", "Opening", "Files or search", "Via m3m"], cells, [180, 88, 120, 94])
    b.caption(
        "First opportunity through the start of editing.",
        "Columns can overlap. Both conditions had the current approval text for all 384 choices by ordinary means, including the opening message. We counted 324 search calls with the join and 317 with the current records.",
    )
    b.para(
        "The joined copy appended raw approvals to the usual search results. Its store held only background records. The other copy kept the usual opening and six additional current records in m3m. Both used the same account and archive, with the order randomized within job."
    )
    b.para(
        "Opus solved all 64 jobs in each condition, including the extra input checks. The mean difference on six rules was zero with a 95% interval of -5.6 to +5.6 points. Every final reply mentioned a qualification or uncertainty. Five with the join and seven with the links directly asked for verification."
    )
    b.note(
        "These reuse the complete-archive Opus histories. The query assumes stable keys, parsable fields, accurate dates and a simple decision policy. Its maintenance cost and its tolerance for inconsistent records were outside the comparison."
    )
