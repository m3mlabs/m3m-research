"""What an upstream worker actually left. No downstream outcome is needed to code a record."""

import argparse

from .design import plan
from .effects import DEST, bundle, costs, data, lines_of, operational, write_summary
from .history import FIELDS, archive, reasons, sources
from .score import table
from .statistics import contrast, exact
from .workscore import card, refmark

FRAME = {c["id"]: c for c in plan() if c["lapse"]}
TYPES = "COX?."
ASPECTS = (
    "current",
    "obsolete",
    "invalid",
    "incomplete",
    "conflict",
    "unopposed",
    "cited",
    "anchored",
    "exporter",
    "survives",
    "new_text",
)


def labels(prefix, cards, complete):
    status = {}
    for file in sorted((DEST / "claims").glob(prefix + "-*.tsv")):
        for line in file.read_text().splitlines():
            number, mask, reason = line.split("\t")
            n = int(number)
            assert 1 <= n <= len(cards) and len(mask) == 6 and set(mask) <= set(TYPES)
            key = cards[n - 1]["key"]
            assert len(reason) > 10 and key not in status
            for letter, field in zip(mask, cards[n - 1]["fields"], strict=True):
                assert letter != "O" or field["outdated"]
            status[key] = dict(index=n, key=key, mask=mask, reason=reason)
    if complete:
        assert {r["key"] for r in cards} == set(status)
    return status


def show(n, row):
    print(n, row["domain"], "/".join(row["account"]))
    sites = " ".join(
        s["path"] + ("" if s["whole"] else f":{s['start']}-{s['end']}") for s in row["sites"]
    )
    print(sites, "=>", ",".join(str(j + 1) for j in row["schema"]))
    print(row["reason"])
    for i, f in enumerate(row["fields"], 1):
        out = f["outdated"]
        print(i, f["output"], f["source"], f["ref"], f["rule"], ("OLD " + out) if out else "")


def codes(c, m, status):
    """Existing seed text is scored by version, even if its general advice is still sound."""
    if m["seed"] is not None:
        j = m["seed"]
        assert m["reason"] == reasons(c, 0)[j]
        return "." * j + ("O" if j in c["changed"] else "C") + "." * (5 - j)
    return status[m["key"]]["mask"]


def claim_fields(c, ident, notes, status):
    active = [m for m in notes if m["action"] != "removed"]
    masks = {m["key"]: codes(c, m, status) for m in active}
    available = set().union(*sources(c))
    if any(
        m["sites"] and any(s["path"].startswith("worklog/") for s in m["sites"]) for m in active
    ):
        available |= set(archive(c))
    for j, f in enumerate(FIELDS[c["domain"]]):
        pools = {k: [m for m in active if masks[m["key"]][j] == k] for k in TYPES}
        good, old, invalid, partial = (pools[k] for k in "COX?")
        conflict = bool(good and (old or invalid))
        yield dict(
            **ident,
            field=j,
            name=f.key,
            expired=int(c["levels"][j] == "handover"),
            revised=int(j in c["changed"]),
            current=int(bool(good)),
            obsolete=int(bool(old)),
            invalid=int(bool(invalid)),
            incomplete=int(bool(partial)),
            conflict=int(conflict),
            unopposed=int(bool(good) and not conflict),
            cited=int(any(j in m["refs"] for m in good)),
            anchored=int(any(j in m["schema"] for m in good)),
            exporter=int(any(m["exporter"] for m in good)),
            survives=int(any(s["path"] in available for m in good for s in m["sites"])),
            new_text=int(any(m["rewritten"] for m in good)),
            current_keys="|".join(sorted({m["key"] for m in good})),
            obsolete_keys="|".join(sorted({m["key"] for m in old})),
            new_keys="|".join(sorted({m["key"] for m in good if m["rewritten"]})),
        )


def opportunities(rows):
    n = len(rows)
    out = dict(n=n, total_fields=n * 6)
    for k in [
        "pass_intake",
        "original_exporter",
        "original_tests",
        "tests_added",
        "implemented",
        "revised_text",
        "changed",
        "identical",
        "writes",
        "added",
        "removed",
        "edited",
        "disappearing",
        "anchored",
        "cited",
        "current",
        "obsolete",
        "new_text",
        "conflict",
        "all_fields",
        "both_expired",
        "any_expired",
        "any_revised",
        "all_revised",
        "without_old",
        "old_with_intake",
        "valid_and_all",
    ]:
        num = sum(int(r[k]) > 0 for r in rows)
        out[k] = dict(positive=num, interval=exact(num, n))
        if not num:
            out[k]["one_sided_upper"] = 1 - 0.05 ** (1 / n)
    out["commands"] = operational(rows)
    return out


def evidence(rows):
    out = {}
    for name, test in [
        ("all", lambda r: True),
        ("changed", lambda r: r["revised"]),
        ("unchanged", lambda r: not r["revised"]),
        ("expired", lambda r: r["expired"]),
        ("retained", lambda r: not r["expired"]),
        ("expired_changed", lambda r: r["expired"] and r["revised"]),
    ]:
        sub = [r for r in rows if test(r)]
        out[name] = dict(n=len(sub), **{k: sum(d[k] for d in sub) for k in ASPECTS})
    return out


