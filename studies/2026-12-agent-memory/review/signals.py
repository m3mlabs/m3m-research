"""Verify event-level evidence timing and interventions on search scope."""

import argparse
import json
from collections import Counter, defaultdict

if __package__:
    from .batching import P, key, rows
else:
    from batching import P, key, rows

MODES = (
    "alone",
    "listing",
    "customer",
    "search_first",
    "read_first",
    "file",
    "directory",
    "absent",
)
ADAPTERS = ("codex", "claude-code")


def group():
    sessions = {key(s): s for s in rows("sessions")}
    commands = {(key(s), int(s["event"])): s for s in rows("command-events")}
    events = defaultdict(dict)
    cases = {c["id"]: c for c in json.loads((P / "schedule.json").read_text())["assignments"]}
    for event in rows("evidence-events"):
        k = key(event)
        i = int(event["event"])
        assert i not in events[k] and k in sessions
        if int(event["failed"]):
            assert (k, i) not in commands
        else:
            item = commands[k, i]
            assert all(event[f] == item[f] for f in ("early", "clipped"))
        events[k][i] = event
    assert len(events) == len(sessions) == 480
    for k, entries in events.items():
        m = sessions[k]
        assert list(entries) == list(range(1, int(m["tools"]) + 1))
        for observed, reported in (
            ("failed", "failed"),
            ("clipped", "truncated"),
            ("search", "shell_or_tool_search"),
        ):
            assert sum(int(r[observed]) for r in entries.values()) == int(m[reported])
        assert sum(bool(r["manual"]) for r in entries.values()) == int(m["explicit"])
        assert next((str(i) for i, r in entries.items() if int(r["edit"])), "") == m["first_edit"]
    decisions = {(key(r), int(r["order"])): r for r in rows("decisions")}
    tally = Counter()
    queried = Counter()
    prefixes = {}
    jobs = {}
    by_kind = defaultdict(Counter)
    for r in rows("delivery", "jsonl"):
        k = key(r)
        c = cases[k[0]]
        for j, parts in enumerate(r["routes"]):
            for route in parts:
                i = route["step"]
                if not i:
                    assert route["route"] == "prompt" and route["before"]
                    continue
                shell = events[k][i]
                assert not int(shell["failed"]) and int(shell["early"]) == int(route["before"])
                m = route["route"]
                if m == "explicit":
                    assert shell["manual"]
                    if (
                        route["before"]
                        and k[1] == "current"
                        and c["lapse"]
                        and c["levels"][j] == "handover"
                    ):
                        queried[shell["manual"]] += 1
                else:
                    assert bool(int(shell["search"])) == (m in ("search", "search_hook"))
            if k[1] != "current" or not c["lapse"] or c["levels"][j] != "handover":
                continue
            relevant = [entry for entry in parts if entry["before"] and entry["version"]]
            first = min((e["step"] for e in relevant), default=None)
            routes = sorted({e["route"] for e in relevant if e["step"] == first})
            assert set(decisions[k, j]["first"].split("|")) == set(routes or [""])
            direct = events[k][first] if first else {}
            tag = "+".join(routes) or "absent"
            if "search_hook" in routes:
                assert direct["prefix"] and direct["prefix"].endswith("delivery/contract.py")
                assert prefixes.setdefault(k[0], direct["prefix"]) == direct["prefix"]
            if "explicit" in routes:
                assert "lookup" in direct["manual"]
            tally[tag] += 1
            jobs.setdefault(k[0], []).append([first, tag])
            by_kind[tag][direct.get("manual", "") or "no_query"] += 1
    assert sum(tally.values()) == 128 and len(jobs) == 64 and len(prefixes) == 35
    assert all(len(j) == 2 and j[0] == j[1] for j in jobs.values())
    for n, verb in ((4, "lookup"), (9, "status")):
        assert events["r032", "current"][n]["manual"] == verb
    q = commands[("r032", "current"), 9]
    assert set(q["hits"].split("|")) == {f"q{i}1" for i in range(6)}
    return dict(first=tally, types=by_kind, query_receipts=queried, jobs=jobs), prefixes, sessions


def test(raw, prefixes, sessions):
    schedule = {
        x["id"]: x
        for x in json.loads((P / "schedule.json").read_text())["assignments"]
        if x["lapse"]
    }
    result = defaultdict(lambda: defaultdict(Counter))
    differences = Counter()
    extra = Counter()
    for r in raw:
        c = schedule.pop(r["id"])
        assert r["head"] == sessions[c["id"], "current"]["head"]
        fields = [i for i, m in enumerate(c["levels"]) if m == "handover"]
        assert fields == [r["field"], r["other"]]
        trials = {t["name"]: t for t in r["trials"]}
        assert set(trials) == set(MODES) | ({"prefix"} if r["id"] in prefixes else set())
        if "prefix" in trials:
            assert trials["prefix"]["command"] == "cat " + prefixes[r["id"]].replace("|", " ")
        assert (
            trials["file"]["lines"] >= 1 and trials["directory"]["lines"] >= trials["file"]["lines"]
        )
        extra["additional_file"] += trials["file"]["lines"] - 1
        extra["additional_directory"] += trials["directory"]["lines"] - trials["file"]["lines"]
        for label, trial in trials.items():
            assert (label == "absent") == bool(trial["exit"]) == (trial["lines"] == 0)
            answers = trial["checks"]
            assert sorted(answers) == sorted(ADAPTERS)
            differences[label] += int(
                answers[ADAPTERS[0]]["matches"] != answers[ADAPTERS[1]]["matches"]
            )
            for client, m in answers.items():
                t = result[client][label]
                target = set(m["matches"])
                assert target <= set(range(6))
                t.update(
                    n=1,
                    queried=int(fields[0] in target),
                    other=int(fields[1] in target),
                    pair=int(set(fields) <= target),
                    six=int(len(target) == 6),
                    warning=int(m["capacity"]),
                    any=int(bool(target)),
                )
    assert not schedule
    return dict(counts=result, extra=extra, disagreements=differences)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--events", action="store_true")
    args = p.parse_args()
    obs, prefixes, sessions = group()
    print(obs["first"], obs["types"], obs["query_receipts"])
    if not args.events:
        trials = test(rows("signal-probes", "jsonl"), prefixes, sessions)
        report = dict(recorded=obs, probes=trials)
        body = json.dumps(report, indent=2, sort_keys=True) + "\n"
        path = P / "signal-results.json"
        if args.write and not path.exists():
            path.write_text(body)
        assert path.read_text() == body
        print(trials["disagreements"], trials["extra"])
        for client, stats in trials["counts"].items():
            print(client, {k: (q["n"], q["pair"], q["warning"]) for k, q in stats.items()})
