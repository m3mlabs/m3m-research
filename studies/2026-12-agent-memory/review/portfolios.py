"""Check the release calendar and compute all accumulation results with stdlib only."""

import argparse
import collections
import csv
import datetime
import hashlib
import io
import json
import math
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
P = ROOT / "paper"
R = ROOT / "results"
RANKS = P / "accumulation-top.json"
PROFILES = ("first", "wider")
MODES = ("read", "lookup", "full", "startup")


def read(p):
    if p.suffix == ".csv":
        with p.open(newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))
    return list(map(json.loads, p.read_text(encoding="utf-8").splitlines()))


def emit(p, s, write):
    if write and not p.exists():
        p.write_text(s, encoding="utf-8")
    assert p.read_bytes() == s.encode(), p


def encode(q):
    return json.dumps(q, sort_keys=True, indent=2, allow_nan=False) + "\n"


def export_ranks():
    slots = {v["slot"]: v for v in read(R / "replay-stream.jsonl")}
    current = {
        r["id"]: r for r in slots.values() if r["role"] == "reader" and r["tree"] == "checked"
    }
    ranks = {
        r["id"]: r
        for r in read(ROOT / ".cache/replay-v1/opening-rankings.jsonl")
        if r["id"] in current
    }
    assert set(ranks) == set(current)
    for k, x in current.items():
        r = ranks[k]
        assert len(set(r["bm25"])) == len(r["bm25"]) == x["archive"]
        assert {slots[u]["id"] for u in x["prior"]} <= set(r["bm25"])
    for row in read(R / "replay-relations.csv"):
        if row["writer_rank"]:
            assert int(row["writer_rank"]) == 1 + ranks[row["reader"]]["bm25"].index(row["earlier"])
    emit(RANKS, encode({k: r["bm25"][:5] for k, r in ranks.items()}), True)
    print("Checked", len(ranks), "opening ranks")


def lag(x, y):
    return (
        datetime.datetime.fromisoformat(x) - datetime.datetime.fromisoformat(y)
    ).total_seconds() / 86400


def in_order(values):
    """Use the original left-to-right additions on every Python version."""
    value = 0
    for x in values:
        value += x
    return value


def distribution(x):
    x = sorted(x)
    if not x:
        return None
    return dict(
        n=len(x),
        total=in_order(x),
        mean=statistics.fmean(x),
        median=statistics.median(x),
        p95=x[math.ceil(len(x) * 0.95) - 1],
        maximum=max(x),
    )


