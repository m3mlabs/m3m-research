"""Can a delayed outcome guide one constrained capture or upkeep decision?"""

LABEL = "Appendix   /   Choosing what to keep"


def design(b):
    b.page("queue-decision", LABEL, "One reviewer and three release teams")
    b.lead(
        "A reviewer can check two rules for each customer. A writer in October must choose a folder, before knowing what will disappear. The question is which later releases change because of that choice."
    )
    b.grid(
        ["Team", "Decisions to implement", "When handoffs lapse"],
        [
            ["Acceptance", "Two acceptance rules", "Both still available"],
            ["Onboarding", "Two onboarding rules", "Both still available"],
            ["Handoffs", "Two handoff rules", "Only July in search"],
        ],
        [104, 183, 195],
        align="lll",
        dy=23,
        highlight=(2,),
    )
    b.caption(
        "Three branches of the same export.",
        "One decision changed in each folder and one was approved again. Each team implements just its own pair. The other four fields have already been assigned. Each branch has the current customer registry, schema and latest visible search hit per field.",
    )
    b.head("Make a decision before the loss")
    b.para(
        "The writer sees all six October decisions. With an empty store it can skip or submit a folder. With a July batch already on file it can leave it, retire it or replace it with a new pair. We randomized which folder supplied the earlier pair. A submission to a different folder also closes the old pair."
    )
    b.para(
        "The reviewer transcribes the current pair using the same template as the display study and verifies the links. A lookup is confined to the two requested lines. The writer controls what to submit. We supply the successful review, location and transmission. Each reader sees the same inputs under every choice that leaves its own lines unchanged."
    )
    b.head("Score what changes in December")
    b.para(
        "A customer earns one point if all three programs pass all 72 tests twice. We also count individual successes and flag any customer with a wrong but well-typed submission. The programs are on different branches. No program can compensate for a bug in another. No information passes between these readers."
    )
    b.note(
        "We used the 640 display histories and five of their measured reader responses per customer. We checked the request digests and added seven other programs for each. Reusing the exact same response under two policies cannot create a win or loss for that branch."
    )


def words(b):
    b.page("queue-instructions", LABEL, "Can a clearer policy guide the writer?")
    b.lead(
        "The customer registry calls onboarding the old desk. The policy warns of a desk handoff expiring. Three folders might sound equally important to a model even though only one risks losing evidence."
    )
    b.head("Two versions of the same instructions")
    b.para(
        "Every writer owns a handoff to later engineers and knows that a reviewer can maintain only one pair. Each has both the folder labels and the account identifiers. Part of the existing policy reads as follows."
    )
    b.note(
        "“A desk handoff can roll off under retention. Approved operational rules may be kept separately. Drafts and support tickets do not amend a signed decision.”"
    )
    b.para(
        "The clarified version adds one sentence. It specifies where loss can happen while leaving its probability unknown."
    )
    b.note(
        "“Of the three worklog folders, only handoffs has short retention, while acceptance and onboarding stay searchable.”"
    )
    b.head("Observe a choice without interpreting prose")
    b.para(
        "We normalized Qwen4’s next-token probabilities over the four or five numbered actions. We reversed the menu, renumbered the actions, and averaged probabilities for each action across both orders. The largest won, with ties resolved by the fixed menu before shuffling. We also kept both single-order choices."
    )
    b.para(
        "The study asks a writer to make a choice. It does not estimate how often a busy implementer volunteers to save anything. A high probability conditional on a digit can coincide with a low probability of returning any digit. We measured that mass separately and assigned 32 exact repeats."
    )
    b.head("Three questions after a loss")
    b.para(
        "Does the standard writer beat choosing a folder uniformly at random? Does naming the folder at risk beat the standard instructions? When the store starts with old rules, does giving the standard writer discretion beat simply replacing the pair in place? We compared these policies on the same customers before varying the frequency of loss."
    )
