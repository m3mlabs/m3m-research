"""Replay a visible document change on both sides of proposals and confirmations."""

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from memory_lab.backend import MAX_PREFILL, LocalQwen, verify
from native_lab.world import trial
from review.portfolios import read
from review.ratify_frame import expired, signature, tag
from review.supersession_frame import NOV, N, message, population, schedule, validate_dates

from .collect import sha, write
from .history import DOCS, FIELDS, SCHEMA, account, reasons, signoff, sources
from .packets import tokenizer
from .ratification import P, local, logfile, plain
from .ratify_trials import control, key, one
from .score import get, lines
from .site_scores import on_mains
from .workspace import CLI

CLOSE = datetime(2026, 12, 24, 10, 0, tzinfo=timezone.utc)
PACKETS = P / "supersession-packets.jsonl"
PLAN = P / "supersession-plan.jsonl"
CHECKS = P / "supersession-checks.jsonl"


def confirm(w, reasons):
    proposed, items = plain(w, "proposed", reasons)
    for e in items:
        r = json.loads(w.m3m("confirm", e["id"], "--expect", e["token"], "--json"))
        assert r["tier"] == "confirmed" and r["id"] == e["id"]
    checked, latest = plain(w, "confirmed", reasons)
    assert proposed.replace("(proposed)", "(confirmed)") == checked
    assert {e["id"] for e in items} == {e["id"] for e in latest}
    return proposed, checked, latest


def assemble(q):
    js = expired(q)
    fields = FIELDS[q["domain"]]
    text = sources(q)[0][SCHEMA]
    records = [signoff(q, j, 1) for j in range(6)]
    rules = [reasons(q, 1)[j] for j in js]
    # The alternate filings differ on exactly one field. They can come before
    # or after the October memo. The operator refreshes against the latter.
    documents = [signoff(q, j, 0)[1].replace("2026-07-", NOV) for j in js]
    revised = [reasons(q, 0)[j].replace("2026-07-", NOV) for j in js]
    for i, j in enumerate(js):
        f = fields[j]
        assert f'"{f.source}": "{f.key}"' in text.splitlines()[j + 3]
        for source, reason, at in [(records[j][1], rules[i], 1), (documents[i], revised[i], 0)]:
            option = f.rules[q["bits"][j] ^ (not at and j in q["changed"])]
            assert option in reason and option in source
            assert all(
                k in reason for k in (source.split(" | ")[0].split()[-1], source.split(" | ")[1])
            )
    links = [([f"{SCHEMA}:{4 + j}"], s) for j, s in zip(js, rules, strict=True)]
    with trial(CLI, None, {SCHEMA: text}, links) as w:
        before, checked, current = confirm(w, rules)
        for e in current:
            idx = rules.index(e["reason"])
            res = json.loads(
                w.m3m("update", e["id"], "--expect", e["token"], "--reason", revised[idx], "--json")
            )
            assert res["id"] == e["id"] and res["tier"] == "proposed"
        _, repair, updated = confirm(w, revised)
        assert {e["id"] for e in current} == {e["id"] for e in updated}
        assert w.git("show", "HEAD:" + SCHEMA) == text
    data = dict(
        id=q["id"],
        domain=q["domain"],
        account=list(account(q)),
        policy=DOCS[DOCS.index("accounts.csv") : DOCS.index("Run python3")].strip(),
        schema=text,
        keys=[fields[j].key for j in js],
        proposed=before,
        confirmed=checked,
        repair=repair,
        outside=documents,
        retained=[doc[1] for j, doc in enumerate(records) if j not in js],
        expired=[records[j][1] for j in js],
    )
    validate_dates(q, data)
    return data


