"""K follow-up: compare end-to-end behavior and trace exact inherited evidence."""

from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from statistics import mean

from .continuity import ARMS, FRAME, inputs, inventory, order, submitted, writer
from .effects import DEST, UNITS, costs, data, lines_of, write_summary
from .history import digest
from .score import get, lines, project, table
from .statistics import contrast
from .transfer import text_receipts


def key(r):
    return r["id"], r["arm"]


def index(rows):
    out = {key(r): r for r in rows}
    assert len(out) == len(rows)
    return out


def assess(parent, row, arm, path, claims, writer_info):
    k = row["id"]
    c, _, text, seal, head = inputs(k)
    req = get(path / "request.json")
    place, session = writer(parent, row, arm)
    assert head == req["head"] and req["prompt"] == text
    assert all(req[name] == value for name, value in seal.items())
    assert req["writer"] == session == writer_info["session_hash"]
    assert req["store"] == submitted(place / "carry" / "replica")
    assert req["model"] == "opus" and req["arm"] == arm and req["start"] == row["start"]
    active = {m["key"]: m["reason"] for m in claims["claims"] if m["action"] != "removed"}
    record = project(c, path)
    ledger = record["ledger"]
    ledger.update(
        start=row["start"],
        seal=req["seal"],
        prompt_hash=digest(text),
        writer=session,
        replica=req["store"],
    )
    events = text_receipts(path, active)
    if ledger["submitted"] and not ledger["timed"]:
        for event in events:
            event["before"] = None
    delivery = dict(
        id=k, arm=arm, routes=[d["deliveries"] for d in record["receipts"]], natural=events
    )
    obs = dict(id=k, arm=arm, observations=record["verdict"]["observations"])
    return ledger, record["decisions"], delivery, obs


def grade_all(parent):
    claims = index(lines_of("ownership-claims"))
    w = index(data("ownership-writers"))
    tasks = list(inventory(parent / "continuity"))

    def one(trial):
        row, a, path = trial
        token = (row["id"], a)
        return assess(parent, row, a, path, claims[token], w[token])

    with ThreadPoolExecutor(max_workers=2) as pool:
        values = list(pool.map(one, tasks))
    assert values
    table(DEST / "continuity-sessions.csv", [r[0] for r in values])
    table(DEST / "continuity-decisions.csv", [d for r in values for d in r[1]])
    lines(DEST / "continuity-delivery.jsonl", [r[2] for r in values])
    lines(DEST / "continuity-observations.jsonl", [r[3] for r in values])
    print("Graded", len(values), "sessions.")


def summarize_field(row, up, trace):
    assert int(up["field"]) == int(row["order"]) and up["name"] == row["name"]
    assert up["expired"] == row["expired"] and up["revised"] == row["revised"]
    current = set(up["current_keys"].split("|")) - {""}
    old = set(up["obsolete_keys"].split("|")) - {""}
    early = [r for r in trace["natural"] if r["before"]]
    current_steps = [r for r in early if r["key"] in current]
    prior_steps = [r for r in early if r["key"] in old]
    routes = sorted({r["route"] for r in current_steps})
    prior_routes = sorted({r["route"] for r in prior_steps})
    first = min((r["step"] for r in current_steps), default=None)
    lead = "|".join(sorted({r["route"] for r in current_steps if r["step"] == first}))
    assert int(up["current"]) == bool(current) and int(up["obsolete"]) == bool(old)
    old_ans = bool(int(row["revised"]) and row["observed"] == row["old"])
    return dict(
        id=row["id"],
        arm=row["arm"],
        start=up["start"],
        field=row["order"],
        name=row["name"],
        **{
            k: int(up[k])
            for k in (
                "expired",
                "revised",
                "target",
                "current",
                "unopposed",
                "conflict",
                "invalid",
                "obsolete",
                "incomplete",
                "got_hook",
                "got_lookup",
                "anchored",
                "cited",
            )
        },
        heard=int(bool(current_steps)),
        clean=int(bool(current_steps) and int(up["unopposed"])),
        old_returned=int(bool(prior_steps)),
        routes="|".join(routes),
        old_routes="|".join(prior_routes),
        first_step=first,
        first_route=lead,
        correct=int(row["correct"]),
        obsolete_answer=int(old_ans),
        seen_and_correct=int(bool(current_steps) and int(up["unopposed"]) and int(row["correct"])),
    )


