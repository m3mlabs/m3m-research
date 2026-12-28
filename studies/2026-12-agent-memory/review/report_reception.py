"""When does a historical decision appear without an explicit lookup?"""

import argparse
import re
from collections import Counter

if __package__:
    from .portfolios import emit, encode
    from .prediction import csv_text
    from .report_reads import BINARY, CLIENTS, P, cases, commands, read
else:
    from portfolios import emit, encode
    from prediction import csv_text
    from report_reads import BINARY, CLIENTS, P, cases, commands, read


MODES = ("old", "new")
VIEWS = ("full", "first", "local", "control")
FLAGS = ("recovered", "adjusted", "core", "partial", "suggests", "summary")
VOLUME = ("bytes", "chars", "input_bytes")


def valid(x):
    return isinstance(x, str) and re.fullmatch("[a-f0-9]{64}", x)


def summarize(rows):
    out = {k: int(any(r[k] for r in rows)) for k in FLAGS}
    out.update({k: sum(r[k] for r in rows) for k in VOLUME})
    out["suggest_only"] = int(out["suggests"] and not out["recovered"])
    out["missing"] = int(bool(rows) and not out["recovered"])
    return out


def details(p, rec, arm):
    assert valid(rec["body"])
    assert (rec["far"] is not None) == bool(p["distant"])
    assert rec["query"] == p["matched"][arm][1]
    for k in ("query", "far"):
        item = rec[k]
        if item:
            assert (
                item[0] in (0, 1)
                and item[1] in ("resolved", "broken", "moved")
                and item[2] in (0, 1)
            )
    sizes = {"full": 1, "local": len(p["ranges"])}
    if p["distant"]:
        sizes["control"] = 1
    packed = {}
    sent = {}
    for cli in CLIENTS:
        d = rec[cli]
        assert sizes == {k: len(obs) for k, obs in d.items()}
        assert rec["body"] == d["full"][0]["sent"]
        for k, values in d.items():
            for i, r in enumerate(values):
                assert valid(r["sent"]) and valid(r["digest"])
                assert type(r["input_bytes"]) is int and r["input_bytes"] > 0
                assert 0 <= r["chars"] <= r["bytes"]
                assert all(type(r[s]) is bool for s in FLAGS)
                assert not r["recovered"] or r["core"] and not r["partial"]
                assert not r["adjusted"] or r["recovered"]
                key = r["sent"], r["input_bytes"]
                assert sent.setdefault((k, i), key) == key
        for mode in VIEWS:
            values = d["local"][:1] if mode == "first" else d.get(mode, [])
            packed[cli, mode] = summarize(values)
    return packed, sent


def ledger(samples):
    evidence = {}
    count = 0
    for t, d, plan, seq in cases():
        n = t["n"]
        data = next(samples)
        assert data["n"] == n and data["cli"] == BINARY and data["reason"] == t["reason"]
        assert len(data["visits"]) == len(seq)
        for p, v in zip(seq, data["visits"]):
            assert all(p[k] == v[k] for k in ("index", "rev", "distant"))
            assert set(v["reads"]) == set(p["matched"])
            count += commands(p)
            before = None
            for arm in p["matched"]:
                rec = v["reads"][arm]
                packed, sent = details(p, rec, arm)
                if before is not None:
                    assert sent == before
                before = sent
                out = dict(
                    control=int(bool(p["distant"])),
                    lookup_first=int(bool(rec["query"])),
                    lookup_control=int(bool(rec["far"])),
                    lookup_local=int(any(p["matched"][arm][1:])),
                    lookup_full=int(bool(p["matched"][arm][0])),
                )
                for cli, mode in packed:
                    for k, x in packed[cli, mode].items():
                        out[cli + "_" + mode + "_" + k] = x
                key = (n, v["index"], arm)
                assert key not in evidence
                evidence[key] = out
    assert not list(samples) and count == 33272
    return evidence


def pairs(records):
    copied = set()
    for e in read(P / "report-traffic.csv"):
        n, i = int(e["n"]), int(e["index"])
        if not int(e["valid"]):
            continue
        for arm in MODES:
            state = e[arm + "_resolution"]
            if arm == "new" and not int(e["before_retirement"]):
                assert state == ""
                continue
            source = "new" if arm == "new" and e["maintained"] == "updated" else "base"
            key = n, i, source
            r = records[key]
            copied.add(key)
            assert state in ("resolved", "broken")
            assert r["lookup_full"] == int(e[arm + "_whole"]) == 1
            assert r["lookup_local"] == int(e[arm + "_region"])
            assert r["lookup_first"] == int(e[arm + "_single"])
            yield dict(
                n=n,
                index=i,
                project=e["project"],
                pos=int(e["pos"]),
                arm=arm,
                state=state,
                through=int(e["before_retirement"]),
                kind=e["kind"],
                action=e["action"],
                **r,
            )
    assert copied == set(records)


