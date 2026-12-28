"""Join the disclosed CLI receipt categories to reviewed proposals and correctness."""

import argparse
from collections import Counter, defaultdict

if __package__:
    from .implementation import P, csv_text, emit, read, sessions
else:
    from implementation import P, csv_text, emit, read, sessions


def process():
    history = {(r["id"], r["arm"]): r for r in read(P / "implementation-inventory.jsonl")}
    commands = sessions("commands")
    activity = sessions("sessions")
    scores = sessions("implementation-jobs")
    fields = defaultdict(list)
    for v in read(P / "implementation-fields.csv"):
        if v["arm"] == "old":
            fields[v["id"]].append(v)
    events = {
        (r["id"], int(r["event"])): r for r in read(P / "evidence-events.csv") if r["arm"] == "old"
    }
    actions = read(P / "revision-actions.jsonl")
    assert len(actions) == 96 and {r["id"] for r in actions} == fields.keys()
    summary = []
    for p in actions:
        k = p["id"]
        key = (k, "old")
        session, job, ledger = activity[key], scores[key], history[key]
        assert p["session"] == session["session_hash"] and p["status"] == ledger["status"]
        seq = [a["event"] for a in p["ack"]] + p["other"]
        assert len(set(seq)) == len(seq)
        assert all(events[k, n]["failed"] == "0" for n in seq)
        records = {q: a["mode"] for a in p["ack"] for q in a["proposed"]}
        assert len(records) == sum(len(a["proposed"]) for a in p["ack"]) == int(job["proposals"])
        assert records.keys() == {q["key"] for q in ledger["entries"] if q["original"] is None}
        counts = Counter(records.values())
        assert set(counts) <= {"link", "replace", "update"}
        assert not counts["replace"] or not counts["update"]
        revised = [v for v in fields[k] if int(v["revised"])]
        assert len(revised) == 3
        dropped = 6 - sum(int(v["original"]) for v in fields[k])
        assert dropped == int(commands[key]["seed_lost"]) == counts["replace"] + counts["update"]
        assert len(p["denied"]) == int(commands[key]["deny_write"])
        assert set(p["denied"]) <= {"update", "replace", "update-help"}
        both = sum(int(v["conflict"]) for v in revised)
        for v in revised:
            if int(v["conflict"]):
                assert int(v["original"]) == 1
                assert all(records[q] == "link" for q in v["added_keys"].split("|"))
        mode = (
            "update"
            if counts["update"]
            else "replace"
            if counts["replace"]
            else "link"
            if counts["link"]
            else "none"
        )
        summary.append(
            dict(
                id=k,
                model=job["model"],
                lapse=job["lapse"],
                mode=mode,
                acknowledged=len(p["ack"]),
                added=counts["link"],
                replaced=counts["replace"],
                updated=counts["update"],
                other=len(p["other"]),
                denied=len(p["denied"]),
                withdrawn=dropped,
                unresolved=sum(int(v["obsolete"]) for v in revised),
                conflicting=both,
                has_conflict=int(bool(both)),
                clean=sum(int(v["renewed"]) for v in revised),
                clean_set=int(job["clean_revised"]),
                passed=int(job["code_complete"]),
            )
        )
    return summary


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--write", action="store_true")
    rows = process()
    totals = Counter()
    for v in rows:
        totals[v["lapse"], v["model"], v["mode"], v["clean_set"], v["has_conflict"]] += 1
    print("lapse, model, verb, replaced all, conflict")
    for k, v in sorted(totals.items()):
        print(*k, v)
    emit(P / "revision-summary.csv", csv_text(rows), a.parse_args().write)


if __name__ == "__main__":
    main()