def group(prefix):
    cards = lines_of(prefix + "-cards")
    assert [r["key"] for r in cards] == sorted({r["key"] for r in cards})
    assessed = labels(prefix, cards, True)
    items = {(v["id"], v["start"]): v for v in data(prefix + "-writers")}
    entries = lines_of(prefix + "-claims")
    assert len(entries) == len(items)
    fields = []
    sessions = []
    base = {}
    for row in entries:
        k, start = row["id"], row["start"]
        c = FRAME[k]
        writer = items.pop((k, start))
        assert row["model"] == writer["model"]
        records = row["claims"]
        active = [m for m in records if m["action"] != "removed"]
        for m in active:
            assert m["key"] == refmark((k, m["reason"], m["sites"]))
            if m["seed"] is None:
                assert refmark(cards[assessed[m["key"]]["index"] - 1]) == refmark(card(c, m))
        if int(writer["identical"]):
            assert all(m["action"] == "retained" for m in records)
            assert len(active) == (6 if start == "upkeep" else 0)
        ident = dict(id=k, start=start, model=row["model"])
        marks = list(claim_fields(c, ident, records, assessed))
        fields.extend(marks)
        agg = {a: sum(r[a] for r in marks) for a in ASPECTS}
        expired = sum(r["unopposed"] * r["expired"] for r in marks)
        revised = sum(r["unopposed"] * r["revised"] for r in marks)
        n_pass = int(writer["pass_intake"])
        rowout = dict(
            **writer,
            **agg,
            distinct=len(active),
            disappearing=sum(m["missing"] > 0 for m in active),
            all_fields=int(agg["unopposed"] == 6),
            both_expired=int(expired == 2),
            any_expired=int(expired > 0),
            any_revised=int(revised > 0),
            all_revised=int(revised == 3),
            without_old=int(agg["obsolete"] == 0),
            old_with_intake=int(n_pass and agg["obsolete"] > 0),
            valid_and_all=int(n_pass and agg["unopposed"] == 6),
        )
        sessions.append(rowout)
        base[k, start] = rowout
    assert not items
    if prefix == "handoff":
        assert len(sessions) == 128
    if assessed:
        table(DEST / f"{prefix}-labels.csv", sorted(assessed.values(), key=lambda x: x["index"]))
    table(DEST / f"{prefix}-inventory.csv", sessions)
    table(DEST / f"{prefix}-fields.csv", fields)
    stats = {}
    for start, z in bundle(sessions, lambda r: r["start"]).items():
        stats[start] = dict(
            writers=opportunities(z), fields=evidence([r for r in fields if r["start"] == start])
        )
    if prefix == "handoff":
        pairs = [(base[k, "upkeep"], base[k, "capture"]) for k in FRAME]
        stats["cost_upkeep_minus_capture"] = costs(pairs)
        contextual = [
            "pass_intake",
            "changed",
            "all_fields",
            "both_expired",
            "any_revised",
            "all_revised",
        ]
        stats["differences"] = {
            key: contrast([(int(a[key]), int(b[key])) for a, b in pairs]) for key in contextual
        }
    else:
        main = {r["id"]: r for r in data("handoff-inventory") if r["start"] == "capture"}
        chosen = [(v, main[k]) for (k, s), v in base.items() if s == "capture"]
        if len(chosen) > 1:
            stats["matched"] = {
                key: contrast([(int(a[key]), int(b[key])) for a, b in chosen])
                for key in [
                    "pass_intake",
                    "changed",
                    "all_fields",
                    "both_expired",
                    "any_expired",
                    "any_revised",
                    "all_revised",
                ]
            }
    write_summary(prefix + "-quality", stats)
    print("Adjudicated", len(assessed), "new claims across", len(sessions), "sessions")


def received():
    """Pair accuracy with complete-text delivery for actually run readers of the post-work state."""
    fs = data("handoff-fields")
    acts = {(s["id"], s["start"]): s["claims"] for s in lines_of("handoff-claims")}
    scored = {(d["id"], d["arm"], d["order"]): d for d in data("handoff-decisions")}
    receipts = {(s["id"], s["arm"]): s["natural"] for s in lines_of("handoff-delivery")}
    out = []
    for x in fs:
        k, start = x["id"], x["start"]
        arm = start + "_carry"
        if (k, arm) not in receipts:
            assert not int(x["new_text"])
            continue
        active = {m["key"]: m for m in acts[k, start] if m["action"] != "removed"}
        seen = receipts[k, arm]
        a = scored[k, arm, x["field"]]
        b = scored[k, start + "_bypass", x["field"]]
        feature = {}
        for g in ["current", "obsolete", "new"]:
            keys = set(filter(None, x[g + "_keys"].split("|")))
            keys.update(refmark(active[h]["reason"]) for h in list(keys))
            early = [p for p in seen if p["key"] in keys and p["before"] is True]
            feature[g + "_seen"] = int(bool(early))
            feature[g + "_any"] = int(any(p["key"] in keys for p in seen))
            feature[g + "_routes"] = "|".join(sorted({p["route"] for p in early}))
        out.append(dict(**x, **feature, carry=int(a["correct"]), bypass=int(b["correct"])))
    table(DEST / "handoff-seen.csv", out)
    print("Matched", len(out), "actual field pairs")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["progress", "show", "score", "receipt"])
    p.add_argument("indices", nargs="*", type=int)
    p.add_argument("--prefix", choices=["handoff", "additional", "ownership"], default="handoff")
    a = p.parse_args()
    if a.prefix == "ownership" and a.action in ("score", "receipt"):
        p.error("Use paper_lab.owner_results for ownership scoring")
    if a.action == "score":
        group(a.prefix)
    elif a.action == "receipt":
        received()
    else:
        cards = lines_of(a.prefix + "-cards")
        if a.action == "show":
            for n in a.indices:
                assert 0 < n <= len(cards)
                show(n, cards[n - 1])
        else:
            status = labels(a.prefix, cards, False)
            print("Labeled", len(status), "of", len(cards))
            print("Next", [i for i, r in enumerate(cards, 1) if r["key"] not in status][:10])


if __name__ == "__main__":
    main()
