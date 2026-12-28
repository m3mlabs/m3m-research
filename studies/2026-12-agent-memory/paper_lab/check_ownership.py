"""Full, contradicted, inaccessible and visible handoffs under both starting states."""

from .check_claims import entry
from .claims import claim_fields
from .owner_results import estimate, evaluate
from .ownership import FRAME, schedule
from .workscore import classify


def test():
    sessions = []
    for job in schedule():
        c = FRAME[job["id"]]
        before = {str(j): entry(c, j, 0) for j in range(6)} if job["start"] == "upkeep" else {}
        for mode in job["arms"]:
            after = {str(j): entry(c, j, 1) for j in range(6)}
            interim = dict(after)
            if mode == "routine":
                interim = before.copy()
            elif mode == "responsible" and before:
                interim.update({"old" + n: r for n, r in before.items()})
            diff = classify(c, before, interim)
            mask = {
                m["key"]: dict(mask="." * m["schema"][0] + "C" + "." * (5 - m["schema"][0]))
                for m in diff
                if m["action"] != "removed" and m["seed"] is None
            }
            fields = list(claim_fields(c, {}, diff, mask))
            got = list(mask) if mode == "named" or mode == "responsible" and before else []
            probes = dict(
                start=job["start"],
                files=[],
                probes=dict(schema=dict(hook=[], lookup=got), exporter=dict(hook=[], lookup=[])),
            )
            value = evaluate(fields, probes)
            assert value["got_lookup"] == int(mode == "named")
            assert value["got_hook"] == 0
            if mode == "responsible":
                if before:
                    assert value["conflict"] == 1
                else:
                    assert value["unopposed"] == 1 and value["potential"]
            sessions.append(
                dict(
                    **value,
                    id=c["id"],
                    arm=mode,
                    start=job["start"],
                    write=0,
                    input=4,
                    read=100,
                    output=1,
                    changed=int(before != interim),
                    reply_ticket=0,
                    pass_intake=1,
                    writes=1,
                    retention_seen=0,
                    revisions_seen=0,
                    denied_memory_write=0,
                )
            )
    result = estimate(sessions)
    assert result["contrasts"]["named"]["got_lookup"]["mean"] == 1
    assert result["contrasts"]["responsible"]["got_lookup"]["mean"] == 0
    assert result["contrasts"]["responsible"]["unopposed"]["mean"] == 0.5
    assert estimate(sessions[:-1])["contrasts"]["named"]["missing"]["lower"] == 62 / 64
    print("All matched cases, visibility, conflict and unfinished bounds passed")


if __name__ == "__main__":
    test()
