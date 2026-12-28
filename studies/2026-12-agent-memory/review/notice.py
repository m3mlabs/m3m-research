"""Trace what happened after the first suggestion. No choice of follow-up is randomized."""

import argparse
import collections
import json
import random

from actions import ledger
from threads import P, check, read, rows


def key(x):
    return x["id"], x["arm"]


def index(seq):
    out = {key(x): x for x in seq}
    assert len(out) == len(seq)
    return out


def audit_codes(panel, sessions, seed):
    seq = list(sessions)
    random.Random(seed).shuffle(seq)
    answers = ledger(panel)
    assert answers.keys() == sessions.keys()
    labels = {}
    for path in sorted((P / "answers").glob(panel + "-*.tsv")):
        for line in path.read_text(encoding="utf8").splitlines():
            n, code, *why = line.split("\t")
            assert 1 <= int(n) <= len(seq) and int(n) not in labels
            labels[int(n)] = (code, "".join(why))
    assert len(seq) == len(labels)
    for i, k in enumerate(seq, 1):
        r = answers[k]
        assert int(r["index"]) == i and len(r["message_hash"]) == 64
        assert labels[i] == (r["category"], r["reason"])
    return answers


def history(s, rec):
    assert key(s) == key(rec)
    assert s["session_hash"] == rec["session_hash"] and s["submission_hash"] == rec["source_hash"]
    trace = rec["returns"]
    assert len(trace) == int(s["tools"])
    assert sum(q["failed"] for q in trace) == int(s["failed"])
    assert sum(q["manual"] for q in trace) == int(s["explicit"])
    assert sum(q["clip"] for q in trace) == int(s["truncated"])
    assert sum(q["denied"] for q in trace + rec["no_hook"]) == int(s["denied"])
    assert rec["edit"] == int(s["first_edit"] or 0)
    if rec["edit"]:
        assert rec["limit"] == trace[rec["edit"] - 1]["start"] > 0
    else:
        assert int(s["submitted"]) == rec["limit"] == 0
    assert [q["end"] for q in trace] == sorted(q["end"] for q in trace)
    for i, q in enumerate(trace, 1):
        assert i == q["step"] and q["start"] < q["end"]
        assert not q["specific"] or q["suggestion"]
    for q in trace + rec["no_hook"]:
        assert not q["lookup"] or q["manual"]


def first(rec, d, items, specific):
    trace = rec["returns"]
    calls = trace + rec["no_hook"]
    bound = rec["limit"] or float("inf")
    early = [q for q in trace if q["end"] < bound and not q["failed"]]
    triggers = [
        q for q in early if q["path"] and q["suggestion"] and (not specific or q["specific"])
    ]
    when = triggers[0]["end"] if triggers else float("inf")
    step = triggers[0]["step"] if triggers else 0
    pending = [q for q in early if q["end"] > when >= q["start"] > 0]
    unknown = [q for q in early if not q["start"] and q["end"] > when]
    after = [q for q in calls if when < q["start"] < bound]
    ok = [q for q in early if when < q["start"] < bound]
    delayed = [q for q in after if q.get("end", 0) >= bound]
    reread = [
        q for q in ok if not q["manual"] and q["path"] and q["tool"] in ("Read", "Grep", "Bash")
    ]
    receipts = d["natural"]
    for e in receipts:
        q = trace[e["step"] - 1]
        assert (q["end"] < bound) == e["before"] and not q["failed"]
        assert e["route"] in ("read_hook", "search_hook", "explicit")
        if e["route"] == "explicit":
            assert q["manual"]

    def current(seq, explicit=None):
        steps = {q["step"] for q in seq}
        keys = {
            e["key"]
            for e in receipts
            if e["step"] in steps and (explicit is None or (e["route"] == "explicit") == explicit)
        }
        return {
            x["field"]
            for x in items
            if int(x["unopposed"]) and keys.intersection(x["current_keys"].split("|"))
        }

    initial = current([q for q in early if q["end"] <= when]) if triggers else set()
    total = current(early)
    new = current(ok) - initial
    manual = current(ok, True) - initial
    auto = current(ok, False) - initial
    inflight = current(pending) - initial
    unplaced = current(unknown) - initial
    assert new == manual | auto
    if triggers:
        assert total == initial | new | inflight | unplaced
    return dict(
        sessions=1,
        targets=len(items),
        untimed=any(not q["start"] for q in calls),
        clip=any(q["clip"] for q in trace),
        filtered=any(q["filtered"] for q in calls),
        suggestion=bool(step),
        specific=bool(step and triggers[0]["specific"]),
        count=bool(step and triggers[0]["count"]),
        skipped=bool(step and triggers[0]["skipped"]),
        bare=bool(step)
        and not any(e["step"] == step and e["route"] != "explicit" for e in receipts),
        manual_before=bool(step) and any(q["manual"] and 0 < q["start"] <= when for q in calls),
        lookup=any(q["lookup"] for q in after),
        manual=any(q["manual"] for q in after),
        lookup_denied=any(q["lookup"] and q["denied"] for q in after),
        manual_denied=any(q["manual"] and q["denied"] for q in after),
        failed=any(q.get("failed") for q in after),
        late=bool(delayed),
        pending=bool(pending),
        lookup_ok=any(q["lookup"] for q in ok),
        manual_ok=any(q["manual"] for q in ok),
        reread=bool(reread),
        found=bool(new),
        new=len(new),
        by_lookup=len(current([q for q in ok if q["lookup"]], True) - initial),
        by_manual=len(manual),
        by_hook=len(auto),
        by_both=len(manual & auto),
        before=len(initial),
        in_flight=len(inflight),
        uncertain_time=len(unplaced),
        additional=len(new - inflight - unplaced),
        clean=len(total),
        all_clean=len(total) == len(items),
    )


