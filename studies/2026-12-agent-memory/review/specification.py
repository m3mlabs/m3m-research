"""Recover the selected obligation and its calibration without participant results."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import PurePosixPath

from test_evidence import SHA, assess, label, symbols
from threads import check
from ticket_paths import emit_table
from verify import PAPER, records


def digest(s):
    return hashlib.sha256(s.encode("utf-8")).hexdigest()


def order():
    return sorted(records("after-frame"), key=lambda v: digest("specify|" + v["id"]))


def read_table(part, columns):
    result = []
    for path in sorted((PAPER / "obligations").glob(part + "-*.tsv")):
        assert path.stem == f"{part}-{len(result) + 1:03d}"
        for row in path.read_text(encoding="utf8").splitlines():
            cells = row.split("\t")
            assert len(cells) == len(columns)
            result.append(dict(zip(columns, cells)))
    return result


def plan():
    evidence = {r["id"]: r for r in records("test-evidence")}
    fixed = records("specification")
    seq = order()
    assert len(fixed) == len(evidence) == len(seq) == 167
    for j, (item, job) in enumerate(zip(seq, fixed), 1):
        k = item["id"]
        tc = evidence[k]
        n = tc["roles"].index("T")
        assert job["number"] == j and job["id"] == k
        assert item["base"] == job["base"] == tc["base"]
        assert n == job["index"]
        assert label(k, job["selector"]) == tc["names"][n] == job["target"]
        path = PurePosixPath(job["selector"].partition("::")[0])
        assert not path.is_absolute() and ".." not in path.parts and path.suffix == ".py"
        accepted = next(
            c for c in tc["calibration"] if assess(tc["roles"], c["before"], c["after"])["resolved"]
        )
        assert accepted["before"]["states"][n] == "f" and accepted["after"]["states"][n] == "p"
        yield job, tc, accepted


def locate():
    traces = records("specification-traces")
    assert len(traces) == 167
    for (j, t, control), f in zip(plan(), traces):
        assert all(f[name] == v for name, v in j.items()) and SHA.fullmatch(f["fixture"])
        i = j["index"]
        assert f["size"] > 0
        a, b = f["trace"], control["before"]
        assert all(SHA.fullmatch(x) for x in f["extra"])
        assert not set(f["extra"]) & set(t["names"])
        observed = symbols(a, len(t["names"]) + len(f["extra"]))
        framed = f["sites"]
        src = framed.get("source", [])
        assert all(1 <= n <= f["size"] for n in src)
        if framed.get("last"):
            name, num = framed["last"]
            assert PurePosixPath(name).name == name and num > 0
        verdict = observed[i]
        delta = sum(u != v for u, v in zip(b["states"], observed))
        yield dict(
            id=j["id"],
            number=j["number"],
            selector=j["selector"],
            index=i,
            fixture=f["fixture"],
            size=f["size"],
            trace=verdict,
            match=int(a == b),
            other_deltas=delta - int(verdict != "f"),
            additional=len(f["extra"]),
            code=framed.get("kind", ""),
            locations=",".join(map(str, src)),
            error=a.get("error", ""),
        )


def judged():
    readings = read_table("target", ["number", "line", "basis", "requirement"])
    assert len(readings) == 167
    for r, a in zip(locate(), readings):
        assert int(a["number"]) == r["number"]
        loc = int(a["line"])
        assert 0 <= loc <= r["size"] and (loc or a["basis"] == "U")
        assert a["basis"] in ("R", "F", "U")
        if a["basis"] == "R":
            assert r["trace"] == "f" and r["code"]
        assert len(a["requirement"]) >= 25 and a["requirement"].endswith(".")
        yield dict(
            **r,
            basis=a["basis"],
            line=loc,
            at_failure=int(a["line"] in r["locations"].split(",")),
            requirement=a["requirement"],
        )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--plan", action="store_true")
    p.add_argument("--traces", action="store_true")
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    if a.plan:
        print(len(list(plan())), "selector checks")
        return
    locations = list(locate() if a.traces else judged())
    total = {}
    for name in ("match", "trace", "error", "other_deltas", "additional", "basis", "at_failure"):
        if name in locations[0]:
            total[name] = dict(Counter(str(r[name]) for r in locations))
    print(total)
    if not a.traces:
        emit_table("specification-targets", locations, a.write)
        check(
            "specification-calibration.json",
            json.dumps(total, indent=2, sort_keys=True) + "\n",
            a.write,
        )


if __name__ == "__main__":
    main()
