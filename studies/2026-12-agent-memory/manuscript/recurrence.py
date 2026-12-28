"""Compare outcomes within the histories reused for the comments experiment."""

from .layout import data, rows


def returns(b):
    b.page("returning", "Appendix   /   Repeated histories", "A stable average can hide reversals")
    b.lead(
        "Opus completed 24 of 32 jobs with current notes in the original study and 25 with the same notes in the comments study. Only 18 jobs passed both times."
    )
    tab = data("recurrence")
    details = rows("recurrence")
    assert len(details) == 64
    b.para(
        "For this retrospective check we aligned the two linked copies of each history with expired approvals. They shared a prompt, initial search results, rule text and m3m software. The later copy added an empty July review commit and had different Git identifiers. The runs occurred at different times. We count each history once."
    )
    where = []
    for label, key in [("Opus to Opus", "opus"), ("Astra to Opus", "astra")]:
        r = tab[key]
        where.append([label] + [r[k] for k in ("both", "a_only", "c_only", "neither", "aligned")])
    assert [r[1:] for r in where] == [[18, 6, 7, 1, 12], [22, 9, 1, 0, 7]]
    b.grid(
        ["Earlier to later", "Both", "Earlier only", "Later only", "Neither", "Aligned"],
        where,
        [130, 51, 84, 83, 65, 69],
        highlight=(0,),
    )
    b.caption(
        "Jobs passing all checks.",
        "Aligned counts reversals in which the successful session received both missing rules and the unsuccessful one received neither before editing or stopping. We used complete explanations for both runs. A clipped duplicate in r087 had two complete earlier returns.",
    )
    assert (tab["opus"]["a_delivered"], tab["opus"]["c_delivered"]) == (24, 26)
    assert [
        r["id"]
        for r in details
        if r["client"] == "opus" and r["outcome"].endswith("only") and r["aligned"] == "0"
    ] == ["r186"]
    b.para(
        "Both rules reached Opus on 24 first attempts and 26 later attempts. Delivery tracked 12 of 13 reversals. In the exception, Cedar (r186), both workers asked for verification. One implemented the proposed meter rules pending review. The other raised an exception for each unresolved field. The other 32 histories changed client and model too."
    )
    assert [v["current_expired"] for v in tab["cycles"]] == [13, 14, 14, 14]
    assert all(
        v["current_kept"] == v["archive_kept"] == 32 and not v["archive_expired"]
        for v in tab["cycles"]
    )
    b.head("Was the benefit confined to one part of collection?")
    b.para(
        "The original schedule had four cycles, each spanning all eight domains and both clients. With both approvals missing, the current copy passed 13, 14, 14 and 14 of 16 jobs. The archive alone passed none. With all approvals present, both passed 32 of 32 every cycle."
    )
    order = tab["order"]
    assert [order[k][pos] for k in ("a", "c", "named") for pos in ("earlier", "later")] == [
        [25, 33],
        [30, 31],
        [29, 37],
        [19, 27],
        [22, 30],
        [26, 34],
    ]
    b.para(
        "When the current copy ran before its archive comparison, 25 of 33 passed, versus 30 of 31 when it ran later. That pattern varied. The linked copy passed 29 of 37 before comments and 19 of 27 after. The named handoff passed 22 of 30 before its routine counterpart and 26 of 34 after."
    )
    b.note(
        "This is a descriptive check of order and stability. Retrieval is an agent action. A worker’s choice of tools could affect both receipt and correctness. No run isolated the effect of delivery or of call order."
    )
