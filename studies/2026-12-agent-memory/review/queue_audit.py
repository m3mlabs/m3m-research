"""Check handoff choices, recorded likelihoods and program evidence without model code."""

import argparse
import math
import re
from collections import Counter
from datetime import datetime, timezone

import receipts
from local_window import lock, matched, original_count
from queue_frame import (
    DOMAINS,
    FOLDERS,
    HA,
    OPTIONS,
    REUSE,
    N,
    plans,
    reader,
    validate,
    writer,
)
from ratification import FIELDS, digest
from ratify_frame import signature
from receipt_frame import population
from slate_orders import WEIGHTS
from ticket_paths import emit_table
from verify import PAPER, records


def keys(q, item, original, k):
    assert k["inputs"] == original["inputs"]
    assert len(k["inputs"]) == len(k["original"]) == len(k["after"]) == 72
    group = item["groups"][k["folder"]]
    ix = group["positions"]
    (changed,) = set(ix) & set(q["changed"])
    fields = FIELDS[q["domain"]]
    assert k["amended"] == fields[changed].key
    assert k["id"] == q["id"]
    if k["folder"] == HA:
        for name in ("amended", "original", "after"):
            assert k[name] == original[name]
    for h, (inp, before, after) in enumerate(zip(k["inputs"], k["original"], k["after"])):
        assert set(before) == set(after) == set(group["keys"])
        for j in ix:
            f = fields[j]
            if j != changed:
                assert after[f.key] == before[f.key]
            if h < 8:
                x = f.inputs.index(inp[f.source])
                for grade, offset in ((before, 0), (after, int(j == changed))):
                    assert digest(grade[f.key]) == digest(f.results[q["bits"][j] ^ offset][x])
    assert sum(a != b for a, b in zip(k["original"], k["after"])) >= 2


def audit():
    earlier, prior = receipts.preflight()
    docs = {d["id"]: d for d in records("receipts-packets")}
    groups = {t["id"]: t for t in records("queue-links")}
    cases = population()
    assert list(docs) == list(groups) == list(cases)
    checks = {(r["id"], r["folder"]): r for r in records("queue-checks")}
    controls = records("queue-controls")
    assert len(controls) == 24
    assert list(checks) == [(k, f) for k in cases for f in FOLDERS]
    for pair, r in zip(checks, controls):
        assert pair == (r["id"], r["folder"]) and r["domain"] == cases[pair[0]]["domain"]
        for name in ("original", "after"):
            assert r[name] == digest(
                [dict(wire=v, exact=True, mutation=False) for v in checks[pair][name]]
            )
        assert digest([{"error": "NotImplementedError"}] * 72) == r["fail"]
    for k, q in cases.items():
        validate(q, docs[k], groups[k], FIELDS[q["domain"]])
        for folder in FOLDERS:
            keys(q, groups[k], prior[k], checks[k, folder])
    base, wc, rc = plans()
    authors = records("queue-authors")
    readers = records("queue-readers")
    assert len(wc) == len(authors) == N * 8 and len(rc) == len(readers) == N * 7
    assert sum(1 for r in wc if r["repeat"]) == 32
    assert sorted(Counter(r["prior"] for r in base.values()).values()) == [213, 213, 214]
    assert set(v["domain"] for v in base.values()) == set(DOMAINS)
    for field in ("prompt", "request_hash"):
        hashes = [r[field] for r in authors + readers + earlier]
        assert len(hashes) == len(set(hashes))
        assert all(re.fullmatch("[a-f0-9]{64}", h) for h in hashes)
    checks_seen = Counter()
    for fitted, planned, build in ((authors, wc, writer), (readers, rc, reader)):
        for r, q in zip(fitted, planned):
            assert all(r[z] == v for z, v in q.items())
            k = q["id"]
            assert 0 < r["tokens"] <= 6144
            msg = build(q, docs[k], groups[k])
            assert signature(msg) == r["request_hash"]
            if build is writer:
                assert r["digits"] == list(range(16, 16 + len(q["order"])))
                assert "December" not in msg[1]["content"]
                assert ("short retention" in msg[1]["content"]) == (r["label"] == "clarified")
                assert ("2026-07" in msg[1]["content"]) == (r["stage"] == "upkeep")
            else:
                id_ = k, r["arm"].split("-")[0]
                assert checks[id_]["packets"][r["arm"]] == r["request_hash"]
                checks_seen[id_] += 1
    assert all(
        checks_seen[t] == len(s["packets"]) == (1 if t[1] == HA else 3) for t, s in checks.items()
    )
    return base, authors, readers, checks, earlier, prior


