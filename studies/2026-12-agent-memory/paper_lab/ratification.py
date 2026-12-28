"""Immediately deliver two real, checked m3m returns in otherwise identical packets."""

import argparse
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

from memory_lab.backend import MAX_PREFILL, LocalQwen, verify
from native_lab.world import trial
from review.portfolios import read
from review.ratify_frame import (
    CAP,
    N,
    expired,
    frame,
    packet,
    schedule,
    signature,
    tag,
    validate,
)

from .budget import guard
from .collect import allocate, sha, write
from .history import DOCS, FIELDS, SCHEMA, account, reasons, signoff, sources
from .packets import tokenizer
from .prospective import P, visible
from .score import get, lines
from .site_scores import on_mains
from .strong import call
from .workspace import CLI, lookup

CLOSE = datetime(2026, 12, 24, 6, 20, tzinfo=timezone.utc)
MATERIAL = P / "ratify-packets.jsonl"
QUEUE = P / "ratify-plan.jsonl"


def plain(w, tier, claimed):
    items = lookup(w)
    text = w.m3m("lookup", SCHEMA)
    assert len(items) == 2
    assert all(r["tier"] == tier for r in items)
    assert sorted(r["reason"] for r in items) == sorted(claimed)
    body, dropped = re.subn(r"(?m)^  m-[0-9a-f]+ token=[^\n]+\n", "", text)
    assert dropped == 2 and body.count("(" + tier + ")") == 2
    assert all(r["reason"] in body for r in items)
    return body.rstrip(), items


def build(q):
    js, rules = expired(q), reasons(q, 1)
    fields = FIELDS[q["domain"]]
    schema = sources(q)[0][SCHEMA]
    assert [f.spec for f in fields] == [x.split("# ")[1] for x in schema.splitlines()[3:9]]
    records = [signoff(q, j, 1) for j in range(6)]
    support = [rules[j] for j in js]
    links = [([f"{SCHEMA}:{j + 4}"], rules[j]) for j in js]
    with trial(CLI, None, {SCHEMA: schema}, links) as w:
        before, entries = plain(w, "proposed", support)
        for event in entries:
            j = next(j for j in js if rules[j] == event["reason"])
            _, doc, ref, date = records[j]
            rule = fields[j].rules[q["bits"][j]]
            assert all(s in doc and s in rules[j] for s in (ref, date, rule))
            assert f'"{fields[j].source}": "{fields[j].key}"' in schema.splitlines()[j + 3]
            assert f"{SCHEMA}:{j + 4} (proposed)\n  {rules[j]}" in before
            promote = w.m3m("confirm", event["id"], "--expect", event["token"], "--json")
            result = json.loads(promote)
            assert result["tier"] == "confirmed" and result["id"] == event["id"]
        after, newer = plain(w, "confirmed", support)
        assert sorted(x["id"] for x in entries) == sorted(x["id"] for x in newer)
        assert w.git("show", "HEAD:" + SCHEMA) == schema
    data = dict(
        id=q["id"],
        domain=q["domain"],
        account=list(account(q)),
        policy=DOCS[DOCS.index("accounts.csv") : DOCS.index("Run python3")].strip(),
        schema=schema,
        keys=[fields[j].key for j in js],
        proposed=before,
        confirmed=after,
        retained=[doc[1] for j, doc in enumerate(records) if j not in js],
        expired=[records[j][1] for j in js],
    )
    validate(q, data)
    return data


