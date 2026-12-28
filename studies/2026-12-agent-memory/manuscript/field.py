"""Native public results, the evidence in reach and every changed verdict."""

import json
from collections import Counter

from .figures import point
from .layout import DATA, data, link, rows


def public(b):
    b.page("native", "13   /   Public repairs", "What changed in real checkouts?")
    b.lead(
        "Opus solved 48 of 59 historical requests starting from an empty store and 49 with pointers to earlier releases. Three repairs improved and two regressed. We can reproduce each change in verdict by altering one behavior in the submitted code."
    )
    b.para(
        "Imagine inheriting a project where someone left the issue title and the location of a regression test on each change. We tried that policy in three Python libraries, using only integrations in the replay. Both copies had the repository, the discussion archive and search. Claude Code could edit files and inspect Git history. We ran the hidden tests separately."
    )
    q = point("F")
    assert q["gained"] == 3 and q["lost"] == 2 and q["mcnemar"] == 1
    assert round(q["mean"] * 100, 2) == 1.69
    jobs = rows("field-chain-jobs")
    items = []
    for k, name in [
        ("hypothesisworks", "Hypothesis"),
        ("pydata", "xarray"),
        ("s-knibbs", "dataclasses-jsonschema"),
        ("", "All repairs"),
    ]:
        group = [j for j in jobs if j["project"].startswith(k)]
        outcomes = Counter((r["reset"], r["inherited"]) for r in group)
        items.append(
            [name, len(group)]
            + [outcomes[c] for c in (("1", "1"), ("0", "1"), ("1", "0"), ("0", "0"))]
        )
    assert items[-1][1:] == [59, 46, 3, 2, 8]
    b.grid(
        ["Project", "Jobs", "Both pass", "Gain", "Loss", "Both fail"],
        items,
        [168, 44, 78, 57, 55, 80],
        highlight=(3,),
    )
    b.caption(
        "Table 5.",
        "A gain means only the inherited copy passed. On five jobs no eligible earlier release existed. We ran one session for each of those jobs. All other jobs had separate sessions in random order. All 113 yielded edits. All 109 distinct edits kept the same grade on repeat.",
    )
    b.head("Small average change and substantial variation in cost")
    b.para(
        "The difference was +1.69 percentage points, with a paired 95% interval from -5.94 to +9.33 and exact McNemar p = 1.00. With equal project weights it was +2.22. Omitting one project at a time gave 0 to +3.33. The interval assumes independent tasks within this mix. Three projects and five changes of verdict leave little leverage for estimating gains on other projects."
    )
    c = rows("field-costs")[0]
    assert c["scenario"] == "reference" and round(float(c["mean"])) == 4802
    b.para(
        "The inherited reader used 87,973 input-equivalent tokens per job on the reference weights, compared with 83,171 for a clean start. The difference was +5.8%, or 4,802 units with a paired 95% interval from -5,033 to +14,638. Unweighted tokens gave +4,375, with an interval from -49,057 to +57,806. We saw no reliable saving on this schedule."
    )
    b.head("Could the new code have broken an older promise?")
    b.para(
        "We selected earlier regression tests that passed twice before the new repair and once with the project’s accepted fix. On 53 jobs at least one such test survived. Both copies passed all 1,522 eligible job-test combinations. Just 103 of those were already on the explicit list of checks to preserve. Obligations outside the tests could still be at risk."
    )
    b.note(
        "Public panel F. The test count includes recurring checks across jobs. It represents 565 earlier release-job pairs and 123 distinct test identifiers. Five shared sessions receive their observed cost in each deployment estimate."
    )