def conditional(rec, order):
    raw = rec["result"]
    p, z = raw["p"], raw["logits"]
    assert rec["started"] > 0 and rec["elapsed"] >= 0
    assert len(z) == len(p) == len(order)
    assert all(math.isfinite(x) for x in z + p) and min(p) >= 0
    mass = math.fsum(p)
    assert 0 < mass <= 1.00001
    scores = {k: x / mass for k, x in zip(order, p)}
    weights = [math.exp(x - max(z)) for x in z]
    for k, w in zip(order, weights):
        assert abs(scores[k] - w / math.fsum(weights)) < 1e-5
    return mass, scores


def writer_jobs(authors, choices, *, synthetic=False):
    assert len(choices) <= len(authors)
    seen = {}
    sessions = []
    for q, r in zip(authors, choices):
        assert r["assignment"] == q and r["weights"] == WEIGHTS
        assert re.fullmatch("[a-f0-9]{64}", r["receipt"])
        assert bool(q["repeat"]) == bool(r["again"])
        matched(
            "queue_writer",
            q["seq"],
            datetime.fromtimestamp(r["first"]["started"], timezone.utc),
            q["seq"] % 8 == 1,
            None if synthetic else lock(),
        )
        k = q["id"], q["stage"], q["label"], q["view"]
        order = q["order"]
        canonical = OPTIONS[q["stage"]]
        initial = None
        for kind in ("first", "again"):
            if not r[kind]:
                continue
            mass, scores = conditional(r[kind], order)
            action = max(canonical, key=scores.get)
            if kind == "first":
                seen[k] = (scores, action, q["tokens"])
                initial = scores
            sessions.append(
                dict(
                    id=q["id"],
                    seq=q["seq"],
                    uid=q["uid"],
                    trial=kind,
                    arm=q["uid"].split("-", 1)[1],
                    copy=kind,
                    response=digest(r[kind]["result"]),
                    model="qwen4",
                    input=q["tokens"],
                    output=0,
                    domain=q["domain"],
                    stage=q["stage"],
                    label=q["label"],
                    view=q["view"],
                    mass=round(mass, 10),
                    top=action,
                    matching=int(scores == initial),
                    request_hash=q["request_hash"],
                    receipt=r["receipt"],
                )
            )
    decisions = {}
    answers = []
    for a in authors:
        if a["view"]:
            continue
        k = a["id"], a["stage"], a["label"]
        if any(k + (v,) not in seen for v in (0, 1)):
            continue
        left, x, cost = seen[k + (0,)]
        right, y, again = seen[k + (1,)]
        order = OPTIONS[a["stage"]]
        votes = {q: (left[q] + right[q]) / 2 for q in order}
        action = max(order, key=votes.get)
        t = dict(
            id=k[0],
            domain=a["domain"],
            stage=k[1],
            label=k[2],
            prior=a["prior"],
            action=action,
            single=x,
            reverse=y,
            split=int(x != y),
            tokens=cost + again,
            single_tokens=cost,
            reverse_tokens=again,
            **{"p_" + q: round(v, 9) for q, v in votes.items()},
        )
        decisions[k] = t
        answers.append(t)
    assert len(decisions) == len(answers)
    assert len({s["uid"] for s in sessions}) == len(choices)
    return sessions, answers, decisions


def sessions(audit_rows, write, original=False):
    base, authors, readers, checks, earlier, prior = audit_rows
    choices = records("queue-choices")
    if original:
        assert not write
        choices = choices[: original_count("queue_writer", len(choices))]
    w, a, d = writer_jobs(authors, choices)
    old = []
    new = []
    for name in ("receipts", "queue"):
        for i in (1, 2):
            source = f"{name}-evidence-{i}"
            if (PAPER / (source + ".jsonl")).exists():
                (old if name == "receipts" else new).extend(records(source))
    if original:
        new = new[: original_count("queue_reader", len(new))]
    assert len(old) <= len(earlier) and len(new) <= len(readers)
    assert not new or len(choices) == len(authors)
    assert len({r["receipt"] for r in new + old + choices}) == len(new + old + choices)
    outputs = []
    answers = {}
    for r, q in zip(new, readers):
        folder, state = q["arm"].split("-")
        k = q["id"]
        row = receipts.assess(r, q, checks[k, folder])
        outputs.append(row)
        answers[k, folder, state] = row
    for r, q in zip(old, earlier):
        k = q["id"]
        if q["arm"] in REUSE:
            answers[k, HA, q["arm"]] = receipts.assess(r, q, prior[k])
    assert len(answers) == len(new) + sum(q["arm"] in REUSE for q in earlier[: len(old)])
    for name, data in (
        ("queue_writer-sessions", w),
        ("queue_reader-sessions", outputs),
        ("queue-actions", a),
    ):
        if data and not original:
            emit_table(name, data, write)
    return base, w, d, answers, outputs


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--inputs", action="store_true")
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    inspected = audit()
    print("Queue of writers and readers", len(inspected[1]), len(inspected[2]))
    if not args.inputs:
        print("Sealed", list(map(len, sessions(inspected, args.write))))
