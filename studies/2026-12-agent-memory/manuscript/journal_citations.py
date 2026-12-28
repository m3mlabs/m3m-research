"""Public links made by later developers, with no use of repair scores."""

from .layout import data, rows


def historical(a):
    d = data("cited-substitution")["engineering"]
    assert [d[k] for k in ("n", "code", "git", "both", "direct", "generous")] == [
        50,
        14,
        28,
        14,
        28,
        39,
    ]
    a.head("Which decisions did developers themselves bring back?", 2)
    example(a)
    sample(a)


def example(a):
    phoenix = rows("citation-readings")[594]
    assert phoenix["project"] == "phoenixframework/phoenix" and phoenix["index"] == "595"
    base = "https://github.com/phoenixframework/phoenix/commit/"
    a.p(
        "In March 2015 Phoenix removed an example that read an environment variable too early. "
        "Developers might copy the example and discover the problem only at deployment.",
        (
            "Phoenix, “Do not use System.get_env/1 in config files,” March 4, 2015.",
            "Do not use System.get_env/1 in config files",
            base + phoenix["earlier"],
        ),
        " In September 2025 the project moved a port setting in generated applications to runtime "
        "configuration. The author cited the old change, again explaining what developers would "
        "learn from the template.",
        (
            "Phoenix, “Support PORT env var using runtime.exs,” September 23, 2025.",
            "Support PORT env var using runtime.exs",
            base + phoenix["later"],
        ),
        " The patches shared no file name. There were 4,798 mainline changes in between.",
    )


def sample(a):
    a.p(
        "We searched the messages of all 93,737 mainline changes dated 2021 through 2025 in "
        "the 78 project histories. A commit identifier or pull request number pointed to work "
        "at least a week old in 1,430 changes. We sampled 768 by hash and assessed one candidate "
        "per change. In 247 cases the number pointed to the wrong work, often a reference "
        "copied from another project. We set aside 87 explicit reversals and 50 other cases."
    )
    a.p(
        "Among 384 repairs, revisions and precedents, we could extract a reason or a testable "
        "goal from the earlier message alone in 223. In 42 the later message relied on that "
        "specific point and in eight it qualified it. The median separation across the 384 "
        "was 182 days. Django contributed 266 pairs, including 24 of the 50 specific links."
    )
    a.p(
        "We hid the later message and used the actual edit, as a reviewer could. The old code "
        "within ten lines of a production edit showed the earlier point in 14 of 50 cases. The "
        "first five messages from combining file history, line attribution and text search showed "
        "it in 28, including those 14. In another 11 we saw a clue. For Phoenix the source ranked "
        "191st. Of the 22 pairs without direct support, only four shared a production path. "
        "A pointer attached to the old lines has a limited opportunity to reach this new work."
    )


