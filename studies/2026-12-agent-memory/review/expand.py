"""Recompute visibility and reading cost on every cited checkout range."""

import argparse
import json
from collections import defaultdict

from before_frame import sha
from before_search import LONG
from threads import check, read, rows
from ticket_paths import emit_table

METHODS = ("request", "code", "informed")
PLANS = {
    "top3": (3, 0),
    "expanded": (3, 1200),
    "whole": (3, None),
    "top9": (9, 0),
    "top30": (30, 0),
}


def verify(case, result, method, collection):
    base = case["collections"][collection]
    r = result[collection][method]
    found = r["results"]
    ranks = [item["rank"] for item in found]
    n = min(r["positive"], 30)
    assert ranks[:n] == list(range(1, n + 1))
    assert ranks == sorted(set(ranks)) and r["positive"] <= base["documents"]
    values = [item["score"] for item in found]
    assert values == sorted(values, reverse=True)
    assert all(v > 0 for v in values)
    assert len(found) == len({item["source"] for item in found})
    for item in found:
        assert LONG.fullmatch(item["digest"]) and LONG.fullmatch(item["source"])
        assert item["start"] % 900 == 0 and item["start"] >= 0
        assert item["chars"] == min(1200, item["size"] - item["start"]) > 0
        assert 0 < item["rank"] <= r["positive"]
    if method != "code":
        old = base["queries"][method]
        assert r["tokens"] == base["tokens"] and r["windows"] == base["windows"]
        assert r["positive"] == old["scoring"]
        assert len(found[:3]) == len(old["positions"])
        for a, b in zip(found, old["positions"]):
            assert (
                a["digest"] == b["digest"]
                and a["start"] == b["offset"]
                and a["score"] == b["score"]
            )
            if not b["source"].startswith("redacted/"):
                assert a["source"] == sha(b["source"])
        if old["witness"]:
            assert (old["witness"]["position"] or 0) == r["whole"]["rank"]
            assert old["witness"]["score"] == r["whole"]["score"]
    if collection == "discussions":
        assert (r["windows"] > 0) == ("whole" in r) == ("excerpt" in r)
        for k in ("whole", "excerpt"):
            if k not in r:
                continue
            w = r[k]
            assert 0 <= w["rank"] <= r["positive"] + 1
            if not w["rank"]:
                assert not w["score"]
                continue
            assert w["score"] > 0 and LONG.fullmatch(w["digest"])
            if k == "whole":
                assert not w["start"]
            pos = w["rank"]
            if pos > 1 and pos <= len(values) + 1:
                assert values[pos - 2] >= w["score"]
            if pos <= len(values):
                assert values[pos - 1] <= w["score"]
    return r


def exposure(targets, found, limit, pad):
    visible = {}
    for item in found:
        if item["rank"] > limit:
            continue
        lo = item["start"]
        hi = lo + item["chars"]
        if pad is None:
            lo = 0
            hi = item["size"]
        else:
            lo = max(0, lo - pad)
            hi = min(hi + pad, item["size"])
        visible[item["source"]] = (lo, hi)
    n = part = located = 0
    for r in targets:
        if r["source"] in visible:
            located += 1
            lo, hi = visible[r["source"]]
            n += int(lo <= r["first"] and r["end"] <= hi)
            part += int(max(lo, r["first"]) < min(hi, r["end"]))
    assert n <= part <= located <= len(targets)
    return dict(
        files=len(visible),
        cost=sum(b - a for a, b in visible.values()),
        full=n,
        overlap=part,
        located=located,
    )


def tests():
    a = [dict(source="t", rank=3, start=900, chars=1200, size=2200)]
    b = [dict(source="t", first=n, end=n + 9) for n in (0, 905, 2099, 2100)]
    assert exposure(b, a, 3, 0) == dict(files=1, cost=1200, full=1, overlap=2, located=4)
    assert exposure(b, a, 3, 1200) == exposure(b, a, 3, None)
    assert exposure(b, a, 3, 1200)["full"] == 4
    assert not exposure(b, a, 2, 1200)["located"]


