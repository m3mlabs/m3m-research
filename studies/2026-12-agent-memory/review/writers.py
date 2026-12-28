"""Independent decoding of active records, target decisions and December probe exposure."""

import argparse
import collections
import csv
import hashlib
import io
import json
import random
import statistics

from verify import PAPER, load, records, report, rows

ARMS = ["routine", "responsible", "named"]
FRAME = {r["id"]: r for r in load("schedule")["assignments"] if r["lapse"]}


def key(r):
    return r["id"], r["start"], r.get("arm", "")


def schedule():
    rng = random.Random(339751)
    batches = []
    for domain in sorted({r["domain"] for r in FRAME.values()}):
        uses = sorted(k for k, r in FRAME.items() if r["domain"] == domain)
        assert len(uses) == 8
        rng.shuffle(uses)
        jobs = list(zip(uses, ["capture"] * 4 + ["upkeep"] * 4))
        rng.shuffle(jobs)
        batches.append(jobs)
    expected = []
    for i, batch in enumerate(zip(*batches), 1):
        group = list(batch)
        rng.shuffle(group)
        for k, s in group:
            arms = ARMS.copy()
            rng.shuffle(arms)
            expected.append(dict(id=k, start=s, arms=arms, round=i))
    assert load("ownership") == expected
    return [(r["id"], r["start"], a) for r in expected for a in r["arms"]]


def index(seq):
    obj = {key(r): r for r in seq}
    assert len(obj) == len(seq)
    return obj


def interpret(panel):
    cards = records(panel + "-cards")
    labels = rows(panel + "-labels") if cards else []
    masks = {r["key"]: r["mask"] for r in labels}
    assert len(masks) == len(labels) == len(cards)
    for j, row in enumerate(labels):
        assert int(row["index"]) == j + 1 and row["key"] == cards[j]["key"]
    coded = {}
    for file in (PAPER / "claims").glob(panel + "-*.tsv"):
        for line in file.read_text().splitlines():
            n, mask, reason = line.split("\t")
            ident = cards[int(n) - 1]["key"]
            assert ident not in coded and set(mask) <= set("COX?.") and len(mask) == 6
            assert labels[int(n) - 1]["reason"] == reason
            coded[ident] = mask
    assert masks == coded
    return masks


def compare(actual, expected):
    assert all(abs(float(actual[k]) - v) < 1e-8 for k, v in expected.items()), (actual, expected)


def grade_control(row, test, truth):
    sample = truth["validators"][row["domain"]]
    asserts = test["observations"]
    assert len(sample) == len(asserts) == int(row["n_checks"])
    misses = sum(
        (kind == "valid") is not reply.get("observed") or bool(reply.get("mutation", True))
        for (kind, _, _), reply in zip(sample, asserts)
    )
    compare(row, dict(failed_checks=misses, pass_intake=int(not misses)))


def active(k, items, masks):
    for note in items:
        if note["action"] == "removed":
            continue
        j = note["seed"]
        code = note["key"]
        assert (
            code
            == hashlib.sha256(
                json.dumps([k, note["reason"], note["sites"]], sort_keys=True).encode()
            ).hexdigest()[:16]
        )
        if j is None:
            mask = masks[code]
        else:
            char = "O" if j in FRAME[k]["changed"] else "C"
            mask = "." * j + char + "." * (5 - j)
        yield note, mask


def called(j, m):
    return any(
        s["path"] == "delivery/contract.py"
        and s["resolved"]
        and (s["whole"] or (s["start"] and s["start"] <= j + 4 <= s["end"]))
        for s in m["sites"]
    )


def verify_field(k, row, live, truth, probes):
    job, start, arm = k
    j = int(row["field"])
    assert row["name"] == truth["fields"][FRAME[job]["domain"]][j]["key"]
    expired = FRAME[job]["levels"][j] == "handover"
    revised = j in FRAME[job]["changed"]

    def pool(char):
        return [m for m, mask in live if mask[j] == char]

    good, old, invalid, incomplete = map(pool, "COX?")
    match = bool(good)
    conflict = match and bool(old or invalid)
    clean = match and not conflict
    expected = dict(
        expired=expired,
        revised=revised,
        current=match,
        obsolete=bool(old),
        invalid=bool(invalid),
        incomplete=bool(incomplete),
        cited=any(j in m["refs"] for m in good),
        anchored=any(called(j, m) for m in good),
        exporter=any(s["path"] == "delivery/outbound.py" for m in good for s in m["sites"]),
        conflict=conflict,
        unopposed=clean,
        new_text=any(m["rewritten"] for m in good),
    )
    for field, group in [
        ("current", good),
        ("obsolete", old),
        ("new", [m for m in good if m["rewritten"]]),
    ]:
        assert row[field + "_keys"] == "|".join(sorted({m["key"] for m in group}))
    if not arm:
        compare(row, expected)
        return
    target = expired if start == "capture" else revised
    expected["target"] = target
    aux = dict(
        id=job,
        start=start,
        arm=arm,
        field=j,
        target=int(target),
        unopposed=int(clean),
        current=int(match),
        obsolete=int(bool(old)),
        conflict=int(conflict),
        linked=int(expected["anchored"]),
        cited=int(expected["cited"]),
    )
    assert set(probes) == {"schema", "exporter"}
    keys = {m["key"] for m, _ in live}
    for route in ("hook", "lookup"):
        seen = set()
        for location in ["schema", "exporter"]:
            selected = set(probes[location][route])
            assert selected <= keys
            seen.update(selected)
            aux[route + "_" + location] = int(clean and any(m["key"] in selected for m in good))
        delivered = any(m["key"] in seen for m in good)
        aux[route + "_old"] = int(any(m["key"] in seen for m in old))
        aux[route + "_current"] = int(delivered)
        aux["got_" + route] = expected["got_" + route] = int(clean and delivered)
    compare(row, expected)
    return aux