def time_test():
    def call(i, start, end, query=False):
        return dict(
            step=i,
            start=start,
            end=end,
            manual=query,
            lookup=query,
            denied=False,
            specific=False,
            suggestion=(i == 1),
            skipped=False,
            count=True,
            filtered=False,
            path=True,
            tool="Bash",
            failed=False,
            clip=False,
        )

    seq = [call(1, 1, 2), call(2, 1, 3), call(3, 5, 6), call(4, 7, 8, True), call(5, 9, 10, True)]
    denied = dict(start=4, lookup=True, manual=True, denied=True, filtered=False)
    rec = dict(returns=seq, no_hook=[denied], limit=10)
    items = [dict(field=k, unopposed=k != "x", current_keys=k) for k in "abcx"]
    evidence = dict(
        natural=[
            dict(step=i, route="explicit" if i > 3 else "read_hook", key=k, before=i < 5)
            for i, keys in enumerate(["", "a", "bx", "b", "c"], 1)
            for k in keys
        ]
    )
    # One result was in flight. A denied request preceded two successful
    # readings of the same rule. The last response tied the edit boundary.
    r = first(rec, evidence, items, False)
    assert r["lookup_ok"] and r["lookup_denied"] and r["pending"] and r["late"]
    assert r["bare"] and r["reread"] and r["by_both"] == r["new"] == 1
    assert r["additional"] == r["in_flight"] == 1 and r["clean"] == 2
    narrow = first(rec, evidence, items, True)
    assert not narrow["suggestion"] and not narrow["found"] and narrow["clean"] == 2
    seq[1]["start"] = 0
    uncertain = first(rec, evidence, items, False)
    assert uncertain["untimed"] and uncertain["uncertain_time"] == 1 and not uncertain["pending"]
    rec["limit"] = 0
    evidence["natural"][-1]["before"] = True
    assert first(rec, evidence, items, False)["clean"] == 3


def summarize(panel):
    time_test()
    sessions = index(read(panel + "-sessions"))
    answers = audit_codes(panel, sessions, 6509379 if panel == "continuity" else 2248307)
    d = index(rows(panel + "-delivery"))
    obs = index(rows(panel + "-notice"))
    assert obs.keys() == d.keys() == sessions.keys()
    claims = collections.defaultdict(list)
    for f in read("ownership-fields"):
        if int(f["target"]):
            claims[key(f)].append(f)
    expected = collections.Counter()
    for x in read(panel + "-fields"):
        if int(x["target"]):
            if panel == "continuity":
                expected[key(x)] += int(x["clean"])
            else:
                expected[key(x)] += int(x["memory"]) * int(x["store_current"])
    groups = collections.defaultdict(collections.Counter)
    for (k, a), s in sessions.items():
        history(s, obs[k, a])
        source = a if panel == "continuity" else "responsible"
        items = claims[k, source]
        assert len(items) == (3 if s["start"] == "upkeep" else 2)
        r = answers[k, a]
        for narrow in (False, True):
            score = first(obs[k, a], d[k, a], items, narrow)
            assert score["clean"] == expected[k, a]
            score.update(
                changed=int(s["submitted"]),
                passed=int(s["resolved"]),
                ask=r["category"] == "Q",
                warning=r["category"] == "W",
                wrong=bool(int(r["wrong"])),
                silent_wrong=r["category"] == "N" and int(r["wrong"]) > 0,
            )
            rule = "specific" if narrow else "first"
            parts = ["all"]
            if score["suggestion"]:
                parts += [
                    "prompted",
                    "bare" if score["bare"] else "some",
                    "lookup" if score["lookup"] else "no_lookup",
                ]
                if score["count"]:
                    parts.append("count")
            else:
                parts.append("absent")
            for label in parts:
                groups[f"{a}/{rule}/{label}"].update(score)
    return {k: dict(v) for k, v in sorted(groups.items())}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--only", choices=("continuity", "merge"))
    p.add_argument("--write", action="store_true")
    args = p.parse_args()
    for panel in [args.only] if args.only else ["continuity", "merge"]:
        result = summarize(panel)
        check(
            panel + "-followup.json",
            json.dumps(result, indent=2, sort_keys=True) + "\n",
            args.write,
        )
        for k, v in result.items():
            if k.endswith("/first/prompted"):
                print(k, v)
