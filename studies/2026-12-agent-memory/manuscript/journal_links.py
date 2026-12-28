"""Relate results in different studies without treating their jobs as independent."""


def additional(a):
    a.head("Could a worker check the choice locally?", 2)
    a.p(
        "We took the exact test files used by the grader but ran their contents from before the repair. These were available to an engineer with a checkout. Of the 18 verdict changes between handoff and base, 12 passed the earlier checks in both versions. Three reproduced a failure only on the losing edit. In the other three, the required file was missing, both failed, or only the later winner failed. Testing the current code can expose a regression without settling how a new case should behave."
    )
    a.head("What the handoff adds to search", 2)
    a.p(
        "A suggestion can omit the detail that a test checks. We revisited the 24 choices with the exact behavior in view. Two requests specified it, as did 19 discussions and 16 handoffs. This time the assessor knew the localized results. For each choice we removed the current discussion and the handoff, then used the request to search the checkout, earlier discussions, commit messages and past additions. We also searched with the answer and test program in the query."
    )
    a.p(
        "We examined the top two results per query and collection. For 14 choices a handoff explicitly supplied an answer absent from both the request and these results. The current discussion supplied every one. The other sources often supplied a clue. Even when we put 18 known supporting comments back into the earlier discussions, only ten made the top two under the request query. Failure to find a statement in a short list cannot establish its absence."
    )


def beyond(a):
    a.head("When the next task comes along")
    a.p(
        "All 24 choice programs passed when the corresponding historical fix landed. We followed them for a median of 919 days across 121 later assignments. The programs still passed at the opening of 404 of 440 decision and assignment pairs. On those 404, we tested later edits from the first five repair experiments. An edit that passed its own job retained the earlier behavior on all 1,238 applicable checks. Only 64 involved a change on an executed line. The counts include multiple checks per edit and repeated uses of the same decisions."
    )
    a.p(
        "Could a loss have escaped? On copies of later maintainer repairs we could cleanly undo the older production change in 216 pairs. That broke the older check 211 times. Of those, 200 still passed the later grader, including 174 in SymPy. Running an existing regression test from the earlier change detected all 211 losses. We knew exactly which test to run. This gives a reason to preserve a link to a test even when its text remains available. The reversals were deliberate and measure no natural rate of forgetting."
    )
    a.p(
        "We also checked the intervals between assignments. Across 22,213 transitions for the 24 decisions, on 7,199 distinct revisions, eight programs stopped passing. With fixed registrations, m3m raised 978 reviews and a watch on the original production files raised 1,162. Both flagged the same four interruptions. All four involved changes to how we tested the behavior. Neither method caught one temporary import problem affecting three programs, or a health check that interrupted a fourth."
    )
    a.p(
        "The last case illustrates why the link matters. A year before the interruption, Hypothesis had already exempted its own test from two health checks.",
        (
            "Hypothesis, exemptions on the self-reference regression test, pull request 3769, October 15, 2023.",
            "exemptions on the self-reference regression test",
            "https://github.com/HypothesisWorks/hypothesis/pull/3769",
        ),
        " Applying just those exemptions retrospectively let the program pass all 79 affected revisions. The original program stopped because too many examples were filtered. A self-contained copy of the rule could have carried the original test settings for years.",
    )
    a.head("Finding the test without knowing its name", 2)
    a.p(
        "We combined each deliberate rollback with its repair into a single patch. For each of the 200 losses that escaped the later grader, both m3m review and Git attribution of all replaced or deleted lines found the older revision. Limiting Git to the top five by line count found 199. Tests changed by a candidate revision provide leads. The median number of candidate functions was six with Git and one with m3m."
    )
    a.p(
        "After seeing those lists, we limited Git to the same catalog of original decisions available to m3m. Its median fell to one with no loss of coverage. On the 370 distinct passing agent edits, restricting Git to this catalog reduced 29,848 candidate functions to 19. The m3m list contained 86. A team that already knows which past changes deserve attention can use that information to narrow search."
    )
    a.p(
        "This result depends on the intervention. None of the 140 pairs with an existing drift warning reached the reversal comparison. The old check already failed in 36 and the patch conflicted in 104. We are measuring the ability to find a test for a clean rollback. Whether a later change relies on the same decision in a different module is harder to judge."
    )
