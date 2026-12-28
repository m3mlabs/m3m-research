"""Inspect pre-edit results of the actual lookup command. Preserve same-store prefixes."""

import argparse
import tempfile
from functools import partial
from pathlib import Path

from replay_lab.sources import RAW, repositories
from review.report_lookups import BINARY, P, frame, read
from review.upkeep_frame import anchors

from .neighborhood import cli_call, dated, digest
from .projected_review import Workspace
from .renew import alarm, maintain
from .score import lines
from .watch_drift import register


def initialize(root, repo, t, reason, cli):
    root.mkdir()
    w = Workspace(root, repo)
    status = dict(steps=[])
    key = register(w, cli, t, reason, status)
    assert key and status == dict(steps=[t["line"]], status="confirmed", adjusted=0)
    return w, key, partial(cli_call, w, cli)


def check(record, t, reason, p):
    w, key, call = record
    rev = p["rev"]
    dated(w, rev)

    def ask(suffix):
        res = call("lookup", t["path"] + suffix, "--at", rev)
        assert res["schema_version"] == 6 and res["path"] == t["path"]
        at = [r for g in res["sites"] for r in g["raises"]]
        elsewhere = res["elsewhere"]
        assert len(at) + len(elsewhere) <= 1
        if not (at or elsewhere):
            return []
        (m,) = at + elsewhere
        assert m["id"] == key and m["reason"] == reason and m["tier"] == "confirmed"
        (s,) = m["sides"]
        return [int(bool(at)), s["resolution"], int(bool(s.get("drifted")))]

    return [ask("")] + [ask(f":{a}-{b}") for a, b in p["ranges"]]


def run_case(root, repo, t, d, plan, probes, reason, cli):
    old = initialize(root / "original", repo, t, reason, cli)
    current = None
    out = []
    for p in probes:
        i = p["index"]
        v = d["events"][i - 1]
        assert p["rev"] == v["prev"]
        row = dict(**p, base=check(old, t, reason, p))
        if p["maintained"] == "updated":
            assert current
            row["new"] = check(current, t, reason, p)
        if p["writes"]:
            if current is None:
                current = initialize(root / "working", repo, t, reason, cli)
            w, key, call = current
            dated(w, v["rev"])
            assert alarm(call, v["rev"], key, reason)
            key, result, n = maintain(call, w, key, reason, v["rev"], t["path"], plan[i])
            assert p["op"] == result and p["writes"] == n
            current = w, key, call
        out.append(row)
        if i % 75 == 0:
            print("Files", i, "of", len(probes), flush=True)
    return dict(n=t["n"], reason=t["reason"], cli=BINARY, visits=out)


def run(root, cli):
    assert digest(cli) == BINARY
    reasons = {t["n"]: s for t, s, _ in anchors()}
    repos = {q: r for q, r, _ in repositories(RAW)}
    result = []
    total = 0
    plans = list(frame())

    def cost(p):
        return (1 + len(p["ranges"])) * (1 + int(p["maintained"] == "updated"))

    budget = sum(cost(p) for t, d, plan, probes, ok in plans if ok for p in probes)
    print("Planned", budget, flush=True)
    for t, d, plan, probes, ok in plans:
        if not ok:
            continue
        path = root / "questions/channels/dated-lookups" / (str(t["n"]) + ".jsonl")
        if not path.is_file():
            with tempfile.TemporaryDirectory(prefix="prior-decision-") as tmp:
                value = run_case(
                    Path(tmp).resolve(),
                    repos[t["project"]],
                    t,
                    d,
                    plan,
                    probes,
                    reasons[t["n"]],
                    cli,
                )
            lines(path, [value])
        (data,) = read(path)
        assert t["n"] == data["n"] and t["reason"] == data["reason"] and data["cli"] == BINARY
        result.append(data)
        total += sum(cost(p) for p in probes)
        print("Checked", total, "of", budget, "calls after", len(result), "histories", flush=True)
    lines(P / "dated-report-lookups.jsonl", result)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, default=Path(".."))
    p.add_argument("--cli", type=Path, required=True)
    a = p.parse_args()
    run(a.root, a.cli.resolve())
