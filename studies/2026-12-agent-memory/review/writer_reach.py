"""Audit two release portfolios at issue-driven and hindsight locations."""

import argparse
import json
from collections import Counter, defaultdict

if __package__:
    from .forecast import POLICIES
    from .path_history import by_rank
    from .portfolios import P, R, distribution, emit, encode, read
    from .prediction import csv_text, digest, fields
    from .site_frame import M3M
    from .writer_frame import assignments, calendar, hash_ok, results
else:
    from forecast import POLICIES
    from path_history import by_rank
    from portfolios import P, R, distribution, emit, encode, read
    from prediction import csv_text, digest, fields
    from site_frame import M3M
    from writer_frame import assignments, calendar, hash_ok, results

METHODS = ("issue", "edit")
CHANNELS = ("read", "lookup", "full", "opening", "mention")


def signature(methods):
    cells = [
        dict(origin=kind, **{k: cell[k] for k in ("path", "start", "end", "sha")})
        for kind in METHODS
        for cell in methods[kind]
    ]
    return digest(json.dumps(cells, sort_keys=True, separators=(",", ":")))


def key(r):
    return r["id"], r["earlier"]


def sources():
    grid = {key(r): r for r in read(P / "site-reach.csv")}
    placements = fields(read(P / "site-choices.csv"))
    indexed = {key(r): r for r in read(P / "issue-pairs.csv") if r["method"] == "issue"}
    assert grid.keys() == indexed.keys() and len(grid) == 19398
    ranked = {r["id"]: by_rank(r["logs"]) for r in read(P / "issue-logs.jsonl")}
    requests = fields(read(P / "issue-locations.jsonl"))
    jobs = fields(
        t
        for t in read(R / "replay-stream.jsonl")
        if t["role"] == "reader" and t["tree"] == "checked"
    )
    assert len(jobs) == 952 and requests.keys() == ranked.keys() == jobs.keys()
    return grid, placements, indexed, ranked, requests, jobs


def check_entries(history, frozen, grid, authors, writers, notes, coverage):
    calculated = {k: {} for k in POLICIES}
    assert len(frozen["writers"]) == len(history["writers"]) == len(grid["writers"])
    for step, old, options in zip(history["writers"], frozen["writers"], grid["writers"]):
        tag = step["slot"]
        k = step["id"]
        w = authors[k]
        assert old["id"] == options["id"] == k and w["slot"] == old["slot"] == tag
        assert w["commit"] == old["commit"] and w["spans"] == old["wider"]["spans"]
        for mode in POLICIES:
            rec = step[mode]
            written = writers[k]
            if written["status"] != "save":
                assert rec == dict(saved=False)
                continue
            j = written["location"] if mode == "chosen" else 0
            prior = options["sites"][j]
            assert prior["index"] == j and prior["spans"] == [w["spans"][j]] == [rec["requested"]]
            assert rec["tag"] == notes[k]["record_hash"]
            coverage[mode]["saved"] += rec["saved"]
            coverage[mode]["retry"] += "retry" in rec
            coverage[mode]["different_link"] += int(
                (prior["written"], prior.get("retry"), prior["registered"])
                != (rec["saved"], rec.get("retry"), rec.get("registered", []))
            )
            if rec["saved"]:
                assert rec["registered"] == rec.get("retry", [rec["requested"]])
                assert len(rec["registered"]) == 1 and tag not in calculated[mode]
                calculated[mode][tag] = k
            else:
                assert "retry" in rec
    return calculated


def scan(row, policy, points, active, positions, log):
    g = row[policy]
    expected = {s for s in positions if s in active}
    assert g["states"].keys() == expected
    for s, state in g["states"].items():
        assert all(state[t] in (0, 1) for t in ("drift", "resolved"))
        log[active[s]][policy + "_drift"] = state["drift"]
        log[active[s]][policy + "_resolved"] = state["resolved"]
        log[active[s]][policy + "_saved"] = 1
    for method in METHODS:
        assert len(g[method]) == len(points[method])
        for cell in g[method]:
            assert hash_ok(cell["reply"]) and cell["chars"] >= 0
            assert set(cell["read"]) <= set(cell["mention"])
            for channel in CHANNELS:
                matches = cell[channel]
                assert sorted(set(matches)) == matches and set(matches) <= expected
                for slot in matches:
                    log[active[slot]][policy + "_" + method + "_" + channel] += 1


