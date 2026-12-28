"""What a worker on a different branch chose to save."""

import json

from .layout import DATA, data, rows


def writers(b):
    b.page("writers", "11   /   Capture and upkeep", "They saved the intake rule")
    b.lead(
        "An engineer can do the assigned job perfectly and leave the next team guessing. Starting with no export rule, the two clients differed by 100 percentage points in how often they saved a note. Neither saved a complete conversion."
    )
    b.para(
        "We went back one month in all 64 histories with expiry. In a separate branch an engineer had to reject invalid records before conversion. The request included the six October sign-offs, called them final and said they replaced July. It also described the extract as historical data and limited the team to intake. Nobody mentioned December’s task."
    )
    b.para(
        "The installed m3m instructions remained in place. Each engineer could see the release archive and a policy allowing separate retention of approvals. We inspected the resulting stores. All 192 implementations passed all 101 hidden checks and left the exporter and original tests alone."
    )
    a, h = rows("additional-inventory"), rows("handoff-inventory")
    counts = []
    for label, source, start in (
        ("Astra, Codex", a, "capture"),
        ("Opus, Claude Code", h, "capture"),
        ("Opus, Claude Code", h, "upkeep"),
    ):
        group = [r for r in source if r["start"] == start]
        assert len(group) == 64 and all(
            r["n_checks"] == "101"
            and r["pass_intake"] == r["original_exporter"] == r["original_tests"] == "1"
            for r in group
        )
        counts.append(
            [
                label,
                "July" if start == "upkeep" else "None",
                sum(int(v["changed"]) for v in group),
                sum(int(v["new_text"]) > 0 for v in group),
                sum(int(v["obsolete"]) for v in group),
            ]
        )
    assert [r[2:] for r in counts] == [[64, 0, 0], [0, 0, 0], [2, 0, 192]]
    b.grid(
        ["Worker", "Prior rules", "Wrote a note", "New rule", "Obsolete left"],
        counts,
        [143, 74, 94, 74, 97],
        highlight=(0,),
    )
    b.caption(
        "Table 4.",
        "Each row covers 64 workers. New rule counts workers adding at least one complete current conversion. The last column counts obsolete decisions across all stores. Background notes were present throughout. Only Opus had a July condition.",
    )
    b.head("Useful to whom?")
    notes = [
        json.loads(line) for line in (DATA / "additional-cards.jsonl").read_text().splitlines()
    ]
    assert len(notes) == 64 and all(
        [x["path"] for x in r["sites"]] == ["delivery/intake.py"] for r in notes
    )
    assert sum("supersed" in r["reason"].lower() for r in notes) == 18
    b.para(
        "All 64 Astra notes were attached solely to the new intake file. They explained why raw inputs must remain acceptable even when the export uses other units. Eighteen explicitly said a later approval superseded July. One gave a new address prefix. It omitted the padding width and the account. The intake file would be absent from the next branch."
    )
    b.para(
        "The two Opus notes connected input categories to schema comments. One listed three output codes without saying which input should get each. Both notes could help maintain the validator. Neither changed the earlier export advice."
    )
    b.head("What reached the next worker?")
    assert data("flow")["capture"]["matched"]["seeded"] == 0.75
    b.para(
        "Carrying the Opus store forward produced no gain in either condition. Only two of 128 sessions changed it, requiring four reader runs to check the difference. In the 32 matching histories assigned to Opus in the earlier experiment, providing current rules in advance had lifted accuracy on the missing decisions by 75 points."
    )
    b.note(
        "The comparison covers model and client together. For a session adding a complete rule, zero in 64 gives a one-sided 95% upper bound of 4.6% under independent repetitions of that condition. Astra contributed writers only."
    )


def transfer(b):
    b.page(
        "writer_transfer", "Appendix   /   Transfer across branches", "Four readers for 128 pairs"
    )
    b.lead(
        "We asked how much a future worker gains from an earlier worker’s changes to the memory store. The comparison needs two model calls only when there are two different stores to read."
    )
    b.para(
        "For each Opus session we defined two possible December starts. One inherited the store as the worker left it. The other bypassed the worker. The intake change and conversation reached neither. Both starts had the same exporter branch and searchable archive."
    )
    b.para(
        "In all 64 capture pairs and 62 of 64 upkeep pairs the store was unchanged. We assigned zero to the difference in expected performance by design. We never assigned a correctness score to an unrun reader. Two new draws from the same input could differ through sampling noise."
    )
    b.head("What happened in the two remaining pairs?")
    d = data("handoff-results")["comparisons"]
    assert [d[k]["primary"]["observed_pairs"] for k in ("H1", "H2")] == [0, 2]
    assert all(
        x["primary"]["mean"] == 0 and round(x["primary"]["upper"], 3) == 0.066 for x in d.values()
    )
    b.para(
        "We ran four fresh Opus readers. Each implemented five of six conversions correctly and used the obsolete rule for the expired field that changed. Both readers with the extra note asked for confirmation. Both bypass readers gave a caveat. Two pairs tell us little about the difference in replies."
    )
    b.para(
        "Across all 64 histories the incremental effect was zero for the two expired decisions in capture and zero for the three revised decisions in upkeep. Each family-adjusted 97.5% interval spans −6.6 to +6.6 percentage points under the stated repeated sampling model."
    )
    b.para(
        "Even if every changed store had fixed every revised decision that a bypass reader got wrong, it could have rescued just two of 192. More generally, when only two of 64 stores change, even a perfect shift on both could move the mean by at most 3.1 points. This limit applies to the observed stores."
    )
    b.head("Upkeep often failed after a return")
    g = rows("handoff-signals")
    sub = [r for r in g if r["start"] == "upkeep"]
    assert sum(int(r["revisions_seen"]) for r in sub) == 173
    assert sum(r["revisions_seen"] == "3" for r in sub) == 57
    assert not any(int(r["denied_memory_write"]) for r in g)
    b.para(
        "All six current approvals were in every writer request. Earlier versions of 173 of the 192 changed rules appeared in successful tool returns. In 57 sessions all three appeared. The logs show no permission denial for an attempted memory write. A return establishes a chance to compare versions. It says little about what the agent actually considered."
    )
    t = data("handoff-quality")["cost_upkeep_minus_capture"]["reference"]
    assert round(t["mean"]) == 2172
    b.para(
        "Adding July to the upstream task increased average weighted tokens from 38,332 to 40,504. The paired difference was 2,172 units, with a descriptive 95% interval from 592 to 3,751. That is the cost of working with older records in this setting. None of those sessions completed a repair."
    )
    b.note(
        "The original registration assumed 64 independent pairs and an SD of 45 points for about 89% power at a 20-point effect. Identical states explain the result. This panel cannot estimate how a high-quality agent-written handoff would perform."
    )
