"""Measure claims and links in final December proposals, separate from scored intake work."""

import argparse
import hashlib
import json
import re
from collections import defaultdict

if __package__:
    from .change_review import P, csv_text, emit, encode, read
else:
    from change_review import P, csv_text, emit, encode, read

SCHEMA = "delivery/contract.py"
TARGET = "delivery/outbound.py"


def checksum(key):
    return hashlib.sha256(json.dumps(key, sort_keys=True).encode()).hexdigest()[:16]


def sessions(file):
    return {(r["id"], r["arm"]): r for r in read(P / (file + ".csv"))}


def inspect():
    """Confirm the completeness of the blinded cards before attaching any labels."""
    schedule = json.loads((P / "schedule.json").read_text())["assignments"]
    designs = {x["id"]: x for x in schedule}
    truths = json.loads((P / "behavior-key.json").read_text())["fields"]
    profiles = {x["id"]: x for x in read(P / "implementation-context.jsonl")}
    assert profiles.keys() == designs.keys() and len(profiles) == 192
    for k, c in designs.items():
        q = profiles[k]
        for j, v in enumerate(q["fields"]):
            spec = truths[c["domain"]][j]
            bit = c["bits"][j]
            assert v["rule"] == spec["rules"][bit]
            assert spec["source"] == v["source"] and spec["key"] == v["output"]
            assert v["outdated"] == (spec["rules"][1 - bit] if j in c["changed"] else "")
            assert v["ref"] in q["october"][j] and q["approval"][j].endswith(
                "/" + v["ref"] + ".txt"
            )
            assert q["prior"][j] in q["july"][j]
            assert v["rule"] in q["october"][j] and (v["outdated"] or v["rule"]) in q["july"][j]
    proposals = read(P / "implementation-inventory.jsonl")
    commands = sessions("commands")
    results = sessions("sessions")
    assert (
        len(proposals) == len(results) == 480
        and {(r["id"], r["arm"]) for r in proposals} == results.keys()
    )
    cards = {}
    for row in sorted(proposals, key=lambda r: checksum(["executor", r["id"], r["arm"]])):
        k, a = row["id"], row["arm"]
        c, q = designs[k], profiles[k]
        identity = (k, a)
        run = results[identity]
        r = commands[identity]
        assert row["source"] == run["submission_hash"] and re.fullmatch(
            "[0-9a-f]{64}", row["status"]
        )
        assert row["background"] + len(row["entries"]) == int(run["proposed"])
        supplied = {"old": q["july"], "current": q["october"], "archive": []}[a]
        texts = {e["reason"] for e in row["entries"]}
        assert len(set(supplied) - texts) == int(r["seed_lost"])
        assert len(texts - set(supplied)) == int(r["new"])
        for e in sorted(row["entries"], key=lambda m: m["key"]):
            reason = e["reason"]
            sites = e["sites"]
            assert checksum([k, reason, sites]) == e["key"]
            assert e["schema"] == [
                j
                for j in range(6)
                if any(
                    s["resolved"] and s["path"] == SCHEMA and s["start"] <= 4 + j <= s["end"]
                    for s in sites
                )
            ]
            assert e["original"] == (supplied.index(reason) if reason in supplied else None)
            if e["original"] is None:
                v = dict(
                    key=e["key"],
                    reason=reason,
                    sites=sites,
                    account=q["account"],
                    fields=q["fields"],
                    schema=e["schema"],
                    domain=c["domain"],
                )
                assert cards.setdefault(e["key"], v) == v
    assert list(cards.values()) == read(P / "implementation-cards.jsonl")
    return list(cards.values()), proposals, profiles, designs


def ratings(cards, partial):
    d = {}
    for file in sorted((P / "claims").glob("implementation-*.tsv")):
        for line in file.read_text().splitlines():
            idx, mask, why = line.split("\t")
            n = int(idx)
            assert 1 <= n <= len(cards) and re.fullmatch(r"[COX?.]{6}", mask)
            assert len(why) >= 15 and why.endswith(".")
            q = cards[n - 1]
            assert q["key"] not in d
            assert all(ch != "O" or f["outdated"] for ch, f in zip(mask, q["fields"]))
            d[q["key"]] = dict(index=n, key=q["key"], mask=mask, reason=why)
    if not partial:
        assert len(d) == len(cards)
    return d


def mentions(text, ref):
    return bool(re.search(r"(?<![A-Za-z0-9])" + re.escape(ref) + r"(?![A-Za-z0-9])", text))


