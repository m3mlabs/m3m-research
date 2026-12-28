"""Store and confirm an acceptance example, then bind it to both wire formats."""

import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from memory_lab.backend import MAX_PREFILL
from native_lab.world import trial
from review.portfolios import read
from review.ratify_frame import expired, signature, tag
from review.unit_frame import ARMS, N, check, contract, message, population, sample, schedule

from .collect import sha, write
from .history import DOCS, FIELDS, SCHEMA, account, signoff, sources
from .packets import tokenizer
from .ratification import P
from .ratify_trials import control
from .score import get, lines
from .stress import job
from .workspace import CLI, lookup

DOCS_OUT = P / "units-packets.jsonl"
PLAN = P / "units-plan.jsonl"
CHECKS = P / "units-checks.jsonl"
CONTROLS = P / "units-controls.jsonl"


def single(schema, j, text):
    with trial(CLI, None, {SCHEMA: schema}, [([f"{SCHEMA}:{j + 4}"], text)]) as w:
        (entry,) = lookup(w)
        assert entry["tier"] == "proposed" and entry["reason"] == text
        answer = w.m3m("confirm", entry["id"], "--expect", entry["token"], "--json")
        assert json.loads(answer)["tier"] == "confirmed"
        (new,) = lookup(w)
        assert new["tier"] == "confirmed" and new["reason"] == text and entry["id"] == new["id"]
        assert w.git("show", "HEAD:" + SCHEMA) == schema
        view = w.m3m("lookup", SCHEMA)
        body, count = re.subn(r"(?m)^  m-[0-9a-f]+ token=[^\n]+\n", "", view)
        assert count == 1
        return body.rstrip()


def setup(q):
    sites = expired(q)
    j = q["position"]
    fields = FIELDS[q["domain"]]
    f = fields[j]
    schema = sources(q)[0][SCHEMA]
    assert f.rules[q["bits"][j]].startswith("send ")
    spec = f"{f.key} (int), {f.meaning}"
    assert schema.count(spec) == 1
    schema = schema.replace(spec, f"{f.key} (int), billing quantity")
    records = [signoff(q, x, 1) for x in range(6)]
    _, doc, ref, date = records[j]
    latest = [records[x][1] for x in sites]
    latest[sites.index(j)] = doc.replace(f.rules[q["bits"][j]], contract(q))
    assert f.rules[q["bits"][j]] in doc and doc not in latest
    probes, reference = job(q)
    n = 3
    while any(t[f.source] == q["size"] * n for t in probes):
        n += 1
    d = dict(
        id=q["id"],
        domain=q["domain"],
        account=list(account(q)),
        policy=DOCS[DOCS.index("accounts.csv") : DOCS.index("Run python3")].strip(),
        schema=schema,
        keys=[fields[x].key for x in sites],
        which=sites.index(j),
        retained=[t[1] for x, t in enumerate(records) if x not in sites],
        expired=latest,
        date=date,
        ref=ref,
        multiple=n,
    )
    d["samples"] = {key: sample(q, d, key, n) for key in ("zero", "count", "amount")}
    count = [{name: t[name] for name in d["keys"]} for t in reference]
    amount = [dict(t, **{f.key: t[f.key] * q["size"]}) for t in count]
    checks = dict(
        id=q["id"], packets={}, inputs=probes, amended=f.key, original=count, after=amount
    )
    return d, checks


def assemble(q, folder, binary):
    filename = folder / (q["id"] + ".json")
    d, t = setup(q)
    if not filename.exists():
        emitted = {k: single(d["schema"], q["position"], s) for k, s in d["samples"].items()}
        write(filename, dict(cli=binary, records=emitted, **d))
    frozen = get(filename)
    assert frozen == dict(cli=binary, records=frozen["records"], **d)
    check(q, frozen, t)
    return frozen, t


def prepare(root, model):
    folder = root / "units/templates"
    folder.mkdir(exist_ok=True, parents=True)
    binary = sha(CLI)
    docs, tests = {}, {}
    with ThreadPoolExecutor(max_workers=2) as pool:
        cases = pool.map(lambda q: assemble(q, folder, binary), population().values())
        for i, (d, t) in enumerate(cases, 1):
            docs[d["id"]] = d
            tests[d["id"]] = t
            if i == 1 or i % 16 == 0:
                print("Closed histories", i, flush=True)
    assert len(docs) == len(tests) == N
    tok = tokenizer(model)
    queue = []
    for row in schedule():
        k = row["id"]
        msgs = message(docs[k], row["arm"], row["display"])
        raw = tok.apply_chat_template(
            msgs, tools=[], tokenize=False, add_generation_prompt=True, reasoning_effort="off"
        )
        n = len(tok.encode(raw, add_special_tokens=False))
        assert 0 < n < MAX_PREFILL
        tests[k]["packets"][row["arm"]] = signature(msgs)
        queue.append(dict(row, request_hash=signature(msgs), prompt=tag(raw), tokens=n))
    assert len(queue) == len({x["prompt"] for x in queue}) == N * len(ARMS)
    lines(DOCS_OUT, docs.values())
    lines(CHECKS, tests.values())
    lines(PLAN, queue)
    print("Examples sealed", len(queue), "max", max(q["tokens"] for q in queue))


def inputs():
    frame = population()
    docs = {r["id"]: r for r in read(DOCS_OUT)}
    for c, t in zip(frame.values(), read(CHECKS), strict=True):
        check(c, docs[c["id"]], t)
    for q, r in zip(schedule(), read(PLAN), strict=True):
        assert all(r[k] == v for k, v in q.items())
        msgs = message(docs[q["id"]], q["arm"], q["display"])
        assert r["request_hash"] == signature(msgs)
        yield r, msgs


def controls():
    assert len(list(inputs())) == N * len(ARMS)
    cases = population()
    proofs = [control(cases[t["id"]], t) for t in list(read(CHECKS))[:8]]
    lines(CONTROLS, proofs)
    print("Validated", len(proofs), "domains including both output conventions")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["prepare", "controls"])
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--model", type=Path)
    a = p.parse_args()
    if a.mode == "prepare":
        prepare(a.root.resolve(), a.model)
    else:
        controls()
