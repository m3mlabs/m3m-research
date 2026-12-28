"""Handoff efficacy at the store boundary. Pair jobs before aggregating."""

from statistics import mean

from .claims import claim_fields, labels
from .effects import DEST, costs, data, lines_of, results_with_missing, totals, write_summary
from .ownership import ARMS, FRAME, schedule
from .score import table
from .statistics import contrast


def at(probes, kind):
    return {key for info in probes.values() for key in info[kind]}


def evaluate(fields, status):
    start = status["start"]
    market = "expired" if start == "capture" else "revised"
    for f in fields:
        f["target"] = f[market]
        current = set(filter(None, f["current_keys"].split("|")))
        for route in ("hook", "lookup"):
            seen = current & at(status["probes"], route)
            f["got_" + route] = int(f["unopposed"] and bool(seen))
    targets = [f for f in fields if f["target"]]
    assert len(targets) == (2 if start == "capture" else 3)
    summary = {}
    for k in (
        "unopposed",
        "got_hook",
        "got_lookup",
        "obsolete",
        "conflict",
        "invalid",
        "current",
        "cited",
        "anchored",
        "survives",
        "incomplete",
    ):
        summary[k] = mean(f[k] for f in targets)
        summary[k + "_all"] = mean(f[k] for f in fields)
    files = status["files"]
    extra = [r for r in files if r["path"] not in {"delivery/intake.py", "tests/test_intake.py"}]
    return dict(
        **summary,
        full=int(summary["got_lookup"] == 1),
        potential=int(summary["unopposed"] > 0),
        extra_files=len(extra),
        extra_tickets=int(any("1" in r["tickets"] for r in extra)),
        file_tickets=int(any("1" in r["tickets"] for r in files)),
    )


def index(rows):
    val = {(r["id"], r["arm"]): r for r in rows}
    assert len(val) == len(rows)
    return val


def coding():
    cards = lines_of("ownership-cards")
    assigned = labels("ownership", cards, True)
    lookup = index(lines_of("ownership-probes"))
    records = index(lines_of("ownership-claims"))
    writers = index(data("ownership-writers"))
    assert writers.keys() == records.keys() == lookup.keys()
    rows = []
    all_fields = []
    collected = []
    for s in schedule():
        k = s["id"]
        for num, arm in enumerate(s["arms"]):
            item = k, arm
            if item not in writers:
                continue
            w, notes, probes = writers[item], records[item], lookup[item]
            assert int(w["order"]) == num
            assert w["start"] == s["start"] == notes["start"] == probes["start"]
            ident = dict(id=k, start=s["start"], arm=arm)
            fields = list(claim_fields(FRAME[k], ident, notes["claims"], assigned))
            report = evaluate(fields, probes)
            rows.append(dict(**w, **report, reply_ticket=int("1" in w["tickets_in_reply"])))
            all_fields.extend(fields)
            collected.append(item)
    ordering = [(s["id"], m) for s in schedule() for m in s["arms"]]
    assert collected == ordering[: len(collected)]
    assert len(collected) == len(writers)
    table(DEST / "ownership-fields.csv", all_fields)
    table(DEST / "ownership-jobs.csv", rows)
    if assigned:
        table(DEST / "ownership-labels.csv", sorted(assigned.values(), key=lambda r: r["index"]))
    return rows


def estimate(rows):
    by = index(rows)
    keys = [k for k in FRAME if all((k, a) in by for a in ARMS)]
    report = dict(
        sessions=len(rows), histories=len(keys), allocated=len(FRAME), arms={}, contrasts={}
    )
    for arm in ARMS:
        report["arms"][arm] = {}
        for name in ("all", "capture", "upkeep"):
            selected = [by[k, arm] for k in keys if name == "all" or by[k, arm]["start"] == name]
            if not selected:
                continue
            values = totals(selected)
            for outcome in (
                "pass_intake",
                "changed",
                "got_lookup",
                "unopposed",
                "got_hook",
                "obsolete",
                "conflict",
                "cited",
                "anchored",
                "full",
                "potential",
                "got_lookup_all",
                "unopposed_all",
                "obsolete_all",
                "extra_files",
                "file_tickets",
                "extra_tickets",
                "reply_ticket",
                "retention_seen",
                "revisions_seen",
                "denied_memory_write",
                "writes",
            ):
                scores = [float(r[outcome]) for r in selected]
                values[outcome] = dict(mean=mean(scores), positive=sum(x > 0 for x in scores))
            report["arms"][arm][name] = values
    for x, y in (("responsible", "routine"), ("named", "responsible")):
        pairs = [(by[k, x], by[k, y]) for k in keys]
        result = dict(
            missing=results_with_missing(
                len(FRAME), [a["got_lookup"] - b["got_lookup"] for a, b in pairs]
            )
        )
        if len(keys) > 1:
            result["cost"] = costs(pairs)
            for feature in (
                "got_lookup",
                "got_hook",
                "unopposed",
                "pass_intake",
                "full",
                "obsolete",
                "potential",
            ):
                result[feature] = contrast(
                    [(float(a[feature]), float(b[feature])) for a, b in pairs],
                    0.025 if feature == "got_lookup" else 0.05,
                    groups=[FRAME[k]["domain"] for k in keys],
                )
        report["contrasts"][x] = result
    return report


def main():
    report = estimate(coding())
    write_summary("ownership-results", report)
    for name, item in report["contrasts"].items():
        print(name, item.get("got_lookup", item["missing"]))


if __name__ == "__main__":
    main()
