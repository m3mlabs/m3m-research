"""Recount delivery over whole reads, line ranges and direct lookups in K."""

import argparse
import hashlib
import json
import statistics
from collections import defaultdict

from threads import P, check, read, rows
from writers import ARMS

SOURCES = ("schema", "exporter")
CLIENTS = ("codex", "claude-code")
CASES = {
    "whole": (None, None),
    "repeat": ("again", "again"),
    "range": ("6", "3"),
    "halves": ("3", "3"),
    "thirds": ("2", "3"),
    "single": ("1", "1"),
    "plain": ("lookup", "lookup"),
}


def key(r):
    return r["id"], r["arm"]


def digest(x):
    return hashlib.sha256(json.dumps(x, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def verify(rec, original, claims, script):
    expected = digest([original, claims, rec["cli"], script])
    assert rec["inputs"] == expected
    assert set(rec["files"]) == set(SOURCES)
    diffs = []
    for name, length in zip(SOURCES, [6, 3]):
        vals = rec["files"][name]
        base = original["probes"][name]
        assert vals["codex"]["initial"]["keys"] == base["hook"]
        assert vals["codex"]["initial"]["digest"] == base["hook_hash"]
        assert set(vals) == {"lookup", *CLIENTS}
        diffs.append(vals["codex"] != vals["claude-code"])
        for client in CLIENTS:
            whole = vals[client]["initial"]
            assert len(vals[client]["again"]) == 1
            assert vals[client]["again"][0]["source"] == whole["source"]
            tests = [whole, vals["lookup"]]
            chars = set()
            for opt, results in vals[client].items():
                if opt == "initial":
                    continue
                tests.extend(results)
                if opt == "again":
                    continue
                assert len(results) * int(opt) == length
                chars.add(sum(v["source"] for v in results))
            assert len(chars) == 1 and 0 < chars.pop() <= whole["source"]
            for out in tests:
                assert set(out["keys"]) <= claims.keys()
                assert out["keys"] == sorted(set(out["keys"]))
                assert len(out["digest"]) == 64
                assert out["chars"] >= 0 and (out["chars"] or not out["keys"])
                assert not out["count_only"] or not out["keys"]
    return sum(diffs)


def seen(records):
    return {k for r in records for k in r["keys"]}


def chose(seq, field):
    return bool(seq.intersection(field.split("|")))


def score(files, client, case, fields):
    first = [files[name][client]["initial"] for name in SOURCES]
    more = []
    for name, kind in zip(SOURCES, CASES[case]):
        group = files[name]
        if kind == "lookup":
            more.append(group["lookup"])
        elif kind:
            more.extend(group[client][kind])
    keep = set()
    old = set()
    candidates = seen(first + more)
    for r in fields:
        if int(r["unopposed"]) and chose(candidates, r["current_keys"]):
            keep.add(r["field"])
        if chose(candidates, r["obsolete_keys"]):
            old.add(r["field"])
    available = {r["field"] for r in fields if int(r["got_lookup"])}
    initial = {r["field"] for r in fields if int(r["got_hook"])}
    if client == "codex" and case == "whole":
        assert initial == keep
    return dict(
        targets=len(fields),
        current=len(keep),
        missed=len(available - keep),
        other=len(keep - available),
        old=len(old),
        complete=int(len(keep) == len(fields)),
        one=int(bool(keep)),
        extra_chars=sum(r["chars"] for r in more),
        source_chars=sum(r["source"] for r in more),
        initial_chars=sum(r["chars"] for r in first),
        suggestion=int(any(r["suggested"] for r in first)),
        only_count=int(any(r["count_only"] for r in first)),
        follow=len(more),
    )


def summarize(group):
    n = len(group)
    out = {k: sum(r[k] for r in group) for k in group[0]}
    assert len({r["follow"] for r in group}) == 1
    out["calls"] = out.pop("follow") // n
    out["median_extra"] = statistics.median(r["extra_chars"] for r in group)
    return dict(n=n, **out)


def density(groups):
    # Descriptive size check added after observing the initial and partial replay rates.
    # Count the literal text once per store. This is not an emulator of the renderer.
    out = {}
    for k, sizes in sorted(groups.items()):
        out["/".join(k)] = dict(
            n=len(sizes),
            median=statistics.median(sizes),
            exceeds=sum(v > 2000 for v in sizes),
            empty=sizes.count(0),
        )
    return out


def results(inputs, sample=False):
    originals = {key(r): r for r in rows("ownership-probes")}
    hints = {
        key(r): {m["key"]: m["reason"] for m in r["claims"] if m["action"] != "removed"}
        for r in rows("ownership-claims")
    }
    script = hashlib.sha256((P.parent / "paper_lab/read_width.py").read_bytes()).hexdigest()
    if not sample:
        assert len(inputs) == len(originals) == len(hints) == 192
        assert [key(r) for r in inputs] == list(originals)
    assert len({r["cli"] for r in inputs}) == 1
    fields = defaultdict(list)
    for f in read("ownership-fields"):
        if int(f["target"]):
            fields[key(f)].append(f)
    groups = defaultdict(list)
    sizes = defaultdict(list)
    diffs = 0
    for rec in inputs:
        k = key(rec)
        original = originals[k]
        assert len(fields[k]) == (2 if original["start"] == "capture" else 3)
        schema = {hints[k][j] for j in original["probes"]["schema"]["lookup"]}
        for group in ("all", original["start"]):
            sizes[rec["arm"], group].append(sum(map(len, schema)))
        diffs += verify(rec, original, hints[k], script)
        for client in CLIENTS:
            for case in CASES:
                q = score(rec["files"], client, case, fields[k])
                for group in ("all", original["start"]):
                    groups[(client, rec["arm"], group, case)].append(q)
    return dict(
        stores=len(inputs),
        schema=density(sizes),
        cli=inputs[0]["cli"],
        adapter_differences=diffs,
        counts={"/".join(k): summarize(g) for k, g in groups.items()},
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    opts = parser.parse_args()
    out = results(rows("read-width"))
    check("read-width-results.json", json.dumps(out, indent=2, sort_keys=True) + "\n", opts.write)
    print(
        out["stores"], "restored stores,", out["adapter_differences"], "file comparisons differed"
    )
    for arm in ARMS:
        seq = [out["counts"]["claude-code/" + arm + "/all/" + case] for case in CASES]
        print(arm, "coverage", [q["current"] for q in seq], "obsolete", [q["old"] for q in seq])