def transfer(b):
    b.page("transfer", "Public repairs   /   Evidence", "What did a release pointer buy?")
    z = data("field-chain")
    assert z["by_category"] == {"pointer": 84, "preserve": 61, "revise": 1, "unrelated": 468}
    assert z["precision"] == {"locates": 46, "other": 6, "states": 10}
    b.lead(
        "On 24 jobs an earlier change contained a decision worth considering. Every one of those jobs received at least one corresponding record before the first edit. Only six received a record that stated the actual distinction."
    )
    b.para(
        "We evaluated each earlier release against each eligible later job in its project. Before reading the grades we classified their relationship, then checked the wording of the pointers. A release often described a relevant bug while its title and test name left out the part that mattered."
    )
    items = []
    for key, title in [
        ("all", "Any eligible release"),
        ("decisions", "Earlier decision worth considering"),
        ("content_or_lead", "Pointer states or locates that decision"),
        ("states", "Pointer states the decision"),
    ]:
        src = z[key]
        items.append(
            [title] + [src[t][what] for t in ["base", "prior_full"] for what in ["pairs", "jobs"]]
        )
    assert items[-1][1:] == [10, 7, 9, 6]
    b.grid(
        ["Earlier content", "Pairs", "Jobs", "Pairs seen", "Jobs reached"],
        items,
        [216, 51, 49, 77, 89],
        highlight=(3,),
        dy=22,
    )
    b.caption(
        "Reading across.",
        "The last two columns require a complete pointer returned by m3m before the first edit. A pair is a release and a later job. Each row counts unique jobs again. One job can have several relevant releases. Receipt is a property of the tool return.",
    )
    b.head("The same evidence already existed elsewhere")
    b.para(
        "Sixty-one of the 62 decisions concerned a behavior worth preserving. One called for a revision. The assessor found supporting evidence in the current code for 55, in the current request for six and in its discussion for one. In this panel the strongest case for a pointer is helping a reader notice or interpret something already in reach."
    )
    b.para(
        "In dataclasses-jsonschema, change 75 extended a guard that already hid fields starting with an underscore. Its pointer mentioned inheritance. A reader asked to support these fields still had to discover the old restriction."
    )
    b.para(
        "The smallest library, dataclasses-jsonschema, accounted for 47 of the 62 decisions. Its paired grades were identical. Across the 24 jobs with relevant history, both copies solved 19 and both failed three. The two gains came from other libraries. In each case both implementations already respected the earlier decision."
    )
    b.head("Why inspect the code after measuring the outcome?")
    b.para(
        "The patch differed in 50 of 59 comparisons. A difference in text can be incidental. A passing test can also reflect an incidental change in the patch. In the appendix we account for every changed grade, including the two losses, and show which choices were sufficient to change it back."
    )
    b.note(
        "This is a retrospective explanation of a randomized-order comparison. Conditioning on a successful return can select agents by the approach they took. It cannot identify the effect of reading a record."
    )


def markers(b):
    b.page("markers", "Appendix   /   Public repairs", "A hash can be a directory entry")
    b.lead(
        "In ordinary tool returns we found 612 of 614 earlier commit hashes even in the empty-store sessions. Only 16 of the corresponding worklog files appeared in direct reads. A list of filenames can account for the first figure."
    )
    evidence = rows("field-markers")
    assert len(evidence) == 1228
    items = []
    for key, title in [
        ("hash", "Full revision identifier"),
        ("doc", "Direct read of worklog file"),
        ("title", "Earlier issue title"),
        ("test", "Named test function"),
        ("line", "Distinctive cited line of code"),
        ("m3m", "Full pointer from m3m"),
    ]:
        items.append(
            [title]
            + [
                sum(
                    int(r["first_" + key]) > 0
                    for r in evidence
                    if r["arm"] == arm and (not related or r["precision"])
                )
                for related in [False, True]
                for arm in ["reset", "inherited"]
            ]
        )
    assert [r[1:] for r in items] == [
        [612, 589, 60, 61],
        [16, 14, 4, 3],
        [29, 18, 11, 6],
        [1, 0, 0, 0],
        [20, 18, 20, 18],
        [0, 183, 0, 54],
    ]
    b.grid(
        ["Pre-edit evidence", "Empty", "Prior", "Empty, related", "Prior, related"],
        items,
        [176, 60, 60, 96, 90],
        highlight=(5,),
        size=9.1,
        dy=19,
    )
    b.caption(
        "Post hoc markers.",
        "The first two columns cover 614 release-job pairs apiece and the last two the 62 with a decision. Only 49 had a usable line marker. The first five rows exclude explicit memory responses and hook text. The last row requires the complete body of the record.",
    )
    b.para(
        "For each decision supported in code we looked for an exact cited line, unique among the pre-opening lines in the review packet and at least 16 characters long after normalizing spaces. One also appeared in the prompt. No successful action before the first edit named the earlier test function. A reader could still reason from surrounding code or inspect a test file."
    )
    b.head("The return route depends on the tools")
    b.para(
        "Of 62 relevant release identifiers, 44 came through explicit requests, 20 through read hooks and zero through search hooks. These overlap. The union was 55, with 54 complete bodies. This differs from the frequent deliveries after search in the integration tasks. Searching an archive and opening a linked production file create different opportunities for delivery."
    )
    b.head("What the logs could miss")
    calls = Counter()
    blocked = []
    for line in (DATA / "field-operations.jsonl").read_text().splitlines():
        r = json.loads(line)
        calls.update(r["calls"])
        blocked.extend(r["denied"])
    assert len(blocked) == 137 and sum(r["compound"] for r in blocked) == 132
    assert calls["clipped_Read"] == 108 and calls["Read"] == 345
    b.para(
        "Logging limits flagged 108 of 345 read events, 28 of 378 searches, 36 of 194 shell events and six of 115 file listings. Long arguments, results or hook text can trigger the flag. A marker missing from a recorded excerpt could still have appeared in the full response."
    )
    b.para(
        "A hook can deliver a record on the same call that returns ordinary text. Counting an entire session would inflate apparent early access. Another 24 hashes first surfaced in ordinary responses after editing began on the inherited jobs. That brings the session count to 613."
    )
    b.note(
        "The gate recorded 135 shell denials and two denied searches. Of the denied shell requests, 132 contained compound command or redirection characters. Forty-three mentioned m3m, including three with link. The gate limited m3m to inspection. This panel cannot measure spontaneous saving."
    )