def audit(cases, data):
    assert len(cases) == len(data) == 76
    levels = {int(r["number"]): r["level"] for r in read("directed")}
    groups = defaultdict(list)
    for item in rows("directed-files"):
        groups[item["number"]].append(item)
    readings = []
    locations = []
    for case, r in zip(cases, data):
        i = r["number"]
        assert i == case["number"] and r["base"] == case["base"]
        eligible = {
            x["key"]: x for x in groups[i] if x["kind"] == "file" and x["commit"] == r["base"]
        }
        older = any(
            x["kind"] in ("message", "file") and x["commit"] != r["base"] for x in groups[i]
        )
        addresses = r["citations"]
        assert len(addresses) == len(eligible) and {x["key"] for x in addresses} == set(eligible)
        for x in addresses:
            assert sha(eligible[x["key"]]["path"]) == x["source"]
            assert 0 <= x["first"] < x["end"] <= x["size"]
        for q in METHODS:
            info = verify(case, r, q, "checkout")
            found = info["results"]
            side = verify(case, r, q, "discussions")
            row = dict(
                number=i,
                method=q,
                project=case["project"],
                leading=case["leading"],
                level=levels[i],
                older=int(older),
                targets=len(addresses),
                whole=side.get("whole", {}).get("rank", ""),
                excerpt=side.get("excerpt", {}).get("rank", ""),
            )
            by_source = {a["source"]: a for a in found}
            for x in addresses:
                file = by_source.get(x["source"])
                gap = ""
                if file:
                    assert file["size"] == x["size"]
                    gap = max(
                        0, file["start"] - x["first"], x["end"] - (file["start"] + file["chars"])
                    )
                locations.append(
                    dict(
                        number=i,
                        method=q,
                        location=x["key"],
                        first=x["first"],
                        end=x["end"],
                        size=x["size"],
                        rank=file["rank"] if file else 0,
                        start=file["start"] if file else "",
                        pad=gap,
                    )
                )
            for p, (limit, extension) in PLANS.items():
                current = exposure(addresses, found, limit, extension)
                for k, v in current.items():
                    row[p + "_" + k] = v
            assert (
                row["top3_full"] <= row["expanded_full"] <= row["whole_full"] == row["top3_located"]
            )
            assert row["top3_full"] <= row["top9_full"] <= row["top30_full"]
            readings.append(row)
    return readings, locations


def score(rows):
    selected = [r for r in rows if r["targets"]]
    control = [r for r in rows if r["whole"] != ""]
    stats = dict(
        all=len(rows),
        eligible=len(selected),
        older=sum(r["older"] for r in selected),
        n=sum(r["targets"] for r in selected),
        control=len(control),
    )
    for kind in ("whole", "excerpt"):
        stats["reply_" + kind] = {k: sum(0 < r[kind] <= k for r in control) for k in (3, 9, 30)}
    for p in PLANS:
        rows_seen = {}
        for k in ("full", "overlap", "located"):
            obs = [(r[p + "_" + k], r["targets"]) for r in selected]
            rows_seen[k] = dict(
                any=sum(a > 0 for a, b in obs),
                all=sum(a == b for a, b in obs),
                total=sum(a for a, b in obs),
                mean=round(sum(a / b for a, b in obs) / len(obs), 6) if obs else None,
            )
        rows_seen.update(
            chars=sum(r[p + "_cost"] for r in selected),
            files=sum(r[p + "_files"] for r in selected),
        )
        stats[p] = rows_seen
    return stats


def run(write):
    tests()
    cases = rows("before-question")
    readings, locations = audit(cases, rows("expand"))
    panels = {
        "all": readings,
        "git": [r for r in readings if r["level"] == "G"],
        "other": [r for r in readings if r["level"] != "G"],
    }
    for key, rs in list(panels.items()):
        panels[key + "_clear"] = [r for r in rs if not r["leading"]]
        panels[key + "_outside"] = [r for r in rs if r["project"] != "sympy/sympy"]
    result = {
        k: {q: score([r for r in rs if r["method"] == q]) for q in METHODS}
        for k, rs in panels.items()
    }
    emit_table("expand-visibility", readings, write)
    emit_table("expand-offsets", locations, write)
    check("expand-results.json", json.dumps(result, sort_keys=True, indent=2) + "\n", write)
    for k in ("git", "git_clear"):
        for q in METHODS:
            rec = result[k][q]
            print(
                k,
                q,
                rec["eligible"],
                [rec[p]["full"]["any"] for p in PLANS],
                result["all" if k == "git" else "all_clear"][q]["reply_excerpt"],
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    run(p.parse_args().write)