def read_all(raw, entire):
    all_events = read(R / "replay-stream.jsonl")
    earlier = {r["slot"]: r for r in all_events if r["role"] == "writer" and r["tree"] == "checked"}
    later = {r["id"]: r for r in all_events if r["role"] == "reader" and r["tree"] == "checked"}
    rankings = json.loads(RANKS.read_text())
    leads = {
        (r["reader"], r["earlier"]): r
        for r in read(R / "replay-relations.csv")
        if r["writer_available"] == "1"
    }
    coded = {
        (r["id"], r["earlier"]): r["assessment"]
        for r in read(P / "content-review.csv")
        if r["earlier"]
    }
    assert len(earlier) == len(later) == len(rankings) == 952 and len(leads) == 120
    active = {}
    candidates = {}
    result = []
    for view in raw:
        name = view["project"]
        slots = [w["slot"] for w in view["writers"]]
        for w in view["writers"]:
            slot = w["slot"]
            assert slot not in active
            event = earlier[slot]
            assert (
                event["id"] == w["id"]
                and event["commit"] == w["commit"]
                and event["project"] == name
            )
            msg = f"Release {slot} changed this code. Check the tests at {w['commit'][:11]} and verify whether the behavior still applies."
            assert w["first"]["spans"] == w["wider"]["spans"][:1]
            assert len(w["wider"]["spans"]) <= 8
            for m in PROFILES:
                rec = w[m]
                assert rec["tag"] == hashlib.sha256(msg.encode()).hexdigest()
                assert rec["written"] == bool(rec["registered"])
                if rec["written"]:
                    assert rec["registered"] == rec.get("retry", rec["spans"])
            active[slot] = w
        for r in view["readers"]:
            k = r["id"]
            event = later[k]
            assert (
                k not in candidates and event["project"] == name and event["commit"] == r["commit"]
            )
            assert event["prior"] == slots[: r["index"]] and r["index"] == len(event["prior"])
            assert len(r["cells"]) <= 3
            probes = len(r["cells"])
            for cell in r["cells"]:
                n = cell["center"]
                assert n >= 1 and cell["start"] == max(n - 10, 1) and cell["end"] == n + 10
            candidates[k] = r
            visible = {}
            for m in PROFILES:
                session = r[m]
                assert len(session["probes"]) == probes
                assert set(session["status"]) == {
                    s for s in event["prior"] if active[s][m]["written"]
                }
                visible[m] = {f: set() for f in MODES}
                for u in session["probes"]:
                    assert u["chars"] >= 0 and u["header"] >= 0
                    for f in MODES:
                        assert set(u[f]) <= session["status"].keys()
                        visible[m][f].update(u[f])
            for s in event["prior"]:
                p = earlier[s]
                j = p["id"]
                q = leads.get((k, j), {})
                duration = lag(event["at"], p["at"])
                assert duration > 0 and j != k
                if q.get("writer_rank"):
                    assert (int(q["writer_rank"]) <= 5) == (j in rankings[k])
                line = int(q.get("lines", 0)) > 0
                if line:
                    assert duration >= 7
                ref = q.get("before_reference") == "1"
                a = dict(
                    id=k,
                    slot=s,
                    prior=j,
                    project=name,
                    days=duration,
                    line=line,
                    ref=ref,
                    target=line or ref,
                    later=q.get("later_only") == "1",
                    search=j in rankings[k],
                    code=coded.get((k, j), ""),
                )
                for m in PROFILES:
                    status = r[m]["status"].get(s, {})
                    assert 0 <= status.get("drift", 0) <= status.get("total", 0)
                    assert 0 <= status.get("unresolved", 0) <= status.get("total", 0)
                    a[m] = dict(
                        stored=bool(status),
                        drift=bool(status.get("drift")),
                        unresolved=bool(status.get("unresolved")),
                        **{f: s in visible[m][f] for f in MODES},
                    )
                result.append(a)
    if entire:
        assert set(candidates) == set(later) and len(active) == 898
        assert len(result) == 19398 and len({(q["id"], q["slot"]) for q in result}) == len(result)
        assert len(raw) == 51
        assert {(q["id"], q["prior"]) for q in result} >= leads.keys()
    return active, candidates, result, later


def band(n):
    return (
        "empty"
        if n == 0
        else "1-9"
        if n < 10
        else "10-29"
        if n < 30
        else "30-59"
        if n < 60
        else "60+"
    )


def ledger(cases, pairs, later):
    access = collections.defaultdict(list)
    for q in pairs:
        access[q["id"]].append(q)
    for k, case in sorted(cases.items()):
        for m in PROFILES:
            scans = case[m]["probes"]
            frame = access[k]
            assert len(frame) == case["index"]
            out = dict(
                id=k,
                project=later[k]["project"],
                policy=m,
                eligible=len(frame),
                band=band(len(frame)),
                probes=len(scans),
                skips=sum(case["skipped"].values()),
                unsettled=case[m]["unsettled"],
                warning=sum(p["warning"] for p in scans),
                header=sum(p["header"] for p in scans),
                chars=sum(p["chars"] for p in scans),
                read_total=sum(len(p["read"]) for p in scans),
            )
            for f in ("stored", "drift", "unresolved", *MODES):
                out[f] = sum(q[m][f] for q in frame)
            for f in ("line", "ref", "later", "target"):
                out[f] = sum(q[f] for q in frame)
                for route in MODES:
                    out[f + "_" + route] = sum(q[f] and q[m][route] for q in frame)
                out[f + "_search"] = sum(q[f] and q["search"] for q in frame)
            yield out


def edge_stats(pairs, m):
    out = {}
    for k in (
        "all",
        "target",
        "line",
        "ref",
        "later",
        "preserve",
        "revise",
        "pointer",
        "unrelated",
    ):
        eligible = [p for p in pairs if k == "all" or p.get(k) or p["code"] == k]
        obs = {f: sum(q[m][f] for q in eligible) for f in ("stored", "drift", "unresolved", *MODES)}
        obs.update(
            n=len(eligible),
            jobs=len(set(q["id"] for q in eligible)),
            search=sum(p["search"] for p in eligible),
        )
        for f in MODES:
            obs[f + "_also_search"] = sum(p[m][f] and p["search"] for p in eligible)
            obs[f + "_only"] = sum(p[m][f] and not p["search"] for p in eligible)
            obs[f + "_drift"] = sum(p[m][f] and p[m]["drift"] for p in eligible)
            obs[f + "_unsettled"] = sum(p[m][f] and p[m]["unresolved"] for p in eligible)
        out[k] = obs
    return out


