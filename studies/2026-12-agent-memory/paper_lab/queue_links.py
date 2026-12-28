"""Replay one checked pair per local store. Require exclusion on every unmatched line."""

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from native_lab.world import trial
from review.portfolios import read
from review.receipt_frame import population, verify_display

from .collect import sha, write
from .history import CHANNEL, FIELDS, SCHEMA, account, reasons, signoff, sources
from .ratification import P
from .receipt_inputs import DOCS
from .score import get, lines
from .supersession import confirm
from .workspace import CLI

LINKS = P / "queue-links.jsonl"


def check(q, schema, sites, version):
    vs = [reasons(q, version)[j] for j in sites]
    links = []
    for j, value in zip(sites, vs, strict=True):
        f = FIELDS[q["domain"]][j]
        rule = f.rules[q["bits"][j] ^ int(not version and j in q["changed"])]
        _, doc, ref, date = signoff(q, j, version)
        assert all(s in doc and s in value for s in [rule, ref, date, f.key])
        assert f'"{f.source}": "{f.key}"' in schema.splitlines()[j + 3]
        links.append(([f"{SCHEMA}:{4 + j}"], value))
    found = []
    with trial(CLI, None, {SCHEMA: schema}, links) as w:
        _, checked, items = confirm(w, vs)
        assert w.git("show", "HEAD:" + SCHEMA) == schema
        for j in range(6):
            p = SCHEMA + ":" + str(j + 4)
            r = json.loads(w.m3m("lookup", p, "--json"))
            assert r["path"] == SCHEMA and not r["elsewhere"]
            assert r["registration"]["span"] == dict(start=j + 4, end=j + 4)
            hits = [e for entry in r["sites"] for e in entry["raises"]]
            if j in sites:
                (e,) = hits
                v = vs[sites.index(j)]
                assert e["tier"] == "confirmed" and e["reason"] == v
                assert e["id"] == next(it["id"] for it in items if it["reason"] == v)
                assert f"at {p} (confirmed)\n  " + v in checked
                found.append(j + 4)
            else:
                assert r["sites"] == []
    return dict(found=found, display=checked)


def collect(q, d):
    verify_display(q, d)
    assert list(account(q)) == d["account"] and sources(q)[0][SCHEMA] == d["schema"]
    parts = {}
    for channel, folder in CHANNEL.items():
        ix = [j for j, x in enumerate(q["levels"]) if x == channel]
        assert len(ix) == 2 and len(set(q["changed"]) & set(ix)) == 1
        group = dict(positions=ix, keys=[FIELDS[q["domain"]][j].key for j in ix])
        for version, key in enumerate(("old", "confirmed")):
            docs = [signoff(q, j, version)[1] for j in ix]
            if version:
                assert all(v in d["expired"] + d["retained"] for v in docs)
            group["july" if not version else "october"] = docs
            group[key] = check(q, d["schema"], ix, version)
            if folder == "handoffs":
                assert docs == d["expired" if version else "july"]
                assert group[key]["display"] == d[key]
        parts[folder] = group
    return dict(id=q["id"], domain=q["domain"], cli=d["cli"], groups=parts)


def run(root):
    t = time.monotonic()
    root.mkdir(exist_ok=True, parents=True)
    seed = population()
    docs = list(read(DOCS))
    assert [d["id"] for d in docs] == list(seed)
    binary = sha(CLI)

    def material(d):
        k = d["id"]
        assert binary == d["cli"]
        dest = root / (k + ".json")
        if not dest.exists():
            write(dest, collect(seed[k], d))
        r = get(dest)
        assert r["id"] == k and r["domain"] == seed[k]["domain"] and r["cli"] == binary
        return r

    outputs = []
    with ThreadPoolExecutor(max_workers=2) as w:
        for n, r in enumerate(w.map(material, docs), 1):
            outputs.append(r)
            if n == 1 or n % 8 == 0:
                print(
                    "Checked",
                    n,
                    "of",
                    len(docs),
                    "mean",
                    round((time.monotonic() - t) / n, 2),
                    flush=True,
                )
    lines(LINKS, outputs)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    args = p.parse_args()
    if not __debug__:
        raise RuntimeError("Checks required")
    run(args.root.resolve() / "allocation/templates")
