"""Freeze nine presentations with actual confirmations and identical missing-evidence worlds."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from memory_lab.backend import MAX_PREFILL
from native_lab.world import trial
from review.portfolios import read
from review.ratify_frame import expired, signature, tag
from review.receipt_frame import (
    ARMS,
    ORDERS,
    N,
    copy_text,
    message,
    population,
    schedule,
    verify_display,
)

from .collect import sha, write
from .history import FIELDS, SCHEMA, account, reasons, signoff, sources
from .packets import tokenizer
from .ratification import P, build
from .ratify_trials import control, key
from .score import get, lines
from .stress import job
from .supersession import confirm
from .workspace import CLI

DOCS = P / "receipts-packets.jsonl"
PLAN = P / "receipts-plan.jsonl"
CHECKS = P / "receipts-checks.jsonl"
CONTROLS = P / "receipts-controls.jsonl"


def store(schema, sites, values):
    links = [([f"{SCHEMA}:{j + 4}"], s) for j, s in zip(sites, values, strict=True)]
    with trial(CLI, None, {SCHEMA: schema}, links) as w:
        _, checked, _ = confirm(w, values)
        assert w.git("show", "HEAD:" + SCHEMA) == schema
        for idx, value in zip(sites, values, strict=True):
            assert f"at {SCHEMA}:{idx + 4} (confirmed)\n  " + value in checked
        return checked


def twin(q, d):
    # The seed and account are held fixed. Which of the two fields changed is hidden.
    # Reverse both current choices and swap which of those two changed after July.
    sites = expired(q)
    altered = dict(
        q,
        bits=[v ^ (j in sites) for j, v in enumerate(q["bits"])],
        changed=sorted(set(q["changed"]) ^ set(sites)),
    )
    assert expired(altered) == sites and len(altered["changed"]) == len(q["changed"])
    assert account(altered) == account(q)
    assert sources(altered)[0][SCHEMA] == d["schema"]
    x = dict(
        d,
        retained=[signoff(altered, j, 1)[1] for j in range(6) if j not in sites],
        expired=[signoff(altered, j, 1)[1] for j in sites],
        july=[signoff(altered, j, 0)[1] for j in sites],
    )
    assert d["retained"] == x["retained"] and d["july"] == x["july"]
    assert all(a != b for a, b in zip(d["expired"], x["expired"], strict=True))
    for order in ORDERS:
        assert message(x, "gap", order) == message(d, "gap", order)
    inputs, truth = job(q)
    fresh, other = job(altered)
    assert inputs == fresh
    for name in d["keys"]:
        assert any(a[name] != b[name] for a, b in zip(truth, other, strict=True))
    return dict(
        other_changed=altered["changed"],
        other_bits=altered["bits"],
        other_answers=[{k: y[k] for k in d["keys"]} for y in other[:8]],
        requests=[signature(message(x, "gap", order)) for order in ORDERS],
    )


def fixture(q):
    d = build(q)
    sites = expired(q)
    d["july"] = [signoff(q, j, 0)[1] for j in sites]
    old = [reasons(q, 0)[j] for j in sites]
    for j, reason, doc in zip(sites, old, d["july"], strict=True):
        label = FIELDS[q["domain"]][j]
        text = label.rules[q["bits"][j] ^ (j in q["changed"])]
        assert text in doc and text in reason and label.key in reason and label.source in reason
    d["old"] = store(d["schema"], sites, old)
    d["quote"] = store(d["schema"], sites, [copy_text(x) for x in d["expired"]])
    d["twin"] = twin(q, d)
    verify_display(q, d)
    return d


def seal(folder, model):
    seed = population()
    folder.mkdir(parents=True, exist_ok=True)
    cli = sha(CLI)

    def freeze(q):
        path = folder / (q["id"] + ".json")
        if not path.exists():
            write(path, dict(fixture(q), cli=cli))
        d = get(path)
        assert d["cli"] == cli and d["twin"] == twin(q, d)
        verify_display(q, d)
        return d

    docs = {}
    with ThreadPoolExecutor(max_workers=2) as pool:
        for n, d in enumerate(pool.map(freeze, seed.values()), 1):
            docs[d["id"]] = d
            if n % 32 == 0 or n == 1:
                print("Approved records", n, flush=True)
    assert len(docs) == N
    lines(DOCS, docs.values())
    checks = {n: dict(key(q, docs[n]), packets={}) for n, q in seed.items()}
    tok = tokenizer(model)
    queue = []
    for row in schedule():
        k = row["id"]
        task = message(docs[k], row["arm"], row["display"])
        s = tok.apply_chat_template(
            task, tools=[], tokenize=False, add_generation_prompt=True, reasoning_effort="off"
        )
        n = len(tok.encode(s, add_special_tokens=False))
        assert 0 < n < MAX_PREFILL
        checks[k]["packets"][row["arm"]] = signature(task)
        queue.append(dict(row, prompt=tag(s), tokens=n, request_hash=signature(task)))
    assert (
        len({r["prompt"] for r in queue})
        == len({r["request_hash"] for r in queue})
        == N * len(ARMS)
    )
    lines(PLAN, queue)
    lines(CHECKS, checks.values())
    print("Inputs", len(queue), "max", max(d["tokens"] for d in queue))


def inputs():
    data = {v["id"]: v for v in read(DOCS)}
    seed = population()
    assert list(data) == list(seed)
    for k, q in seed.items():
        verify_display(q, data[k])
    for q, r in zip(schedule(), read(PLAN), strict=True):
        assert all(r[z] == v for z, v in q.items())
        task = message(data[q["id"]], q["arm"], q["display"])
        assert r["request_hash"] == signature(task)
        yield r, task


def controls():
    assert len(list(inputs())) == N * len(ARMS)
    systems = population()
    tests = list(read(CHECKS))
    proofs = [control(systems[r["id"]], r) for r in tests[:8]]
    lines(CONTROLS, proofs)
    print("Executed", len(proofs), "positive and negative controls")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["prepare", "controls"])
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--model", type=Path)
    args = p.parse_args()
    if args.mode == "prepare":
        seal(args.root.resolve() / "receipts/templates", args.model)
    else:
        controls()
