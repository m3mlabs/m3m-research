"""Audit the independently recreated single-registration checks at issue-selected files."""

import argparse
from collections import Counter

if __package__:
    from . import writer_reach as search
else:
    import writer_reach as search


P, read = search.P, search.read
CHANNELS = ("read", "lookup", "full", "opening", "mention")


def clean(cell):
    return {k: cell[k] for k in ("path", "start", "end", "sha")}


def panel():
    strict = {
        search.key(r): r["evidence"] for r in read(P / "author-cases.csv") if int(r["strict"])
    }
    pairs = {
        search.key(r): r
        for r in read(P / "author-paths.csv")
        if int(r["chosen_issue_lookup"]) or search.key(r) in strict
    }
    assert len(pairs) == 604 and Counter(strict.values()) == dict(preserve=193, revise=15)
    cells = {r["id"]: r["cells"] for r in read(P / "issue-locations.jsonl")}
    out = []
    for g in read(P / "author-replay.jsonl"):
        for w in g["writers"]:
            old = w["id"]
            slot = w["slot"]
            saved = w["chosen"]
            for later in g["readers"]:
                k = later["id"]
                pair = k, old
                if pair not in pairs:
                    continue
                d = pairs.pop(pair)
                assert saved["saved"] and d["chosen_saved"] == "1"
                record = saved["registered"][0]
                path = record.rsplit(":", 1)[0]
                prev = later["chosen"]
                sites = cells[k]
                probes = []
                assert len(prev["issue"]) == len(sites)
                for i, hit in enumerate(prev["issue"]):
                    routes = {z: int(slot in hit[z]) for z in CHANNELS}
                    if any(routes[z] for z in ("read", "lookup", "full")):
                        probes.append(dict(index=i, cell=clean(sites[i]), original=routes))
                for t in ("read", "lookup", "full"):
                    assert int(d["chosen_issue_" + t]) == sum(p["original"][t] for p in probes)
                out.append(
                    dict(
                        id=k,
                        earlier=old,
                        project=g["project"],
                        reader=later["commit"],
                        slot=slot,
                        reason=saved["tag"],
                        registered=record,
                        previous=prev["states"][slot],
                        strict=strict.get(pair, ""),
                        path=int(any(c["path"] == path for c in sites)),
                        short=int(d["history"]),
                        depth=int(d["depth"] or 0),
                        probes=probes,
                    )
                )
    assert not pairs and len(out) == 604
    return out


def control(cell, size):
    a = cell["start"]
    b = min(size, cell["end"])
    assert 1 <= a <= b <= size
    width = b - a + 1
    if max(a - 1, size - b) < width:
        return None
    pos = 1 if a - 1 >= size - b else size - width + 1
    return dict(cell, start=pos, end=pos + width - 1)


def validate(row):
    assert set(row) == {*CHANNELS, "chars", "reply"}
    assert all(type(row[k]) is int and row[k] in (0, 1) for k in CHANNELS)
    assert search.hash_ok(row["reply"]) and row["chars"] >= 0
    assert row["read"] <= row["mention"]


def flatten(expected, receipts):
    assert len(receipts) == len(expected) == 604
    for t, ob in zip(expected, receipts):
        assert ob["stamp"] == search.digest(search.encode(t)) and ob["binary"] == search.M3M
        assert (ob["id"], ob["earlier"]) == search.key(t)
        assert type(ob["saved"]) is bool
        out = {k: t[k] for k in ("project", "id", "earlier", "strict", "path", "short", "depth")}
        out.update(
            probes=len(t["probes"]),
            original_state=t["previous"]["resolved"],
            original_drift=t["previous"]["drift"],
            saved=int(ob["saved"]),
        )
        for ch in CHANNELS:
            out["old_" + ch] = sum(z["original"][ch] for z in t["probes"])
        actual = ob["probes"]
        if ob["saved"]:
            assert len(actual) == len(t["probes"])
            assert ob["state"] in (
                "resolved",
                "moved",
                "ambiguous",
                "broken",
                "missing",
                "unavailable",
            )
            assert ob["drift"] in (0, 1) and ob["reason"] == t["reason"]
            assert ob["registered"] == t["registered"]
            for r, e in zip(actual, t["probes"]):
                assert r["index"] == e["index"] and r["cell"] == e["cell"]
                assert control(e["cell"], r["size"]) == r["comparison"]
                validate(r["alone"])
                if r["comparison"] is not None:
                    validate(r["far"])
                else:
                    assert r["far"] is None
        else:
            assert not actual
        out.update(
            state=ob.get("state", ""),
            drift=ob.get("drift", ""),
            controls=sum(r["far"] is not None for r in actual),
        )
        for where in ("alone", "far"):
            for channel in CHANNELS:
                out[where + "_" + channel] = sum(
                    r[where][channel] for r in actual if r[where] is not None
                )
        yield out


def main(write):
    expected = panel()
    results = list(flatten(expected, read(P / "local-replies.jsonl")))
    search.emit(P / "local-queries.csv", search.csv_text(results), write)
    assert all(r["probes"] <= 1 for r in results)
    print(
        "Pairs",
        len(results),
        "queries",
        sum(r["probes"] for r in results),
        "controls",
        sum(r["controls"] for r in results),
    )
    print("State", Counter(r["state"] for r in results))
    print(
        "Changed",
        Counter(
            t for r in results if r["saved"] for t in CHANNELS if r["old_" + t] != r["alone_" + t]
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    main(p.parse_args().write)
