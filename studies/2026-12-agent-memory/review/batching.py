"""Check linked receipt routes, source-limit annotations and reconstructed read permutations."""

import argparse
import collections
import csv
import json
from pathlib import Path

P = Path(__file__).resolve().parents[1] / "paper"


def rows(name, typ="csv"):
    with (P / f"{name}.{typ}").open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f)) if typ == "csv" else [json.loads(line) for line in f]


def key(x):
    return x["id"], x["arm"]


def audit():
    sessions = {key(r): r for r in rows("sessions")}
    assert len(sessions) == 480
    events = collections.defaultdict(dict)
    for e in rows("command-events"):
        n = int(e["event"])
        slot = events[key(e)]
        assert n not in slot and n >= 1
        slot[n] = e
    expected = collections.defaultdict(dict)
    for row in rows("delivery", "jsonl"):
        rec = collections.defaultdict(set)
        for j, items in enumerate(row["routes"]):
            for link in items:
                if link["route"] in ["explicit", "read_hook", "search_hook"]:
                    tag = "q" if link["route"] == "explicit" else "a"
                    rec[link["step"]].add(f"{tag}{j}{link['version']}")
        expected[key(row)] = dict(rec)
    tally = collections.defaultdict(collections.Counter)
    reports = {key(r): r for r in rows("commands")}
    arrays = {key(r): r for r in rows("command-lists")}
    assert arrays.keys() == reports.keys()
    assert events.keys() == reports.keys() == sessions.keys() == expected.keys()
    for k, r in reports.items():
        s = sessions[k]
        counts = {f: int(v) for f, v in r.items() if f not in ["id", "arm"]}
        array_link = int(arrays[k]["link"])
        counts["list_only"] = int(array_link > 0 and counts["write"] == 0)
        counts["list_any"] = int(array_link > 0 or counts["write"] > 0)
        counts["new_unexplained"] = int(counts["new"] > 0 and not counts["list_any"])
        assert int(s["explicit"]) == counts["read"] and int(s["denied"]) == counts["denied"]
        assert counts["end"] <= int(s["proposed"])
        assert (
            counts["initial"] + counts["new"] - counts["seed_lost"] - counts["background_lost"]
            == counts["end"]
        )
        seq = events[k]
        assert len(seq) == counts["hook_events"] == int(s["tools"]) - int(s["failed"])
        rec = {i: set(x["hits"].split("|")) for i, x in seq.items() if x["hits"]}
        assert rec == expected[k]
        for name, early in [("initial_memo", True), ("ever_memo", False)]:
            covered = {
                hit[1:]
                for i, hits in rec.items()
                if not early or int(seq[i]["early"])
                for hit in hits
            }
            assert counts[name] == len(covered)
        source = [x for x in seq.values() if int(x["source"]) and int(x["early"])]
        assert len(source) == counts["source"]
        groups = [x for x in source if int(x["multiple"])]
        assert len(groups) == counts["grouped"]
        assert sum(int(x["warning"]) for x in groups) == counts["capped"]
        for name in (s["model"], "/".join((s["model"], k[1], s["lapse"]))):
            c = tally[name]
            c["n"] += 1
            c.update({f: int(v > 0) for f, v in counts.items()})
            c["missing6"] += int(counts["seed_lost"] == 6)
            c["dupes"] += int(counts["end"] < int(s["proposed"]))
            c["wrong_old"] += int(s["correct"] == "5" and k[1] == "old" and s["lapse"] == "1")
        if k[1] == "current" and s["resolved"] == "0" and counts["initial_memo"] == 0:
            c = tally["unreached"]
            c["n"] += 1
            c["full_early_example"] += int(
                any(
                    int(x["warning"])
                    and int(x["other"])
                    and not int(x["called_out"])
                    and not int(x["clipped"])
                    and not x["hits"]
                    and int(x["bash"])
                    for x in groups
                )
            )
            c["denied_read"] += int(counts["deny_read"] > 0)
            c["query"] += int(counts["read"] > 0)
            c["later_return"] += int(counts["ever_memo"] > 0)
    answers = [
        a
        for a in rows("contracts-answers")
        if int(a["obsolete"]) or a["arm"] == "current" and not int(a["resolved"])
    ]
    saved = {}
    for path in P.glob("warnings-*.tsv"):
        for line in path.read_text(encoding="utf8").splitlines():
            i, id_, mask, why = line.split("\t")
            assert int(i) not in saved and len(why) > 22 and set(mask) <= {"0", "1"}
            saved[int(i)] = (id_, mask)
    assert len(answers) == len(saved) == 36
    for i, a in enumerate(answers, 1):
        assert saved[i][0] == a["index"]
        slot = tally["concern/" + a["arm"]]
        bits = saved[i][1]
        assert len(bits) == 1 + int(a["arm"] == "current")
        slot.update(n=1, fields=len(bits), named=bits.count("1"), complete=int("0" not in bits))
        slot[a["category"]] += 1
    return tally, sessions


def replay(sessions):
    keys = {k for k, r in sessions.items() if k[1] != "archive" and int(r["lapse"])}
    records = rows("batching", "jsonl")
    assert len(records) == len(keys) == 96 and {key(x) for x in records} == keys
    grid = {
        (d, p)
        for d in ("codex", "claude-code")
        for p in ["alone", "late", "early", "control"] + [f"after{i}" for i in range(6)]
    }
    tally = collections.defaultdict(collections.Counter)
    for rec in records:
        assert sessions[key(rec)]["head"] == rec["head"] and len(set(rec["lookup"])) == 6
        assert len(rec["results"]) == len(grid)
        assert {(x["adapter"], x["condition"]) for x in rec["results"]} == grid
        for trial in rec["results"]:
            a, b = trial["initial"], trial["isolated"]
            for block in (a, b):
                assert set(block["matches"]) <= set(range(6))
                assert len(set(block["matches"])) == len(block["matches"])
                assert set(block["unrelated"]) <= set(range(4))
            c = tally[trial["condition"]]
            c.update(
                total=1,
                complete=int(len(a["matches"]) == 6),
                any=int(bool(a["matches"])),
                background=int(bool(a["unrelated"])),
                warning=int(a["capacity"]),
                named=int(a["named"]),
                new=int(not a["matches"] and len(b["matches"]) == 6),
                second=int(bool(b["matches"])),
            )
    return tally


def main(write, partial):
    counts, sessions = audit()
    out = {"trial": counts}
    if not partial:
        out["permutation"] = replay(sessions)
    if write:
        assert not partial
        (P / "batching-results.json").write_text(
            json.dumps(out, indent=2, sort_keys=True) + "\n", encoding="utf8"
        )
    if not partial:
        assert json.loads((P / "batching-results.json").read_text(encoding="utf8")) == out
    for key in ("unreached", "concern/old", "concern/current"):
        print(key, dict(counts[key]))
    for k, c in out.get("permutation", {}).items():
        print(k, dict(c))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--partial", action="store_true")
    v = p.parse_args()
    main(v.write, v.partial)
