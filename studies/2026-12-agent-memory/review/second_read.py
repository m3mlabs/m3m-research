"""Follow-up coverage on recorded reads. No assumed change in later agent behavior."""

import argparse
import json
from collections import Counter, defaultdict

from verify import PAPER, infer, records, rows
from writers import active, interpret


def index(entries):
    result = {(r["id"], r["arm"]): r for r in entries}
    assert len(result) == len(entries)
    return result


def read_events(panel):
    jobs = index(rows(panel + "-sessions"))
    flags = index(rows(panel + "-opportunities"))
    delivered = index(records(panel + "-delivery"))
    assert jobs.keys() == flags.keys() == delivered.keys()
    for k, s in jobs.items():
        item = flags[k]
        assert item["folder"] == panel and item["session_hash"] == s["session_hash"]
        assert item["source_hash"] == s["submission_hash"]
        assert item["denied"] == s["denied"] and item["clipped"] == s["truncated"]
        assert int(item["edit"]) == int(s["first_edit"] or 0)
        assert int(item["deny_read"]) <= int(item["denied"])
        assert 0 <= int(item["warning"]) <= int(s["tools"])
        if int(item["warning"]):
            assert 0 < int(item["observed"]) <= int(item["warning"])
        yield k, s, item, delivered[k]


def count(c, flag):
    c["jobs"] += 1
    for key in (
        "warning",
        "observed",
        "called",
        "docs_first",
        "clipped",
        "hook_clip",
        "query_clip",
        "action_clip",
        "deny_read",
        "failed_test",
    ):
        c[key] += int(int(flag[key]) > 0)


def comments():
    replay = {r["id"]: r for r in records("batching") if r["arm"] == "current"}
    assert len(replay) == 64
    stats = defaultdict(Counter)
    checks, misses = {}, {}
    damage = []
    for (job, arm), s, flag, d in read_events("inline"):
        warning = int(flag["warning"])
        if flag["missing"]:
            assert int(flag["status_loss"]) > int(flag["edit"]) > int(flag["observed"])
            assert int(flag["failed_test"]) > int(flag["edit"])
            damage.append([job, arm, flag["missing"]])
        text = [e for e in d["exact"] if e["version"] == 1]
        now = [e for e in text if e["before"]]
        assert len({e["order"] for e in now}) in (0, 6)
        ok = int(s["resolved"])
        checks[job, arm] = ok
        for label in (arm, arm + "/" + ("arrived" if now else "missing")):
            c = stats[label]
            count(c, flag)
            c["resolved"] += ok
            c["empty"] += int(not text)
            c["exception"] += int(bool(s["error"]))
            c["first_warning_with_text"] += int(warning and any(e["step"] == warning for e in now))
            c["later_recovery"] += int(
                bool(warning and now and min(e["step"] for e in now) > warning)
            )
            c["earlier"] += int(bool(warning and now and min(e["step"] for e in now) < warning))
            c["also_july"] += int(any(e["before"] and not e["version"] for e in d["exact"]))
        if arm == "linked" and warning:
            probes = {(r["adapter"], r["condition"]): r for r in replay[job]["results"]}
            for harness in ("codex", "claude-code"):
                separate = probes[harness, "alone"]["initial"]
                group = probes[harness, "late"]
                assert not group["initial"]["matches"]
                assert separate["matches"] == group["isolated"]["matches"] == list(range(6))
            if not now:
                misses[job] = dict(
                    gain_ceiling=1 - ok,
                    warning=warning,
                    direct_denied=int(flag["deny_read"]),
                    wildcard=int(flag["docs_first"]),
                    clipped=int(flag["clipped"]),
                )
    affected = {x[0] for x in damage}
    assert damage == [["r080", "inline", "delivery/batch.py|delivery/contract.py"]]
    assert set(replay) == {j for j, _ in checks} and len(checks) == 128
    d = {j: checks[j, "linked"] - checks[j, "inline"] for j in sorted(replay)}
    assert all(d[r["id"]] == float(r["delta"]) for r in rows("inline-effects"))
    out = dict(
        totals=stats,
        missing=misses,
        anomaly=damage,
        submitted=infer(list(d.values()), 0.05),
        damaged_failure=infer([v + int(j in affected) for j, v in d.items()], 0.05),
        drop_damaged=infer([v for j, v in d.items() if j not in affected], 0.05),
        ceiling=sum(r["gain_ceiling"] for r in misses.values()),
    )
    print("C.", stats["linked"], stats["linked/missing"], out["ceiling"])
    return out


