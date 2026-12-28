"""Keep author evidence separate from assessment of transfer to the later task."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from .collect import write
from .effects import DEST, bundle, data, write_summary
from .local import packets
from .packets import clean, tag
from .real import population
from .score import get, table

ROOT = DEST / "notes"
FIRST = ("grounded", "thin", "overreach", "wrong", "empty")
SECOND = ("adds", "restates", "reconsider", "adjacent", "unrelated", "uncertain")


def prepare(path, work):
    jobs = population()
    items, order = packets(path)
    work.mkdir(parents=True, exist_ok=True)
    for i, r in enumerate(order[:167], 1):
        k = r["id"]
        case = items[k]
        task = jobs[k]
        assert r["copy"] == 0
        t = task["spec"]
        file = work / f"{i:03}.json"
        record = dict(
            id=k,
            num=i,
            origin=case["origin"],
            rev=case["attribution"]["rev"],
            project=case["project"],
            source=case["source"],
            issue=case["payload"],
            code=case["code"],
            search=case["archive"],
            solution=t["patch"],
            tests=t["test_patch"],
            pr=task["job"]["pr"],
            ticket=task["job"]["issue"],
        )
        if file.exists():
            assert get(file) == record
        else:
            write(file, record)


def labels(group):
    entries = {}
    for p in sorted(ROOT.glob(group + "-*.tsv")):
        for row in p.read_text().splitlines():
            num, code, reason = row.split("\t")
            n = int(num)
            assert 0 < n <= 167 and n not in entries and len(reason) > 20
            assert code in (FIRST if group == "first" else SECOND), (n, code)
            entries[n] = (code, reason)
    return entries


def one(path, work, num, second=False):
    packet = get(work / f"{num:03}.json")
    assert packet["num"] == num
    origin = packet["origin"]
    assert origin == tag(packet["source"])
    writer = get(path / "authors" / (origin + ".json"))
    assert origin == writer["origin"]
    detail = clean(writer["note"])
    if not second:
        return dict(source=packet["source"], note=detail)
    assert num in labels("first")
    return dict(**packet, note=detail)


def compact(text):
    return re.sub(r"\s+", " ", text).strip()


def display(dossier, mode):
    if mode == "first":
        print(compact(dossier["source"]))
        print("Memo", compact(dossier["note"]))
        return
    print(dossier["id"], compact(dossier["issue"])[:385])
    print("Memo", compact(dossier["note"])[:445])
    for key in ("solution", "tests"):
        diff = dossier[key].splitlines()
        change = [
            s
            for s in diff
            if s.startswith(("+", "-")) and not s.startswith(("+++", "---")) and s[1:].strip()
        ]
        context = [s[6:] for s in diff if s.startswith("+++ b/")]
        print(key, len(change), ",".join(context)[:100])
        selected = change if len(change) <= 9 else change[:5] + ["..."] + change[-4:]
        print(compact(" ".join(s[:135] for s in selected))[:650])


def summary(rows):
    return dict(
        n=len(rows),
        support=dict(Counter(x["support"] for x in rows)),
        transfer=dict(Counter(x["transfer"] for x in rows)),
        cross=dict(Counter(x["support"] + "_" + x["transfer"] for x in rows)),
    )


def aggregate(path, work):
    up = labels("first")
    down = labels("second")
    assert set(up) == set(down) == set(range(1, 168))
    obs = {r["id"]: r for r in data("windows")}
    cases = []
    source = {}
    for i in sorted(up):
        sample = one(path, work, i, True)
        r = obs[sample["id"]]
        origin = sample["origin"]
        support, swhy = up[i]
        transfer, twhy = down[i]
        assert bool(sample["note"]) == (support != "empty")
        assert support != "empty" or transfer == "unrelated"
        assert transfer != "adds" or support == "grounded"
        assert source.setdefault(origin, support) == support
        meta = {k: sample[k] for k in ("id", "num", "project", "origin", "rev", "pr", "ticket")}
        checks = {
            k + "_sha": tag(sample[k])
            for k in ("note", "issue", "code", "search", "solution", "tests")
        }
        cases.append(
            dict(
                **meta,
                **checks,
                direct=r["directly_modified"],
                support=support,
                evidence=swhy,
                transfer=transfer,
                interpretation=twhy,
            )
        )
    table(DEST / "note-review.csv", cases)
    stats = dict(
        total=summary(cases),
        unique_authors=dict(Counter(source.values())),
        direct={k: summary(g) for k, g in bundle(cases, lambda r: r["direct"]).items()},
        project={k: summary(g) for k, g in bundle(cases, lambda r: r["project"]).items()},
    )
    print(json.dumps(stats["total"]))
    write_summary("note-review", stats)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--work", type=Path, required=True)
    p.add_argument(
        "--act", choices=["prepare", "first", "second", "aggregate", "progress"], required=True
    )
    p.add_argument("ids", type=int, nargs="*")
    args = p.parse_args()
    if args.act == "prepare":
        prepare(args.out, args.work)
    elif args.act == "aggregate":
        aggregate(args.out, args.work)
    elif args.act == "progress":
        for name in ["first", "second"]:
            rows = labels(name)
            print(name, len(rows), max(rows, default=None))
    else:
        for i in args.ids:
            print("#", i)
            display(one(args.out, args.work, i, args.act == "second"), args.act)
