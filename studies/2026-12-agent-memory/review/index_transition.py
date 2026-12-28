"""Verify exact archived methods, branch visits and the 1017 transition."""

import argparse
import csv
import io
import json
import re
from collections import Counter

if __package__:
    from .move_results import side
    from .move_sample import BINARY
    from .threads import check, rows
    from .xr_cases import PAPER
else:
    from move_results import side
    from move_sample import BINARY
    from threads import check, rows
    from xr_cases import PAPER

REFS = "1615a0f6 7084df0e 585b9a79 28123bb9 06244df5 aabda43c cc5015aa 5b727951 86fb71d8 dfdeef79 4254b4af 3f295511 4c05d384".split()
CHANGED = {"dfdeef79", "4254b4af", "3f295511"}
PANELS = {
    "xr-path": REFS[2:],
    "index-tests": REFS,
    "index-early": REFS[:2],
    "index-loaded": REFS[:2],
}


def read(k):
    return json.loads((PAPER / (k + ".json")).read_text(encoding="utf-8"))


def sources():
    refs = read("xr-public")
    assert Counter(t["n"] for t in refs) == {725: 3, 750: 1, 3234: 5}
    assert len(set(t["url"] for t in refs)) == 9
    for item in refs:
        assert item["url"].startswith("https://github.com/pydata/xarray/")
        assert item["date"] <= item["updated"] and re.fullmatch("[0-9a-f]{64}", item["digest"])
    d = read("index-review")
    assert d["binary"] == BINARY
    h = read("xr-routes")["align"]["history"]
    assert d["bounds"]["later"] == dict(head=h["refactor"]["head"], changes=902)
    assert d["bounds"]["origin"]["head"].startswith("a8974545")
    assert d["bounds"]["origin"]["changes"] == 150
    assert (
        set(d["observations"])
        == set(d["selected"])
        == {"test", "set_up", "code", "comment", "call", "method"}
    )
    for k, t in d["selected"].items():
        v = d["observations"][k]
        assert v["lookup"] and v["written"] and not v["adjusted"] and not v["before"]
        for name in ["start", "end", "after"]:
            side(v[name])
        assert v["start"]["path"] == t["path"]
        assert all(v["start"][f] == t["before"][f] for f in ("start", "end"))
        if k in ("call", "method"):
            assert v["review"] == {"unchanged": False, "resolution": "broken"}
            assert v["after"] == v["end"] and t["after"] is None
        else:
            assert not v["review"] and not v["after"] and v["again"]
            assert t["before"]["sha"] == t["after"]["sha"] and t["blob"] != t["now"]
            assert all(v["end"][f] == t["after"][f] for f in ("start", "end"))
    assert d["early"]["sha"] == d["selected"]["test"]["before"]["sha"]
    return d


def earlier(tag, toggle, tracing, res):
    if tag in REFS[2:7]:
        assert res["unavailable"]["error"] == "AttributeError"
        return
    guard = bool(toggle) == (tag in CHANGED)
    for case in ("original", "workaround", "later"):
        r = res[case]
        assert (r["result"] == "pass") == (guard or case != "later")
        if not tracing:
            assert not r["hits"]
        else:
            assert any(e[0] and e[2] for e in r["hits"]) == (case == "later")
    return guard


def observe(tag, toggle, tracing, res):
    guard = bool(toggle) == (tag in CHANGED)
    for name in ("array", "explicit", "converted", "both", "slice", "exact"):
        v = res[name]
        active = tag == REFS[0] or name in ("explicit", "both", "slice")
        if not tracing:
            assert not v["hits"]
        else:
            assert ([True, True] in v["hits"]) == active
        if name == "exact":
            assert (v.get("error") == "AssertionError") == (active and not guard)
            if not v.get("error"):
                assert set(v) == {"hits"}
        elif name == "slice":
            assert v["after"] == ([0, 1] if guard else [0, 1, "NaN"])
        else:
            assert v["indexed"] == active
            assert v["after"] == ([1, 2, 3] if guard or not active else ["NaN", 1, 2])
    return dict(
        indexed=int(res["array"]["indexed"]),
        reached=int([True, True] in res["exact"]["hits"]),
        exact_pass=int(not res["exact"].get("error")),
        original=int(res["array"]["after"] == [1, 2, 3]),
        explicit=int(res["explicit"]["after"] == [1, 2, 3]),
        converted=int(res["converted"]["after"] == [1, 2, 3]),
        both=int(res["both"]["after"] == [1, 2, 3]),
        sliced=int(res["slice"]["after"] == [0, 1]),
    )