def later():
    probes = index(records("ownership-probes"))
    claims = index(records("ownership-claims"))
    marks = interpret("ownership")
    fields = {(r["id"], r["arm"], int(r["field"])): r for r in rows("ownership-fields")}
    counts = defaultdict(Counter)
    sessions = defaultdict(Counter)
    jobs = []
    for pair, s, flag, d in read_events("continuity"):
        j, a = pair
        status = probes[pair]
        assert s["start"] == status["start"]
        sets = {m["key"]: mask for m, mask in active(j, claims[pair]["claims"], marks)}
        received = {v["key"] for v in d["natural"] if v["before"]}
        assert received <= sets.keys()
        group = a + "/" + s["start"]
        for tag in ("all", a, group):
            count(sessions[tag], flag)
        for check in ("warning", "observed"):
            choose = bool(int(flag[check]))
            for route in ("hook", "lookup"):
                add = set(status["probes"]["schema"][route]) if choose else set()
                assert add <= sets.keys()
                item = Counter(checks=int(choose), jobs=1)
                item["new_keys"] = len(add - received)
                item["no_new_key"] = int(choose and add <= received)
                for i in range(6):
                    field = fields[j, a, i]
                    if not int(field["target"]):
                        continue
                    item["target"] += 1
                    for label, codes in (
                        ("clean", "C"),
                        ("obsolete", "O"),
                        ("wrong", "X"),
                        ("risk", "OX"),
                    ):
                        pool = {k for k in sets if sets[k][i] in codes}
                        if label == "clean" and not int(field["unopposed"]):
                            pool = set()
                        existing = bool(pool & received)
                        reachable = bool(pool & add)
                        item["base_" + label] += existing
                        item["new_" + label] += int(reachable and not existing)
                item["no_new_rule"] = int(choose and not item["new_clean"])
                item["added_risk"] = int(bool(item["new_risk"]))
                item["added_clean"] = int(bool(item["new_clean"]))
                jobs.append(dict(id=j, arm=a, check=check, route=route, **item))
                for tag in ("all", a, group):
                    counts["/".join((tag, check, route))].update(item)
    assert len(jobs) == 4 * sessions["all"]["jobs"]
    print("K+.", sessions["all"], counts["all/warning/hook"])
    return dict(sessions=sessions, totals=counts, estimates=jobs)


def files():
    names = {"runs": "contracts", "ha": "additional"}
    full = {
        (r["panel"], r["id"], r["arm"]): r["session_sha256"]
        for r in rows("conduct-receipts")
        if r["state"] == "sealed"
        and r["panel"]
        in (
            "contracts",
            "writers",
            "handoff",
            "additional",
            "joined",
            "inline",
            "ownership",
            "continuity",
            "merge",
        )
    }
    lost = []
    sizes = Counter()
    for r in rows("controlled-files"):
        name = names.get(r["folder"], r["folder"])
        if name == "handoff" and r["arm"] in ("capture", "upkeep"):
            name = "writers"
        assert full.pop((name, r["id"], r["arm"])) == r["session_hash"]
        sizes[name] += 1
        if r["missing"]:
            lost.append(r)
    assert not full
    print("Python inventory", dict(sizes), "incomplete snapshots", len(lost))
    return dict(n=sizes, missing=lost)


if __name__ == "__main__":
    opts = argparse.ArgumentParser()
    opts.add_argument("--only", choices=["inline", "continuity", "files"])
    opts.add_argument("--write", action="store_true")
    arg = opts.parse_args()
    for panel, entry in (("inline", comments), ("continuity", later), ("files", files)):
        if arg.only and arg.only != panel:
            continue
        expected = json.dumps(entry(), indent=2, sort_keys=True, allow_nan=False) + "\n"
        path = PAPER / (panel + "-second-read.json")
        if arg.write and not path.exists():
            path.write_text(expected)
        assert path.read_text() == expected