def prepare(base, model):
    folder = base / "templates"
    folder.mkdir(parents=True, exist_ok=True)
    checksum = sha(CLI)
    pop = population()

    def make(q):
        path = folder / (q["id"] + ".json")
        if not path.exists():
            write(path, dict(assemble(q), cli=checksum))
        data = get(path)
        validate_dates(q, data)
        assert data["cli"] == checksum
        return data

    materials = {}
    with ThreadPoolExecutor(max_workers=2) as pool:
        for index, d in enumerate(pool.map(make, pop.values()), 1):
            materials[d["id"]] = d
            if index == 1 or index % 32 == 0:
                print("Prepared", index, flush=True)
    lines(PACKETS, materials.values())
    keys = {n: dict(key(q, materials[n]), packets={}) for n, q in pop.items()}
    tok = tokenizer(model)
    plan = []
    for row in schedule():
        msgs = message(materials[row["id"]], row["arm"], row["display"])
        raw = tok.apply_chat_template(
            msgs, tools=[], tokenize=False, add_generation_prompt=True, reasoning_effort="off"
        )
        n = len(tok.encode(raw, add_special_tokens=False))
        assert 0 < n < MAX_PREFILL
        keys[row["id"]]["packets"][row["arm"]] = signature(msgs)
        plan.append(dict(**row, tokens=n, prompt=tag(raw), request_hash=signature(msgs)))
    assert len({v["request_hash"] for v in plan}) == len({v["prompt"] for v in plan}) == 6 * N
    lines(CHECKS, keys.values())
    lines(PLAN, plan)
    print("Ready", len(plan), "requests, maximum", max(r["tokens"] for r in plan))


def inputs():
    docs = {z["id"]: z for z in read(PACKETS)}
    for k, q in population().items():
        validate_dates(q, docs[k])
    for r, s in zip(read(PLAN), schedule(), strict=True):
        assert all(r[k] == v for k, v in s.items())
        messages = message(docs[r["id"]], r["arm"], r["display"])
        assert signature(messages) == r["request_hash"]
        yield r, messages


def controls():
    pop = population()
    checks = read(CHECKS)
    proofs = [control(pop[q["id"]], q) for q in list(checks)[:8]]
    assert len(list(inputs())) == N * 6
    lines(P / "supersession-controls.jsonl", proofs)
    print("Checked both counterfactuals and rejection on eight domains")


def run(parent, base, model):
    assert len(list(read(P / "supersession-controls.jsonl"))) == 8
    tasks = list(inputs())
    assert verify(model) == get(parent / "real/preflight.json")["weights"]
    assert on_mains(), "AC required"
    engine = LocalQwen(model, effort="off")
    started = time.monotonic()
    count = 0
    logfile(base, "qwen", 1).parent.mkdir(parents=True, exist_ok=True)
    for row, msgs in tasks:
        index = row["seq"]
        path = logfile(base, "qwen", index)
        if path.exists():
            assert not count and get(path)["assignment"] == row
            continue
        if index % 6 == 1 and datetime.now(timezone.utc) >= CLOSE:
            print("Clock stop", index)
            return
        if not on_mains():
            raise RuntimeError("AC interruption before response")
        stamp = time.time()
        response = local(engine, row, msgs)
        assert response["request_hash"] == row["request_hash"]
        write(
            path,
            dict(response, assignment=row, started=stamp, elapsed=round(time.time() - stamp, 5)),
        )
        count += 1
        if count == 1 or index % 24 == 0:
            print(
                "Local",
                index,
                "of",
                len(tasks),
                "mean",
                round((time.monotonic() - started) / count, 3),
                flush=True,
            )


def grade(base, partial):
    checks = {r["id"]: r for r in read(CHECKS)}
    rows = []
    end = False
    for row, _ in inputs():
        if logfile(base, "qwen", row["seq"]).exists():
            assert not end
            rows.append(row)
        else:
            end = True
    with ThreadPoolExecutor(max_workers=2) as pool:
        result = list(pool.map(lambda r: one(base, "qwen", r, checks[r["id"]]), rows))
    if not partial:
        lines(P / "supersession-evidence.jsonl", result)
    print("Processed", len(result), "sealed responses")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["prepare", "controls", "run", "grade"])
    p.add_argument("--model", type=Path)
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--partial", action="store_true")
    args = p.parse_args()
    parent = args.root.resolve()
    base = parent / "supersession"
    if args.action == "prepare":
        prepare(base, args.model)
    elif args.action == "controls":
        controls()
    elif args.action == "run":
        run(parent, base, args.model)
    else:
        grade(base, args.partial)
