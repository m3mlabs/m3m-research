"""Describe the different counterfactuals behind a succession of assignments."""


def scope(b):
    b.page("state", "02   /   Study design", "What crosses a session boundary?")
    b.lead(
        "A project can inherit good advice and broken code together. We control which parts of an earlier worker’s output a later worker sees."
    )
    b.para(
        "Li and colleagues [35] distinguish who supplies the next starting state and whether earlier obligations are enforced again. In ChainSWE [36], 304 issues drawn from 54 Python projects form sequences of dependent fixes. An implementation can change what the next issue requires."
    )
    b.head("What each comparison can measure")
    b.grid(
        ["Comparison", "Where code comes from", "What else can travel", "What is checked"],
        [
            ["Retention", "Common release branch", "Assigned approvals", "Latest contract"],
            ["Unprompted", "Common release branch", "Actual store edits", "Opus changes only"],
            ["Assigned", "Common release branch", "One store per reader", "Each full release"],
            [
                "Shared files",
                "Common release branch",
                "Files with or without store",
                "Each full release",
            ],
            [
                "Public repairs",
                "Historical checkout",
                "Pointers or discussions",
                "Accepted fix tests",
            ],
            [
                "At integration",
                "Historical checkout",
                "Notes on earlier work",
                "Delivery of a rule",
            ],
            [
                "After a repair",
                "Submitted patch",
                "An earlier behavior check",
                "Does it still pass?",
            ],
            [
                "Across commits",
                "Merged project history",
                "Checks and warnings",
                "Loss and recovery",
            ],
        ],
        [94, 133, 142, 113],
        dy=21,
        size=8.9,
        align="llll",
        highlight=(2, 3),
    )
    b.caption(
        "One boundary at a time.",
        "A worker starts a fresh session. A supplied approval is under experimental control. An actual store includes everything that worker retained, including omissions, superseded records and links that no longer resolve.",
    )
    b.head("When only the record travels")
    b.para(
        "We grade the intake validator and the exporter on separate branches. The exporter team never sees the validator or the first conversation. In the shared-files comparison, both readers can search the handoff files from the same worker."
    )
    b.para(
        "If the inputs are identical, we expect no difference. We saved calls on that basis in the unprompted comparison. For the assigned handoff we wanted absolute rates and costs. We ran both readers even with identical records."
    )
    b.head("When earlier behavior is tested again")
    b.para(
        "We ran older checks both on participant edits and on the actual intervening project revisions. The distinction matters. A maintainer can change a rule that a participant never touched."
    )
    b.note(
        "No series lets one model’s successive patches accumulate across an entire project. That would test the joint path of the code, the records and the agent’s own mistakes."
    )
