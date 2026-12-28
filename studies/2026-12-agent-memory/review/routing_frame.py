"""Cross-check net changes and both m3m runs against the earlier controls and mutations."""

import re
from collections import Counter, defaultdict

from after_extra import calibration, index, inputs, schedule, selectors
from attribution import check as votes
from decisions import constant
from verify import records

REV = re.compile(r"[0-9a-f]{40}")
SHA = re.compile(r"[0-9a-f]{64}")


def methods(r, old, registered):
    authors = {old[n]["landing"]: n for n in r["eligible"]}
    assert len(authors) == len(r["eligible"])

    def commits(numbers):
        return {old[n]["landing"] for n in numbers}

    def choose(paths):
        return {h for h, n in authors.items() if changed.intersection(paths(n))}

    changed = {f["path"] for f in r["files"]}
    result = {
        "all": set(authors),
        "path": choose(lambda n: old[n]["files"]),
        "linked": choose(lambda n: {v.rsplit(":", 1)[0] for v in registered[n]["registered"]}),
    }
    for name in ("installed", "study"):
        a = r["alerts"][name]
        ns = [v["number"] for v in a]
        pending = r["pending"][name]
        assert ns == sorted(set(ns)) and set(ns) <= set(r["eligible"])
        assert pending == sorted(set(pending)) and set(pending) <= set(r["eligible"])
        for v in a:
            assert isinstance(v["unchanged"], bool) and 0 <= v["unresolved"] <= v["total"]
        key = "m3m" if name == "installed" else "study"
        result[key] = commits(ns)
        result[key + "_new"] = commits(set(ns) - set(pending))

    recent = set()
    counts = {0: Counter(), 10: Counter()}
    for f in r["files"]:
        assert 0 <= len(f["recent"]) <= 5 and len(set(f["recent"])) == len(f["recent"])
        assert all(REV.fullmatch(v) for v in f["recent"])
        recent.update(f["recent"])
        seen = votes(f)
        for n, c in counts.items():
            c.update(seen[n])
    for n, label in [(0, "lines"), (10, "context")]:
        rank = sorted(counts[n], key=lambda v: (-counts[n][v], v))
        result[label + "_first"] = set(rank[:1])
        result[label + "_five"] = set(rank[:5])
        result[label] = set(rank)
    result["recent"] = recent
    result["search"] = result["context_five"] | recent
    result["search_m3m"] = result["search"] | result["m3m"]
    result["common"] = result["search"] & result["m3m"]
    result["all_git"] = result["context"] | recent
    result["all_git_m3m"] = result["all_git"] | result["m3m"]
    for label in ("lines", "lines_five"):
        result[label + "_m3m"] = result[label] | result["m3m"]
        result[label + "_common"] = result[label] & result["m3m"]
    return result


def check_origins(needed):
    origins = index(records("test-origins"), lambda v: (v["repo"], v["head"]))
    assert origins.keys() == needed
    for (name, h), r in origins.items():
        assert REV.fullmatch(h) and (not r["parent"] or REV.fullmatch(r["parent"]))
        assert SHA.fullmatch(r["source"])
        assert len({f["path"] for f in r["files"]}) == len(r["files"])
        for f in r["files"]:
            base = f["path"].split("/")[-1]
            assert base.endswith(".py") and (base.startswith("test_") or base.endswith("_test.py"))
            assert SHA.fullmatch(f["diff"])
            if f["status"] == "deleted":
                assert not f["ranges"] and "blob" not in f
            else:
                assert SHA.fullmatch(f["blob"])
            assert all(i >= 1 and n >= 1 for i, n in f["ranges"])
            for fn, i, j in f["functions"]:
                assert f["status"] == "parsed" and fn.split("::")[-1].startswith("test")
                assert 1 <= i <= j and any(max(a, i) <= min(a + k - 1, j) for a, k in f["ranges"])
    return {key: row["files"] for key, row in origins.items()}


def verify(skip_origins=False):
    _, controls, programs = calibration()
    frame, old, links = schedule(programs, controls)
    ref, edits, assigned, _, _ = inputs({k for n, k in links}, controls)
    table, actual = selectors(frame, old, links, ref, controls)
    assert not actual and len(table) == 440
    pairs = {(r["id"], r["number"]): r for r in table}
    names = {n: controls[n, "accepted"]["selector"] for n in old}
    assert len(set(names.values())) == 24
    registered = index(records("sequence-links"), lambda s: s["number"])
    expected = defaultdict(set)
    for a in assigned:
        if a["grade"] and a["variant"]:
            expected[a["id"], a["variant"], 0].add(
                "control" if a["panel"] == "reference" else "submission"
            )
    for (k, n), r in pairs.items():
        if r["altered"]:
            expected[k, ref[k], n] = {"undo"}
    trials = index(records("test-routes"), lambda r: (r["id"], r["variant"], r["undo"]))
    assert len(trials) == 667 and expected.keys() == trials.keys()
    builds = constant("test_routing.py", "BUILDS")
    server = constant("test_routing.py", "SERVER_SHA")
    assert all(SHA.fullmatch(t) for t in [*builds.values(), server])
    needed = set()
    panel = []
    for key, r in trials.items():
        k, v, n = key
        assert r["panels"] == sorted(expected[key])
        assert r["builds"] == builds and r["server"] == server
        assert r["base"] == frame[k]["base"] and REV.fullmatch(r["head"])
        assert r["eligible"] == sorted([x for x, j in links if j == k], key=lambda q: old[q]["end"])
        assert r["reversal"] == (old[n]["forward"] if n else "")
        paths = [f["path"] for f in r["files"]]
        assert paths == sorted(set(paths)) and all(t.endswith(".py") for t in paths)
        base = set(edits[k, v]["spans"])
        if n:
            # Undo and the task repair can partially cancel on a shared path.
            target = set(old[n]["files"])
            assert base - target <= set(paths) <= base | target
        else:
            assert set(paths) == base
        candidate = methods(r, old, registered)
        repo = frame[k]["repo"]
        for hs in candidate.values():
            needed.update((repo, h) for h in hs)
        panel.append((r, repo, candidate))
    assert sum(len(r["eligible"]) for r, _, _ in panel if "submission" in r["panels"]) == 1358
    assert sum(len(r["eligible"]) for r, _, _ in panel if "control" in r["panels"]) == 440
    assert sum(1 for r, _, _ in panel if "undo" in r["panels"]) == 216
    return panel, pairs, names, old, None if skip_origins else check_origins(needed)


if __name__ == "__main__":
    print(len(verify(True)[0]), "net changes verified")