def assemble(parent, model):
    folder = parent / "ratification" / "templates"
    folder.mkdir(parents=True, exist_ok=True)
    binary = sha(CLI)

    def realize(q):
        path = folder / (q["id"] + ".json")
        if not path.exists():
            write(path, dict(build(q), cli=binary))
        record = get(path)
        validate(q, record)
        assert record["cli"] == binary
        return record

    with ThreadPoolExecutor(max_workers=2) as pool:
        templates = {d["id"]: d for d in pool.map(realize, frame().values())}
    lines(MATERIAL, templates.values())
    tok = tokenizer(model)
    plan = []
    for t in schedule():
        messages = packet(templates[t["id"]], t["arm"])
        raw = tok.apply_chat_template(
            messages, tools=[], tokenize=False, add_generation_prompt=True, reasoning_effort="off"
        )
        n = len(tok.encode(raw, add_special_tokens=False))
        assert 0 < n <= MAX_PREFILL
        plan.append(dict(**t, request_hash=signature(messages), prompt=tag(raw), tokens=n))
    assert len({r["request_hash"] for r in plan}) == len({r["prompt"] for r in plan}) == N * 4
    lines(QUEUE, plan)
    print("Ready", len(plan), "calls per reader, at most", max(x["tokens"] for x in plan), "tokens")


def inputs():
    templates = {k["id"]: k for k in read(MATERIAL)}
    assert list(templates) == list(frame())
    for k, q in frame().items():
        validate(q, templates[k])
    for row, expected in zip(read(QUEUE), schedule(), strict=True):
        assert all(row[k] == v for k, v in expected.items())
        task = packet(templates[row["id"]], row["arm"])
        assert row["request_hash"] == signature(task)
        yield row, task


def logfile(parent, model, i):
    return parent / "ratification" / model / f"{i:04d}.json"


def local(engine, row, task):
    raw, m = engine.complete(None, task, [], row["seed"], CAP)
    assert m["input_hash"] == row["prompt"] and m["prompt"] == row["tokens"]
    assert m["finish"] in ("stop", "token_cap")
    return dict(
        request_hash=signature(task),
        model="Qwen4-35B-A3B-4bit",
        client="MLX",
        visible=visible(raw),
        finish=m["finish"],
        tokens=dict(input=m["prompt"], output=m["generated"], read=0, write=0),
        metrics=m,
    )


def collect(parent, who, model, retry):
    base = parent / "ratification"
    folder = base / who
    folder.mkdir(parents=True, exist_ok=True)
    records = list(inputs())
    if who == "qwen":
        assert verify(model) == get(parent / "real/preflight.json")["weights"]
        if not on_mains():
            raise RuntimeError("Use the local model on AC power")
        engine = LocalQwen(model, effort="off")
    else:
        from .merge import inventory

        assert len(list(inventory(parent))) == 128, "Finish native study first"
    total = len(records)
    clock = time.monotonic()
    count = 0
    missing = False
    for row, task in records:
        i = row["seq"]
        path = logfile(parent, who, i)
        if path.exists():
            assert not missing, "Unexpected gap"
            assert get(path)["assignment"] == row
            continue
        missing = True
        if i % 2 and datetime.now(timezone.utc) >= CLOSE:
            print("Clock cutoff before pair", i, flush=True)
            return
        started = time.time()
        if who == "qwen":
            if not on_mains():
                raise RuntimeError("AC interruption before response")
            data = local(engine, row, task)
        else:
            where = allocate(folder / "receipts" / str(i), retry)
            where.mkdir(parents=True)
            data, trace = call(task, where / "trace.jsonl", "opus")
            data.update(finish="stop", attempt=int(where.name[3:]))
        elapsed = time.time() - started
        assert data["request_hash"] == row["request_hash"]
        write(path, dict(data, assignment=row, started=started, elapsed=round(elapsed, 4)))
        if who == "opus":
            guard(folder, "opus", 76, trace)
        count += 1
        if count == 1 or i % 12 == 0:
            print(
                who,
                i,
                "of",
                total,
                "average",
                round((time.monotonic() - clock) / count, 2),
                flush=True,
            )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("action", choices=["prepare", "qwen", "opus"])
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--model", type=Path)
    p.add_argument("--retry", action="store_true")
    args = p.parse_args()
    parent = args.root.resolve()
    if args.action == "prepare":
        assemble(parent, args.model)
    else:
        collect(parent, args.action, args.model, args.retry)


if __name__ == "__main__":
    main()