def broad(a):
    all_connections = data("lasting")["all"]["engineering"]["full"]
    g = data("statement-gaps")["all"]["all"]
    assert [all_connections[k] for k in ("n", "earlier", "claims", "directed")] == [
        986,
        847,
        626,
        197,
    ]
    assert [g[k] for k in ("first", "direct", "unresolved", "wider")] == [128, 137, 60, 40]
    a.head("An old answer can be hard to ask for", 2)
    a.p(
        "We completed the 662 remaining readings and added all 653 qualifying references in the available part of 2026. This gave 986 engineering connections in 45 projects. We kept one statement per earlier change and carried it across repeated uses. An explicit reason or checkable goal was available in 626 pairs. Later messages sustained the point in 160 and qualified it in 37. These 197 documented uses provide a test of what a reviewer could recover with the new patch. They omit decisions that nobody mentioned."
    )
    a.p(
        "The first five Git results included the source in 128 of 197. Reading nearby code and the other messages brought direct support to 137. Of the remaining 60, the first 20 combined results or the top five of each component found 40 more. Taking five messages per search word from the patch or the production query added 11. Attributing just the removed lines or their immediate neighbors added one. That left eight."
    )
    a.p(
        "These searches grew as we examined failures. Trying every word from the added and removed lines alone would put a median of 132 extra messages in front of a reader across the 986 cases. Once we knew the eight answers, one pair of phrases per case found all eight sources in the first three results. In the Phoenix case the useful terms were System.get_env and config. Only two of the eight patches contained both phrases we tried. There is a difference between preserving knowledge and making it easy to ask for."
    )
    a.head("Who could have anticipated the need?", 2)
    a.p(
        "We froze a rule before matching the 2026 references. It favored messages that explained a reason or constraint, multi-file edits and test changes, relative to recent work in the same project. It offered a record on 5,139 of 79,011 eligible changes since 2020. The choices covered 25 of the 247 later engineering references against 13.1 expected from uniform selection at the same volume per project. Only nine of 93 sources outside the first five Git results had been chosen. In the full replay, two of the nine came back at review. Both already had warnings. Missing checkouts counted as no return."
    )
    a.p(
        "In SQLGlot a reduced replay returned a pending record among 68 warnings. A search for INVISIBLE found the source first. The earlier author explained how database dialects differed but implemented one form of column visibility in a shared parser.",
        (
            "SQLGlot, pull request 4809, February 27, 2025.",
            "pull request 4809",
            "https://github.com/tobymao/sqlglot/pull/4809",
        ),
        " The later author cited it while adding a form restricted to MySQL.",
        (
            "SQLGlot, pull request 7510, April 17, 2026. The next change, 7513, corrected a test.",
            "pull request 7510",
            "https://github.com/tobymao/sqlglot/pull/7510",
        ),
        " Moving that entry to the shared parser changed ten parses in five other dialects. Both placements passed the corrected MySQL tests. A useful note would explain the scope. Copying the earlier location would give different behavior.",
    )
    a.p(
        "Upkeep also changes what comes back. In 383 file moves with a later edit, we picked a line without seeing that edit. We could run 349 pairs and confirm the same line at its destination in 249. Compared with leaving the record untouched, confirming yielded 30 fresh warnings, or 8.3 successful confirmations per new warning. It also removed 215 returns where the line survived. Choosing a line for its subsequent disappearance instead produced 214 fresh warnings for 217 confirmations. The second rate depends on hindsight. Neither measure tells us how many errors a warning would prevent."
    )


def asking(a):
    z = data("directed-results")["panels"]
    assert [z["all"][k] for k in ("n", "request", "verified")] == [76, 8, 52]
    a.head("Questions raised during the work", 2)
    a.p(
        "We also looked for developers who expressed uncertainty. We screened 33,434 messages from 2,902 assignments for English phrases and assessed 2,748 of them. We identified 198 requests about past decisions. Participants reported a reason, constraint or contract in 76. We fixed each claim and searched for evidence older than the question and the answer. A bounded search using the request and nearby text found direct support eight times. A separate investigation with knowledge of the answer verified 52, including 43 from Git alone. For 47 questions that suggested no answer the corresponding counts were four and 31."
    )
    a.p(
        "One Serverless contributor asked about the design of a custom logging resource.",
        (
            "Serverless, issue 6973, question about the role used for logging.",
            "issue 6973",
            rows("before-flow")[122]["question_url"],
        ),
        " The risk was that removing one deployment could break another in the same account and region. The explanation survived in an older discussion.",
        (
            "Serverless, pull request 6531, earlier discussion of the shared role.",
            "pull request 6531",
            "https://github.com/serverless/serverless/pull/6531",
        ),
        " Neither short search found the reason. A link to that discussion would give a reader the right names and the original argument. An informed investigation establishes that a source exists. It gives no estimate of the time a link would have saved.",
    )
    a.p(
        "A SymPy contributor reported missing the purpose of a conversion to an integer.",
        (
            "SymPy, issue 14027, report of an overlooked conversion.",
            "issue 14027",
            "https://github.com/sympy/sympy/issues/14027#issuecomment-361150193",
        ),
        " We removed just that conversion from the repaired path. The regression test passed with Python integers and failed with GMP integers. An earlier failure on the original version masked this distinction. A handoff naming the backend and test could convey what a future reader should check. How often such a record changes a repair must be measured separately.",
    )