def assess(panel):
    ownership = panel == "ownership"
    masks = interpret(panel)
    writers = index(rows(panel + "-writers"))
    claims = index(records(panel + "-claims"))
    tests = index(records(panel + "-intake"))
    assert writers.keys() == claims.keys() == tests.keys()
    if ownership:
        planned = schedule()
        assert list(writers) == planned[: len(writers)]
        probes = index(records(panel + "-probes"))
        assert writers.keys() == probes.keys()
    fields = collections.defaultdict(list)
    for f in rows(panel + "-fields"):
        fields[key(f)].append(f)
    truth = load("behavior-key")
    assert fields.keys() == writers.keys()
    stats = collections.Counter()
    extra = []
    for k, w in writers.items():
        job, start, arm = k
        assert w["domain"] == FRAME[job]["domain"]
        grade_control(w, tests[k], truth)
        live = list(active(job, claims[k]["claims"], masks))
        stats["records"] += len(live)
        assert [int(v["field"]) for v in fields[k]] == list(range(6))
        for r in fields[k]:
            e = verify_field(k, r, live, truth, probes[k]["probes"] if ownership else None)
            if e:
                extra.append(e)
            if int(r["expired" if start == "capture" else "revised"]):
                stats["targets"] += 1
                stats["unopposed"] += int(r["unopposed"])
                stats["obsolete"] += int(r["obsolete"])
    print(panel, len(writers), "sessions,", len(masks), "rated records", dict(stats))
    return extra


def recompute(ledgers, write):
    groups = collections.defaultdict(list)
    for row in ledgers:
        if row["target"]:
            groups[key(row)].append(row)
    titles = list(ledgers[0])[5:]
    jobs = index(rows("ownership-jobs"))
    stored = load("ownership-results")
    summary = {}
    for k, g in groups.items():
        assert len(g) == (2 if k[1] == "capture" else 3)
        by = {v: statistics.mean(r[v] for r in g) for v in titles}
        by["anchored"] = by.pop("linked")
        by["full"] = int(by["got_lookup"] == 1)
        by["potential"] = int(by["unopposed"] > 0)
        compare(jobs[k], {f: v for f, v in by.items() if f in jobs[k]})
        summary[k] = by
    matched = [
        (k, t)
        for k, t, a in schedule()
        if a == ARMS[0] and all((k, t, arm) in groups for arm in ARMS)
    ]
    assert len(matched) == stored["histories"]
    for a, b in zip(ARMS[1:], ARMS[:-1]):

        def delta(k, t):
            return summary[k, t, a]["got_lookup"] - summary[k, t, b]["got_lookup"]

        target = stored["contrasts"][a]["got_lookup"]
        ds = [delta(k, t) for k, t in matched]
        report(a + " vs " + b, ds, 0.025, target)
        for omitted, d in target["leave_out"].items():
            assert (
                abs(
                    statistics.mean(
                        delta(k, t) for k, t in matched if FRAME[k]["domain"] != omitted
                    )
                    - d
                )
                < 1e-9
            )
    for a in ARMS:
        for label in ["all", "capture", "upkeep"]:
            selected = [(k, t, a) for k, t in matched if t == label or label == "all"]
            results = stored["arms"][a][label]
            for field in (
                "got_lookup",
                "got_hook",
                "unopposed",
                "full",
                "obsolete",
                "cited",
                "anchored",
                "potential",
                "conflict",
            ):
                values = [summary[key][field] for key in selected]
                compare(
                    results[field],
                    dict(mean=statistics.mean(values), positive=sum(x > 0 for x in values)),
                )
            vals = [r for r in ledgers if r["target"] and key(r) in selected]
            print(
                a,
                label,
                len(selected),
                "assignments,",
                len(vals),
                "target fields",
                {
                    n: sum(v[n] for v in vals)
                    for n in ("unopposed", "got_lookup", "got_hook", "lookup_old", "hook_old")
                },
            )
    f = io.StringIO()
    w = csv.DictWriter(f, fieldnames=list(ledgers[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(ledgers)
    out = PAPER / "ownership-delivery.csv"
    if write and not out.exists():
        out.write_text(f.getvalue())
    assert out.read_text() == f.getvalue()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--partial", action="store_true")
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()
    assert len(schedule()) == 192
    for name in ("handoff", "additional"):
        assess(name)
    if not args.partial:
        recompute(assess("ownership"), args.write)