def tallies(subjects):
    result = {}
    for view in VIEWS:
        group = [r for r in subjects if view != "control" or r["control"]]
        g = dict(n=len(group), lookup=sum(r["lookup_" + view] for r in group))
        for cli in CLIENTS:
            prefix = cli + "_" + view + "_"
            g[cli] = {
                k[len(prefix) :]: sum(r[k] for r in group)
                for k in (group[0] if group else {})
                if k.startswith(prefix)
            }
            g[cli]["no_lookup"] = sum(
                r[prefix + "recovered"] and not r["lookup_" + view] for r in group
            )
        g["disagree"] = sum(
            r[CLIENTS[0] + "_" + view + "_recovered"] != r[CLIENTS[1] + "_" + view + "_recovered"]
            for r in group
        )
        result[view] = g
    both = [r for r in subjects if r["control"]]
    result["control_pairs"] = {}
    for name in (*CLIENTS, "lookup"):
        key = name + "_"
        suff = "" if name == "lookup" else "_recovered"
        result["control_pairs"][name] = Counter(
            str(r[key + "first" + suff]) + str(r[key + "control" + suff]) for r in both
        )
    return result


def zip_actions(events):
    schedule = {(v["n"], v["pos"], v["arm"]): v for v in events}
    for t in read(P / "report-access.csv"):
        row = dict(n=int(t["n"]), pos=int(t["pos"]), project=t["project"])
        for k in ["first", "earlier", "gap", "registered", "combined", "combined_exact"]:
            row[k] = int(t[k])
        row["loss"] = int(t["old_region"] == "1" and t["new_region"] == "0")
        for arm in MODES:
            value = schedule.get((row["n"], row["pos"], arm))
            assert bool(value) == bool(int(t[arm + "_whole"]))
            for k in ("first", "local", "full"):
                for cli in ("lookup", *CLIENTS):
                    name = cli + "_" + k + ("" if cli == "lookup" else "_recovered")
                    row[arm + "_" + cli + "_" + k] = value[name] if value else 0
            row[arm + "_resolution"] = t[arm + "_resolution"]
        yield row


def access(rows):
    by = {}
    for arm in MODES:
        values = {}
        for cli in ("lookup", *CLIENTS):
            result = {}
            for mode in ("first", "local", "full"):
                key = cli + "_" + mode
                active = [r for r in rows if r[arm + "_" + key]]
                overlap = Counter(r[arm + "_resolution"] for r in active)
                result[mode] = dict(
                    n=len(active),
                    states=overlap,
                    distinct=len({r["n"] for r in active}),
                    additional={
                        m: sum(not 0 < r[m] <= 5 for r in active)
                        for m in ("combined", "combined_exact")
                    },
                    gained=sum(not v["old_" + key] and v["new_" + key] for v in rows),
                    lost=sum(v["old_" + key] and not v["new_" + key] for v in rows),
                )
            values[cli] = result
        by[arm] = values
    return dict(n=len(rows), **by)


def results(samples):
    evidence = ledger(iter(samples))
    events = list(pairs(evidence))
    assertions = list(zip_actions(events))
    assert len(assertions) == 62 and len(events) == 1910 + 1646
    traffic = {}
    for name, group in (
        ("all", events),
        ("through", [r for r in events if r["through"]]),
        ("no_largest", [r for r in events if r["n"] != 1378]),
        ("action", [r for r in events if r["kind"]]),
    ):
        traffic[name] = {}
        for arm in MODES:
            traffic[name][arm] = {}
            for state in ("both", "resolved", "broken"):
                filtered = [r for r in group if r["arm"] == arm and state in ("both", r["state"])]
                traffic[name][arm][state] = tallies(filtered)
    reach = {}
    for k, test in (
        ("all", lambda x: True),
        ("first", lambda x: x["first"]),
        ("messages", lambda x: x["earlier"]),
        ("file", lambda x: not x["earlier"]),
        ("gap", lambda x: x["gap"]),
        ("loss", lambda x: x["loss"]),
    ):
        reach[k] = access([x for x in assertions if test(x)])
    assert reach["loss"]["n"] == 4 and reach["gap"]["n"] == 10
    return events, assertions, dict(traffic=traffic, access=reach, executed=len(evidence))


def main(write):
    events, assertions, report = results(read(P / "report-reads.jsonl"))
    emit(P / "report-deliveries.csv", csv_text(events), write)
    emit(P / "report-notices.csv", csv_text(assertions), write)
    emit(P / "report-reception.json", encode(report), write)
    print(report["executed"], report["access"]["first"]["old"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    main(p.parse_args().write)