def inspect():
    known = sources()
    output = []
    evidence = {}
    files = {}
    probes = set()
    unavailable = 0
    for panel, tags in PANELS.items():
        all_trials = rows(panel)
        size = len(tags) * 4
        assert len(all_trials) == 2 * size
        assert [dict(v, repeat=1) for v in all_trials[:size]] == all_trials[size:]
        assert len(set(v["probe"] for v in all_trials)) == 1
        if panel != "xr-path":
            probes.add(all_trials[0]["probe"])
        for idx, r in enumerate(all_trials[:size]):
            tag, edit, trace = tags[idx // 4], idx // 2 % 2, idx % 2
            assert r["head"].startswith(tag)
            assert (r["toggle"], r["tracing"], r["repeat"]) == (edit, trace, 0)
            assert r["present"] == (tag not in CHANGED)
            assert r["tree"] == "checked" and r["entries"] > 35
            test = r.get("test", r.get("version"))
            a = r.get("raw", r.get("original"))
            attrs = [r["head"], r["date"], r["archive"], test, a, r["line"]]
            assert files.setdefault(tag, attrs) == attrs
            assert (r["tested"] != a) == bool(edit)
            assert evidence.setdefault((tag, edit), r["tested"]) == r["tested"]
            if tag in REFS[:2]:
                assert test["sha"] == known["early"]["sha"]
                assert r["head"] == known["head" if tag == REFS[1] else "parent"]
                if tag == REFS[1]:
                    assert r["parent"] == known["parent"]
            res = r["result"]
            if trace:
                last = all_trials[idx - 1]["result"]
                for k, v in res.items():
                    if isinstance(v, dict) and "hits" in v:
                        assert not last[k]["hits"] and dict(v, hits=[]) == last[k]
            if "unavailable" in res:
                unavailable += 2
            if panel == "xr-path":
                earlier(tag, edit, trace, res)
                continue
            assert res["machine"] == "x86_64"
            assert tuple(res[k] for k in ("python", "numpy", "pandas")) == (
                ("3.8.20", "1.17.5", "0.25.3")
                if panel == "index-tests"
                else ("3.6.8", "1.13.3", "0.20.3")
            )
            if panel == "index-early" or (panel == "index-tests" and tag in REFS[:2]):
                assert res["unavailable"]["error"] == "ModuleNotFoundError"
                assert res["unavailable"]["where"][-1][0] == (
                    "utils.py" if panel == "index-early" else "formatting.py"
                )
                continue
            values = observe(tag, edit, trace, res)
            if trace:
                output.append(
                    dict(
                        date=r["date"],
                        commit=r["head"],
                        python=res["python"],
                        test_line=test["start"],
                        check_line=r["line"],
                        original_check=int(r["present"]),
                        guard=int(r["present"] != bool(edit)),
                        changed=edit,
                        **values,
                    )
                )
    assert len(probes) == 1 and len(output) == 26 and unavailable == 72
    output.sort(key=lambda r: (REFS.index(r["commit"][:8]), r["changed"]))
    return output


def main(write):
    data = inspect()
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(data[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(data)
    check("index-contrast.csv", buf.getvalue(), write)
    without = [r for r in data if not r["guard"]]
    print(
        "With guard removed or absent",
        len(without),
        "old test failed",
        sum(1 - r["exact_pass"] for r in without),
        "explicit index failed",
        sum(1 - r["explicit"] for r in without),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    main(p.parse_args().write)