def decision(c, a, j, p, proposed, d, record):
    account = p["fields"][j]
    changed = j in c["changed"]
    active = proposed["entries"]
    new = [v for v in active if v["original"] is None]
    inherited = any(e["original"] == j for e in active)
    by = {ch: [e for e in new if d[e["key"]]["mask"][j] == ch] for ch in "COX?"}
    ok, old, wrong, part = (by[x] for x in "COX?")
    outdated = bool(old) or (changed and a == "old" and inherited)
    retained = inherited and (a == "current" or not changed)
    good = retained or bool(ok)
    opposed = outdated or bool(wrong)

    def cites(e):
        return mentions(e["reason"], account["ref"])

    def attached(e):
        return any(s["path"] == p["approval"][j] and s["resolved"] for s in e["sites"])

    def exporter(e):
        return any(s["path"] == TARGET and s["resolved"] for s in e["sites"])

    assert record["name"] == account["output"]
    older_code = changed and str(record["observed"]) == str(record["old"])
    return dict(
        field=j,
        name=account["output"],
        tier=record["tier"],
        revised=int(changed),
        expired=int(record["expired"]),
        code=int(record["correct"]),
        old_code=int(older_code),
        original=int(inherited),
        current=int(good),
        obsolete=int(outdated),
        opposed=int(opposed),
        conflict=int(good and opposed),
        unopposed=int(good and not opposed),
        added=int(bool(ok)),
        old_again=int(bool(old)),
        incorrect=int(bool(wrong)),
        incomplete=int(bool(part)),
        generous=int(bool(ok or part) and not opposed),
        has_ref=int(any(map(cites, new))),
        has_source=int(any(map(attached, new))),
        added_clean=int(bool(ok) and not opposed),
        with_ref=int(any(map(cites, ok))),
        with_source=int(any(map(attached, ok))),
        with_mapping=int(any(j in e["schema"] for e in ok)),
        with_export=int(any(map(exporter, ok))),
        with_both=int(any(j in e["schema"] and exporter(e) for e in ok)),
        with_all=int(
            any(j in e["schema"] and exporter(e) and cites(e) and attached(e) for e in ok)
        ),
        renewed=int(a == "old" and changed and bool(ok) and not opposed),
        stale_after_success=int(bool(record["correct"] == "1") and outdated),
        given_but_wrong=int(bool(ok) and record["correct"] == "0"),
        added_keys="|".join(e["key"] for e in ok),
        obsolete_keys="|".join(e["key"] for e in old),
        partial_keys="|".join(e["key"] for e in part),
        wrong_keys="|".join(e["key"] for e in wrong),
    )


def compute(proposals, profiles, designs, d):
    scores = {(s["id"], s["arm"], int(s["order"])): s for s in read(P / "decisions.csv")}
    assert len(scores) == 2880
    result = sessions("sessions")
    detail, summary = [], []
    for proposed in proposals:
        k, a = proposed["id"], proposed["arm"]
        c = designs[k]
        info = dict(id=k, arm=a, model=result[k, a]["model"], lapse=int(c["lapse"]))
        local = [decision(c, a, j, profiles[k], proposed, d, scores[k, a, j]) for j in range(6)]
        detail.extend(dict(**info, **r) for r in local)
        new = [e for e in proposed["entries"] if e["original"] is None]
        strings = {e["reason"] for e in new}
        valid = [e for e in new if "C" in d[e["key"]]["mask"]]
        values = dict(
            proposals=len(new),
            texts=len(strings),
            wrote=int(bool(new)),
            rules=len(valid),
            any_rule=int(bool(valid)),
            all_rules=int(all(v["added_clean"] for v in local)),
            all_ref=int(all(v["added_clean"] and v["with_ref"] for v in local)),
            all_cited=int(all(v["has_ref"] for v in local)),
            agreement=int(all(v["added_clean"] for v in local if v["tier"] == "handover")),
            any_generous=int(any(v["generous"] for v in local)),
            all_generous=int(all(v["generous"] for v in local)),
            agreement_generous=int(all(v["generous"] for v in local if v["tier"] == "handover")),
            all_attached=int(all(v["has_source"] for v in local)),
            any_correct_after_revision=int(
                any(v["code"] and v["revised"] and v["obsolete"] for v in local)
            ),
            revised_still_old=int(any(v["obsolete"] and v["revised"] for v in local)),
            any_conflict=int(any(v["conflict"] for v in local)),
            any_old=int(any(v["obsolete"] for v in local)),
            clean_revised=int(all(v["renewed"] for v in local if v["revised"])),
            any_new_error=int(any(v["incorrect"] or v["old_again"] for v in local)),
            code_complete=int(result[k, a]["resolved"]),
        )
        summary.append(dict(**info, **values))
    assert sum(s["wrote"] for s in summary) == 227 and sum(s["texts"] for s in summary) == 969
    return summary, detail


def report(summary, detail):
    def agg(xx):
        return dict(
            n=len(xx),
            **{
                k: sum(r[k] for r in xx)
                for k in xx[0]
                if k not in ("lapse", "field") and type(xx[0][k]) is int
            },
        )

    def by(xs):
        g = defaultdict(list)
        for q in xs:
            prefix = q["arm"] + ("-expired" if q["lapse"] else "-full")
            for k in (prefix, prefix + "-" + q["model"]):
                g[k].append(q)
        return {k: agg(v) for k, v in sorted(g.items())}

    return dict(
        jobs=by(summary),
        fields=by(detail),
        revised=by([r for r in detail if r["revised"]]),
        missing=by([r for r in detail if r["expired"]]),
        missing_revision=by([r for r in detail if r["expired"] and r["revised"]]),
    )


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--partial", action="store_true")
    a = p.parse_args()
    cards, proposals, p, c = inspect()
    d = ratings(cards, a.partial)
    print(len(d), "coded of", len(cards), "unique proposals in", len(proposals), "sessions")
    if a.partial:
        assert not a.write
        return
    jobs, fields = compute(proposals, p, c, d)
    labels = sorted(d.values(), key=lambda v: v["index"])
    for name, values in (("jobs", jobs), ("fields", fields), ("labels", labels)):
        emit(P / ("implementation-" + name + ".csv"), csv_text(values), a.write)
    out = report(jobs, fields)
    emit(P / "implementation-results.json", encode(out), a.write)
    print(len(fields), "decisions checked")


if __name__ == "__main__":
    main()