def audit(authors, writers, notes, histories, assessments):
    grid, other, ordered, ranked, requests, jobs = sources()
    frozen = read(P / "accumulation.jsonl")
    options = read(P / "site-grid.jsonl")
    slots = {w["slot"]: k for k, w in authors.items()}
    coverage = {p: Counter() for p in POLICIES}
    report = defaultdict(Counter)
    traffic = defaultdict(lambda: defaultdict(list))
    compared = set()
    visited = set()
    table = []
    assert len(frozen) == len(histories) == len(options) == 51
    for history, study, cards in zip(histories, frozen, options):
        assert history["project"] == study["project"] == cards["project"] and history["cli"] == M3M
        active = check_entries(history, study, cards, authors, writers, notes, coverage)
        sequence = [a["slot"] for a in history["writers"]]
        assert len(history["readers"]) == len(study["readers"])
        for row, prev in zip(history["readers"], study["readers"]):
            job = row["id"]
            assert job == prev["id"] and job not in visited
            visited.add(job)
            q = jobs[job]
            assert q["project"] == study["project"] == requests[job]["project"]
            assert requests[job]["commit"] == q["commit"] == row["commit"] == prev["commit"]
            assert row["index"] == prev["index"] and sequence[: row["index"]] == q["prior"]
            points = dict(issue=requests[job]["cells"], edit=prev["cells"])
            assert row["windows"] == signature(points)
            places = {slots[k]: Counter() for k in q["prior"]}
            for policy in POLICIES:
                scan(row, policy, points, active[policy], q["prior"], places)
                for method in METHODS:
                    cells = row[policy][method]
                    label = policy + "_" + method
                    traffic[label]["chars"].append(sum(c["chars"] for c in cells))
                    for channel in CHANNELS:
                        amounts = {slot for c in cells for slot in c[channel]}
                        traffic[label][channel].append(len(amounts))
                        report[label]["total_" + channel] += sum(len(c[channel]) for c in cells)
                        report[label]["unique_" + channel] += len(amounts)
                        report[label]["jobs_" + channel] += bool(amounts)
            for old, counts in places.items():
                pair = job, old
                v = ordered[pair]
                frame = grid[pair]
                compared.add(pair)
                assert q["project"] == v["project"] == frame["project"]
                depth = ranked[job].get(authors[old]["commit"])
                assert int(v["recent"]) == int(bool(depth and depth <= 5))
                entry = dict(
                    id=job,
                    earlier=old,
                    project=q["project"],
                    opened=frame["opened"],
                    days=int(frame["days"]),
                    status=writers[old]["status"],
                    evidence=assessments.get(pair, {}).get("assessment", "unassessed"),
                    history=int(v["history"]),
                    discussion=int(v["discussions"]),
                    depth=depth or "",
                    edit_any=int(bool(frame["hits"])),
                    wide=int(v["lookup"]),
                )
                locations = set(map(int, frame["hits"].split()))
                for policy in POLICIES:
                    for label in ("drift", "resolved", "saved"):
                        col = policy + "_" + label
                        entry[col] = counts[col]
                    for method in METHODS:
                        for channel in CHANNELS:
                            col = policy + "_" + method + "_" + channel
                            entry[col] = int(bool(counts[col]))
                            assert entry[col] <= counts[policy + "_saved"]
                    if entry["status"] == "save":
                        target = writers[old]["location"] if policy == "chosen" else 0
                        a = coverage[policy]
                        a["grid_checked"] += 1
                        a["grid_gaps"] += entry[policy + "_edit_lookup"] != int(target in locations)
                        if int(other[old]["plain"]) == target:
                            a["file_checked"] += 1
                            a["file_gaps"] += entry[policy + "_edit_full"] != int(frame["file"])
                table.append(entry)
    assert visited == jobs.keys() and compared == grid.keys()
    assert len(table) == 19398
    for key, groups in traffic.items():
        for col, x in groups.items():
            assert len(x) == 952
            report[key][col] = distribution(x)
            report[key]["volume_" + col] = sum(x)
    return sorted(table, key=lambda t: (t["id"], t["earlier"])), dict(
        links=coverage, traffic=report
    )


def main(write):
    authors, pairs, _, _ = calendar()
    writers, notes, _ = results(authors, assignments(authors))
    data, stats = audit(authors, writers, notes, read(P / "author-replay.jsonl"), pairs)
    emit(P / "author-paths.csv", csv_text(data), write)
    emit(P / "author-traffic.json", encode(stats), write)
    print("Calendar checked", len(data), stats["links"])


if __name__ == "__main__":
    arg = argparse.ArgumentParser()
    arg.add_argument("--write", action="store_true")
    main(arg.parse_args().write)
