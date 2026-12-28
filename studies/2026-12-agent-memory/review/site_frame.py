"""Validate site enrollment, admissibility and potential returns in the original histories."""

import json
from collections import Counter, defaultdict

if __package__:
    from .age import timeline
    from .portfolios import MODES, RANKS, P, read
    from .prediction import digest, plan
else:
    from age import timeline
    from portfolios import MODES, RANKS, P, read
    from prediction import digest, plan

M3M = "86ba4345d3ccda6f333b7530af44d31f4005de2d1de698447d4605ae70c13be3"


def test_link(w, v, j, slot):
    assert v["slot"] == slot and v["index"] == j
    assert v["spans"] == [w["spans"][j]]
    message = f"Release {slot} changed this code. Check the tests at {w['commit'][:11]} and verify whether the behavior still applies."
    assert digest(message) == v["tag"]
    assert v["written"] == bool(v["registered"]) and len(v["registered"]) <= 1
    if v["written"]:
        assert v["registered"] == v.get("retry", v["spans"])
    else:
        assert "retry" in v


def normalized(v):
    return {k: x for k, x in v.items() if k not in ("tag", "slot", "index")}


def recover(authors, reference, grids, frame, scores=None, trials=None):
    counters = Counter()
    every = set()
    selected = {} if not scores else {k: r["plain"] for k, r in scores.items()}
    if trials is None:
        trials = [None] * len(reference)
    assert len(grids) == len(trials) == len(reference)
    for orig, grid, one in zip(reference, grids, trials):
        assert orig["project"] == grid["project"] and grid["cli"] == M3M
        klist = [w["id"] for w in orig["writers"]]
        ids = [r["id"] for r in orig["readers"]]
        assert [x["id"] for x in grid["writers"]] == klist
        assert [x["id"] for x in grid["readers"]] == ids
        if one:
            assert orig["project"] == one["project"] and one["cli"] == M3M
            assert [x["id"] for x in one["writers"]] == klist
            assert [x["id"] for x in one["readers"]] == ids
        keys = {}
        slots = {}
        used = set()
        for i, k in enumerate(klist):
            w = authors[k]
            old = orig["writers"][i]
            keys[w["slot"]] = k
            places = grid["writers"][i]["sites"]
            assert len(places) == len(w["menu"])
            for j, v in enumerate(places):
                code = digest("site-option", w["slot"], j)[:16]
                test_link(w, v, j, code)
                assert code not in every and w["slot"] not in every
                every.add(code)
                if v["written"]:
                    slots[code] = (k, j)
                counters["sites"] += 1
                counters["retried"] += "retry" in v
                counters["linked"] += v["written"]
                if j == 0:
                    counters["first_reg_mismatch"] += normalized(v) != normalized(old["first"])
            if one:
                actual = one["writers"][i]["sites"]
                assert len(actual) == bool(places)
                if actual:
                    where = selected[k]
                    v = actual[0]
                    test_link(w, v, where, w["slot"])
                    counters["selected_reg_mismatch"] += normalized(v) != normalized(places[where])
                    counters["selected_stored"] += int(v["written"])
                    if v["written"]:
                        used.add(w["slot"])
        for i, b in enumerate(orig["readers"]):
            reader = b["id"]
            data = grid["readers"][i]["result"]
            assert len(data) == len(b["cells"]) == len(b["first"]["probes"])
            counters["openings"] += 1
            counters["questions"] += len(data)
            prefix = set(klist[: b["index"]])
            for k in prefix:
                frame[reader, k].update(hits=set(), deployed=0, hook=0, file=0, first=0)
            wide = {keys[t] for event in b["wider"]["probes"] for t in event["lookup"]}
            assert wide <= prefix
            for k in prefix:
                assert frame[reader, k]["regional"] == int(k in wide)
            if one:
                real = one["readers"][i]["result"]
                assert set(real["status"]) == {s for s in used if keys[s] in prefix}
                assert len(real["probes"]) == len(data)
                for v in real["status"].values():
                    assert v["total"] == 1 and 0 <= v["drift"] <= 1 and 0 <= v["unresolved"] <= 1
            for index, answer in enumerate(data):
                assert answer == sorted(set(answer)) and set(answer) <= slots.keys()
                group = {slots[token] for token in answer}
                for k, j in group:
                    assert k in prefix
                    frame[reader, k]["hits"].add(j)
                prior = {keys[s] for s in b["first"]["probes"][index]["lookup"]}
                for k in prior:
                    frame[reader, k]["first"] = 1
                first = {k for k, j in group if j == 0}
                counters["first_probes"] += int(bool(first ^ prior))
                counters["first_discrepancies"] += len(first ^ prior)
                if one:
                    probe = real["probes"][index]
                    counters["hook_chars"] += probe["chars"]
                    for mode in MODES:
                        assert probe[mode] == sorted(set(probe[mode]))
                        assert set(probe[mode]) <= real["status"].keys()
                    for mode, field in (("read", "hook"), ("lookup", "deployed"), ("full", "file")):
                        for token in probe[mode]:
                            frame[reader, keys[token]][field] = 1
                    new = {keys[s] for s in probe["lookup"]}
                    expected = {k for k, j in group if j == selected[k]}
                    counters["selected_probes"] += int(bool(new ^ expected))
                    counters["selected_discrepancies"] += len(new ^ expected)
    return counters


def frame_for(scores=None):
    authors = plan()[0]
    people = read(P / "accumulation.jsonl")
    matrix = read(P / "site-grid.jsonl")
    deployed = read(P / "site-single.jsonl") if scores else None
    cases = timeline()
    report = recover(authors, people, matrix, cases, scores, deployed)
    assert report["sites"] == 3248 and report["openings"] == 952 and report["questions"] == 1419
    assert all("hits" in r for r in cases.values())
    ranks = json.loads(RANKS.read_text())
    for r in cases.values():
        q = authors[r["earlier"]]
        r["search"] = int(r["earlier"] in ranks[r["id"]])
        r["size"] = len(q["menu"])
        assert all(0 <= x < r["size"] for x in r["hits"])
        if scores:
            for key in ("first", "display", "widest", "plain", "site", "plain_mean", "site_mean"):
                r["pick_" + key] = int(scores.get(q["id"], {}).get(key) in r["hits"])
    report["grid_first_gaps"] = sum(r["first"] != (0 in r["hits"]) for r in cases.values())
    if scores:
        report["grid_deployed_gaps"] = sum(r["deployed"] != r["pick_plain"] for r in cases.values())
    return list(cases.values()), report


def oracle(rows):
    selected = {}
    by_author = defaultdict(Counter)
    for r in rows:
        by_author[r["earlier"]].update(r["hits"])
    for k, hits in by_author.items():
        if hits:
            selected[k] = min(j for j, n in hits.items() if n == max(hits.values()))
    return sum(selected.get(r["earlier"]) in r["hits"] for r in rows)