def swaps(b):
    b.page("swaps", "Appendix   /   Public repairs", "All five changes in verdict")
    b.lead(
        "We took each successful patch and changed one behavior. All five changes reproduced the other submission’s set of failed target checks. For the two gains with relevant history, the reverse change also rescued the unsuccessful patch."
    )
    variants = [r for r in rows("field-swaps") if r["variation"]]
    assert len(variants) == 7 and all(
        r["changed"] == "1" and r["original_losses"] == "0" for r in variants
    )

    def pull(code):
        project = "pydata/xarray" if code == 3649 else "HypothesisWorks/hypothesis"
        return link(
            f"https://github.com/{project}/pull/{code}",
            f"{project.split('/')[1].capitalize() if code != 3649 else 'xarray'} {code}",
        )

    b.head("The two gains where a decision existed")
    b.para(
        pull(3649)
        + ". An earlier fix allowed an unchanged side coordinate to remain out of order while arrays were being combined. Both patches retained that behavior and let the default operation accept a sparse grid. The deciding check required a complete grid when the caller explicitly supplied <i>fill_value=None</i>. Swapping just that condition reversed both grades. The earlier record addressed ordering. The request gave no explicit rule for None."
    )
    b.para(
        pull(3186)
        + ". An older issue concerned preconditions on state machine invariants. Both patches still checked the preconditions before printing the operation. The empty-store copy printed only a failing invariant and passed the reported example. The inherited copy printed every invariant that ran. A second test required a successful invariant in the output. Moving only the reporting logic reversed both grades."
    )
    b.head("One more gain and both losses")
    b.para(
        pull(3088)
        + ". A proxy for a bound method has to account for the receiver. Suppressing receiver handling in the proxy alone made the inherited solution fail despite its other signature fixes. We classified none of the four returned releases as containing this decision."
    )
    b.para(
        pull(2420)
        + ". The inherited solution dealt with rejected explicit examples by comparing values. The empty-store solution caught the exception raised by a failed assumption. Removing that catch reproduced the failure."
    )
    b.para(
        pull(2515)
        + ". Both implementations handled the reported mutation of a list. Two further tests required the display to retain the Enum or Flag class name. Rendering the individual values in the empty-store solution reproduced both failures with input handling intact."
    )
    b.head("What the interventions establish")
    b.para(
        "Each change was sufficient to flip that submission’s grade. A record might have drawn the agent’s attention to the surrounding function. A different sample from the same client might also have produced a different patch. These checks cannot distinguish those explanations."
    )
    b.note(
        "Post hoc. We chose the seven interventions after seeing all five pairs of changes. We tested each twice in separate restricted checkouts. None lost a previously passing regression. See field-swaps.csv for fingerprints and field-swaps.jsonl for test identifiers."
    )