def account(records):
    fields = [key for key in records[0] if key not in ("id", "project", "policy", "band")]
    out = dict(n=len(records), total={}, any={})
    for key in fields:
        out["total"][key] = sum(r[key] for r in records)
        out["any"][key] = sum(bool(r[key]) for r in records)
    for key in ("read", "full", "chars", "unsettled", "drift", "stored", "lookup"):
        out[key] = distribution(r[key] for r in records)
    return out


def persistence(active, pairs, m):
    wb = [r[m] for r in active.values()]
    out = dict(
        n=len(active),
        retry=sum("retry" in w for w in wb),
        no_hunk=sum(not w["spans"] for w in wb),
        saved=sum(w["written"] for w in wb),
        spans=sum(len(w["registered"]) for w in wb),
        adjusted=sum(bool(w.get("adjusted")) for w in wb),
    )
    for key in ("read", "full", "lookup", "drift", "unresolved"):
        by = collections.defaultdict(list)
        for p in pairs:
            if p[m][key]:
                by[p["slot"]].append(p["days"])
        out[key] = dict(
            first=distribution(min(ds) for ds in by.values()),
            visits=distribution(len(ds) for ds in by.values()),
        )
    return out


def compare(pairs):
    out = {}
    for subset in ("all", "line", "target", "ref", "later"):
        group = [p for p in pairs if subset == "all" or p[subset]]
        for f in ("read", "full", "lookup", "stored", "drift", "unresolved"):
            d = collections.Counter((p["first"][f], p["wider"][f]) for p in group)
            out[subset + "_" + f] = dict(
                n=len(group),
                both=d[True, True],
                gains=d[False, True],
                losses=d[True, False],
                neither=d[False, False],
            )
    return out


def analyze(opt):
    raw = (
        read(P / "accumulation.jsonl")
        if not opt.partial
        else [json.loads(f.read_text()) for f in sorted(opt.partial.glob("*.json"))]
    )
    active, cases, pairs, later = read_all(raw, not opt.partial)
    rows = list(ledger(cases, pairs, later))
    if not rows:
        raise ValueError("No portfolios")
    detail = dict(paired=compare(pairs))
    projects = []
    for m in PROFILES:
        part = [r for r in rows if r["policy"] == m]
        cohorts = {
            k: account([r for r in part if r["band"] == k])
            for k in sorted({r["band"] for r in part})
        }
        detail[m] = dict(
            cases=account(part),
            exposures=edge_stats(pairs, m),
            retention=persistence(active, pairs, m),
            groups=cohorts,
        )
        for name in sorted({r["project"] for r in part}):
            local = [r for r in part if r["project"] == name]
            summary = account(local)
            earlier = {q["slot"] for q in pairs if q["project"] == name}
            projects.append(
                dict(
                    project=name,
                    policy=m,
                    jobs=len(local),
                    writers=len(earlier),
                    recorded=sum(active[s][m]["written"] for s in earlier),
                    any_local=summary["any"]["read"],
                    any_file=summary["any"]["full"],
                    max_chars=summary["chars"]["maximum"],
                    **summary["total"],
                )
            )
        print(
            m,
            len(part),
            "assignments",
            len(pairs),
            "pairs",
            detail[m]["retention"]["saved"],
            "recorded",
            detail[m]["cases"]["total"]["read"],
            "returned locally",
        )
    print(
        "Paired full file",
        detail["paired"]["all_full"],
        "line match",
        detail["paired"]["line_read"],
    )
    if opt.partial:
        return
    emit(P / "accumulation-results.json", encode(detail), opt.write)
    for name, table in [("cases", rows), ("projects", projects)]:
        with io.StringIO() as buffer:
            dest = csv.DictWriter(buffer, fieldnames=list(table[0]), lineterminator="\n")
            dest.writeheader()
            dest.writerows(table)
            emit(P / ("accumulation-" + name + ".csv"), buffer.getvalue(), opt.write)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--partial", type=Path)
    p.add_argument("--ranks", action="store_true")
    options = p.parse_args()
    if options.ranks:
        export_ranks()
    else:
        analyze(options)