def outcome(row, reader, w):
    def rate(feature, filter_field=None):
        return mean(q[feature] for q in row if not filter_field or q[filter_field])

    target = next(q for q in row if q["expired"] and q["revised"])
    fields = {
        "target_coverage": "unopposed",
        "target_receipt": "clean",
        "target_success": "correct",
        "target_chain": "seen_and_correct",
        "target_obsolete": "obsolete_answer",
    }
    return dict(
        id=reader["id"],
        arm=reader["arm"],
        start=reader["start"],
        domain=reader["domain"],
        resolved=int(reader["resolved"]),
        validated=int(w["pass_intake"]),
        both=int(reader["resolved"]) * int(w["pass_intake"]),
        expired=rate("correct", "expired"),
        revised=rate("correct", "revised"),
        corrected_expiry=target["correct"],
        old_expiry=target["obsolete_answer"],
        fraction=rate("correct"),
        **{k: rate(v, "target") for k, v in fields.items()},
    )


def comparison(jobs, readers, writers, keys):
    def pair(by):
        return [(by[k, "named"], by[k, "routine"]) for k in keys]

    pairs = pair(jobs)
    sides = {}
    for a in ARMS:
        whole = [jobs[k, a] for k in keys]
        sides[a] = dict(
            count=len(whole),
            complete=sum(r["resolved"] for r in whole),
            both=sum(r["both"] for r in whole),
            validated=sum(r["validated"] for r in whole),
        )
    matrix = Counter(f"{r['resolved']}{n['resolved']}" for n, r in pairs)
    records = dict(
        n=len(keys), arms=sides, transition={s: matrix[s] for s in ("00", "01", "10", "11")}
    )
    if len(keys) < 2:
        return records
    for field in (
        "resolved",
        "both",
        "validated",
        "fraction",
        "expired",
        "revised",
        "corrected_expiry",
        "old_expiry",
        "target_coverage",
        "target_receipt",
        "target_success",
        "target_chain",
        "target_obsolete",
    ):
        records[field] = contrast(
            [(a[field], b[field]) for a, b in pairs], groups=[FRAME[k]["domain"] for k in keys]
        )
    total = {k: {u: int(readers[k][u]) + int(writers[k][u]) for u in UNITS} for k in readers}
    records["costs"] = {
        name: costs(pair(block))
        for name, block in [("writer", writers), ("reader", readers), ("combined", total)]
    }
    return records


def scheduled_range(all_rows):
    lo = hi = 0
    for k in FRAME:
        r = all_rows.get((k, "routine"), {}).get("resolved")
        n = all_rows.get((k, "named"), {}).get("resolved")
        lo += (n or 0) - (1 if r is None else r)
        hi += (1 if n is None else n) - (r or 0)
    return [lo / len(FRAME), hi / len(FRAME)]


def main():
    uses = index(data("continuity-sessions"))
    events = index(lines_of("continuity-delivery"))
    w = index(data("ownership-writers"))
    decisions = data("continuity-decisions")
    prior = {(r["id"], r["arm"], r["field"]): r for r in data("ownership-fields")}
    fields = [
        summarize_field(r, prior[r["id"], r["arm"], r["order"]], events[key(r)]) for r in decisions
    ]
    assert len(fields) == 6 * len(uses)
    jobs = {}
    for h, ledger in uses.items():
        subset = [r for r in fields if key(r) == h]
        assert [int(r["field"]) for r in subset] == list(range(6))
        jobs[h] = outcome(subset, ledger, w[h])
    ordered = [r["id"] for r in order() if all((r["id"], a) in uses for a in ARMS)]
    for k in ordered:
        for col in ("head", "seal", "prompt_hash", "model", "logged", "client", "start"):
            assert len({uses[k, a][col] for a in ARMS}) == 1
    effects = []
    for k in ordered:
        effects.append(
            dict(
                id=k,
                question="K+",
                domain=FRAME[k]["domain"],
                start=jobs[k, "named"]["start"],
                measure="resolved",
                treatment="named",
                comparator="routine",
                identical=0,
                delta=jobs[k, "named"]["resolved"] - jobs[k, "routine"]["resolved"],
            )
        )
    result = dict(sessions=len(uses), bounds=scheduled_range(jobs), missing=128 - len(uses))
    for option in ("all", "capture", "upkeep"):
        ids = [k for k in ordered if option == "all" or jobs[k, "named"]["start"] == option]
        result[option] = comparison(jobs, uses, w, ids)
    table(DEST / "continuity-fields.csv", fields)
    table(DEST / "continuity-jobs.csv", jobs.values())
    table(DEST / "continuity-effects.csv", effects)
    write_summary("continuity-results", result)
    print("Pairs", len(ordered), result["all"].get("resolved", result["bounds"]))


if __name__ == "__main__":
    main()
