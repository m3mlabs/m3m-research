"""Rebuild all prompts from receipts, then recover the unmodified converter outcomes."""

import argparse
import re
from collections import Counter

from quiet_frame import ARMS, PREVIOUS, REPEATS, SIZE, allocation, choose, display, register
from ratify_frame import TERMS, signature
from receipt_frame import EMPTY, HEADING, ORDERS, WORK, N, message, population
from receipts import assess
from receipts import preflight as original
from rewire import regrade
from ticket_paths import emit_table
from verify import records, rows


def expected(d, q):
    name = q["arm"]
    order = q["original"]
    if name in REPEATS:
        return message(d, name.split("_")[1], order)
    if name.startswith("other_"):
        other = ORDERS[1 - ORDERS.index(order)]
        task = message(d, name.split("_")[1], order)
        head, body = task[1]["content"].split("\n\n" + (WORK if order == ORDERS[0] else HEADING))
        if order == ORDERS[0]:
            work, lookup = body.split("\n\n" + HEADING)
        else:
            lookup, work = body.split("\n\n" + WORK)
        pieces = [WORK + work, HEADING + lookup]
        task[1]["content"] = "\n\n".join([head, *pieces[:: 1 if other == ORDERS[0] else -1]])
        assert q["display"] == other
        return task
    if name == "filter_copy":
        task = message(d, "copy", order)
        parts = task[1]["content"].split(WORK + "\n")
        tail = parts[1].split("\n\n" + HEADING)
        tail[0] = "\n".join(sorted(x.strip() for x in d["retained"]))
        parts[1] = ("\n\n" + HEADING).join(tail)
        task[1]["content"] = (WORK + "\n").join(parts)
        return task
    if name.startswith("index_"):
        task = message(d, name.split("_")[1], order)
        entries = []
        for key, now, old in zip(d["keys"], d["expired"], d["july"]):
            (a, t), (b, u) = [
                (x.split(" | ")[0].split()[-1], x.split(" | ")[1]) for x in (now, old)
            ]
            assert t > u
            entries.append(f"{key} — latest {a} ({t}), earlier {b} ({u})")
        target = WORK if order == ORDERS[0] else HEADING
        task[1]["content"] = task[1]["content"].replace(
            target, "\n".join(entries) + "\n\n" + target
        )
        return task
    task = message(d, "focus" if name == "plain_focus" else "archive", order)
    body = task[1]["content"].replace("\n\n" + HEADING + EMPTY, "")
    if name != "quiet":
        body = body.replace("\n\n" + TERMS, "")
        assert "m3m" not in body.lower()
    assert EMPTY not in body and HEADING not in body
    task[1]["content"] = body
    return task


def preflight():
    old, tests = original()
    before = {(s["id"], s["arm"]): s for s in old}
    docs = {d["id"]: d for d in records("receipts-packets")}
    sessions = rows("receipts-sessions")
    assert len(sessions) == len(before)
    for s in sessions:
        q = before[s["id"], s["arm"]]
        assert s["request_hash"] == q["request_hash"] and int(s["input"]) == q["tokens"]
        assert q["display"] == s["display"] == PREVIOUS[s["id"]]
    plan = records("quiet-plan")
    assert (
        len(plan)
        == len({q["prompt"] for q in plan})
        == len({q["request_hash"] for q in plan})
        == SIZE
    )
    assert len({s["request_hash"] for s in old + plan}) == len(old) + SIZE - 64
    assert len({s["prompt"] for s in old + plan}) == len(old) + SIZE - 64
    for q, r in zip(plan, allocation()):
        assert all(q[k] == v for k, v in r.items())
        name = r["arm"]
        d = docs[r["id"]]
        msgs = display(d, r)
        assert expected(d, r) == msgs and q["request_hash"] == signature(msgs)
        assert 0 < q["tokens"] <= 6144 and re.fullmatch("[a-f0-9]{64}", q["prompt"])
        if name in REPEATS:
            ref = before[q["id"], name.split("_")[1]]
            for k in ("request_hash", "prompt", "tokens", "display", "seed"):
                assert ref[k] == q[k]
    counts = Counter((q["domain"], q["original"], q["arm"]) for q in plan)
    assert len(counts) == 16 * (len(ARMS) + len(REPEATS))
    assert all(v == (2 if k in REPEATS else 40) for (_, _, k), v in counts.items())
    assert len({q["id"] for q in plan}) == len(population()) == N
    assert choose() == {q["id"] for q in plan if q["arm"] in REPEATS}
    d = docs["h000"]
    body = message(d, "preserve", ORDERS[0])[1]["content"]
    for altered in (
        body + body,
        body.replace(d["account"][2], "SA-0"),
        body.replace(" signed off ", " proposed "),
    ):
        try:
            register(d, altered)
        except AssertionError:
            continue
        raise AssertionError("Accepted an ambiguous or unmatched decision")
    return plan, tests


def score(r, q, t):
    s = assess(r, q, t)
    obs = r["observations"] if s["form"] else []
    wire = regrade("quiet", s, t["inputs"], t["original"], obs)
    return dict(s, original=q["original"], either=wire["either"], block=wire["includes_block"])


def run(a):
    queue, tests = preflight()
    print("Verified", SIZE, "calls, including", len(choose()) * 2, "fixed repeats.")
    if a.inputs:
        return
    first = records("quiet-evidence-1")
    second = records("quiet-evidence-2")
    assert len(first) <= SIZE // 2 and len(second) <= SIZE // 2
    assert not second or len(first) == SIZE // 2
    answers = first + second
    assert len({r["receipt"] for r in answers}) == len(answers)
    assert not {r["receipt"] for r in answers} & {r["receipt"] for r in rows("receipts-sessions")}
    sessions = [score(r, q, tests[q["id"]]) for r, q in zip(answers, queue)]
    if sessions:
        emit_table("quiet-sessions", sessions, a.write)
    print("Scored", len(sessions), "realized calls.")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inputs", action="store_true")
    p.add_argument("--write", action="store_true")
    run(p.parse_args())
