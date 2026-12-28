"""Join masked code and Git readings to their sources. Then assess marginal pointer coverage."""

import argparse
import csv
import json
import re
from collections import Counter

if __package__:
    from .citation_history import PAPER, build, read, sha
    from .citation_search import rankings
    from .cited_claims import interpretable
else:
    from citation_history import PAPER, build, read, sha
    from citation_search import rankings
    from cited_claims import interpretable

LIMIT = 16000


def judgments(label, n):
    entries = []
    for f in sorted((PAPER / "returns").glob(label + "-*.tsv")):
        assert f.stem == f"{label}-{len(entries) + 1:04d}"
        for line in f.read_text(encoding="utf-8").splitlines():
            num, status, opposition, loc, note = line.split("\t")
            assert num == str(len(entries) + 1) and re.fullmatch("[DPCNU]", status)
            assert opposition in ("0", "1") and (opposition == "0" or status == "D")
            refs = [] if loc == "-" else loc.split(",")
            assert (refs or status in "NU") and (len(refs) >= 2 or opposition == "0")
            assert len(note) >= 15 and note.endswith(".")
            entries.append((status, int(opposition), refs, note))
    assert len(entries) == n
    return entries


def validate(parts, judgment, name):
    valid = set()
    left = LIMIT
    for sequence, item in enumerate(parts, 1):
        assert re.fullmatch("[0-9a-f]{64}", item["sha"])
        assert re.fullmatch("[0-9a-f]{64}", item["excerpt"])
        assert item["sizes"]
        full = 0
        previous = 0
        for lineno, k in item["sizes"]:
            assert k >= 1 and lineno > previous
            previous = lineno
            if left > full and k > 1:
                valid.add(f"{sequence}.{lineno}")
            full += k
        assert item["seen"] == max(0, min(left, full))
        left -= full
    code, conflict, refs, note = judgment
    assert set(refs) <= valid and len(set(refs)) == len(refs)
    assert parts or code == "N"
    out = dict(
        mark=code,
        conflict=conflict,
        locations=",".join(refs),
        why=note,
        sources=len(parts),
        available=sum(p["seen"] > 0 for p in parts),
        characters=min(LIMIT, LIMIT - left),
        cut=int(left < 0),
    )
    return {name + "_" + k: v for k, v in out.items()}


def ranking_keys(only):
    frame = {d["project"]: [e[0] for e in d["events"]] for d in read("frame")}
    searches = {q["head"]: q for d in read("search") for q in d["queries"] if q["head"] in only}
    assert set(searches) == only
    for cal, _, i, routes, _ in rankings(build()[1], only):
        name = cal["project"]
        revs = frame[name]
        key = revs[i]
        q = searches[key]
        assert q["parent"] == revs[i - 1]
        old = [(j, revs[j]) for j in routes["fusion"][:5]]
        old.sort(key=lambda t: sha("|".join(("substitute", name, key, t[1]))))
        windows = [r for r in q["files"] if r["runs"]]
        yield key, (old, windows, q["parent"])


def reconstructed():
    _, selected = interpretable()
    n = len(selected)
    judgments_by = {k: judgments(k, n) for k in ("code", "git")}
    routes = dict(ranking_keys({r["later"] for r in selected}))
    with (PAPER / "cited-views.jsonl").open(encoding="utf-8") as f:
        cards = [json.loads(line) for line in f]
    with (PAPER / "citation-git.csv").open(encoding="utf-8") as f:
        ranks = {(r["earlier"], r["later"]): r for r in csv.DictReader(f)}
    with (PAPER / "citation-inputs.jsonl").open(encoding="utf-8") as f:
        known = {r["earlier"]: r["old_body"] for r in map(json.loads, f)}
    assert n == len(routes) == len(cards)
    for i, (r, data) in enumerate(zip(selected, cards), 1):
        key = r["later"]
        assert (i, key) == (data["number"], data["review"])
        older, windows, parent = routes[key]
        assert [(z["pos"], z["rev"]) for z in data["git"]] == older
        assert len(windows) == len(data["code"])
        for p, item in zip(windows, data["code"]):
            assert (p["blob"], p["path"]) == (item["sha"], item["path"])
            ids = [n for start, end, _ in p["runs"] for n in range(start, end + 1)]
            assert ids == [a for a, _ in item["sizes"]]
        for item in data["git"]:
            ids = [a for a, _ in item["sizes"]]
            assert ids == list(range(1, len(ids) + 1))
            if item["rev"] in known:
                assert item["sha"] == known[item["rev"]]
        summary = dict(
            number=i,
            index=r["index"],
            project=r["project"],
            earlier=r["earlier"],
            parent=parent,
            later=key,
            grade=r["grade"],
            source=r["origin_code"],
            fate=r["fate_code"],
            note=r["origin_note"],
        )
        for k in judgments_by:
            summary.update(validate(data[k], judgments_by[k][i - 1], k))
        query = ranks[r["earlier"], key]
        found = r["earlier"] in {x[1] for x in older}
        assert found == (0 < int(query["fusion"]) <= 5)
        direct = "D" in {summary[k + "_mark"] for k in judgments_by}
        alternate = any(summary[k + "_mark"] in "DP" for k in judgments_by)
        partial = int(query["partial"])
        gap = int(any([partial, summary["code_cut"], summary["git_cut"]]))
        summary.update(
            limit=partial,
            clipped_or_limited=gap,
            empty=int(not windows),
            fusion=int(query["fusion"]),
            history=int(query["history"]),
            within=int(query["within"]),
            attribution=int(query["nearby"]),
            union5=int(query["union5"]),
            shared=int(query["common"]),
            shared_code=int(query["common_code"]),
            shortlisted=int(found),
            either=int(direct),
            ordinary=int(direct or found),
            generous=int(alternate or found),
        )
        yield summary


def enrich(base):
    with (PAPER / "citation-routes.csv").open(encoding="utf-8") as f:
        ledger = {int(d["index"]): d for d in csv.DictReader(f) if d["index"] != "0"}
    assert len(ledger) == 768
    for b in base:
        route = ledger[b["index"]]
        for k in (
            "earlier",
            "later",
            "grade",
            "fusion",
            "within",
            "history",
            "shared",
            "shared_code",
        ):
            assert str(b[k]) == route[k]
        fields = {
            k: int(route[k])
            for k in (
                "saved",
                "checked",
                "unknown",
                "rank_limit",
                "returned",
                "fresh",
                "linked",
                "pending",
                "priority",
                "returned_n",
                "fresh_n",
                "pending_n",
                "union5_n",
                "days",
            )
        }
        yield dict(b, **fields)


def counts(batch, store):
    def total(k):
        return sum(x[k] for x in batch)

    out = dict(
        n=len(batch),
        projects=len({x["project"] for x in batch}),
        origins=len({x["earlier"] for x in batch}),
        code=sum(x["code_mark"] == "D" for x in batch),
        git=sum(x["git_mark"] == "D" for x in batch),
        both=sum(x["code_mark"] == x["git_mark"] == "D" for x in batch),
        either=total("either"),
        shortlisted=total("shortlisted"),
        direct=total("ordinary"),
        generous=total("generous"),
        empty=total("empty"),
        partial=total("clipped_or_limited"),
        missed=[x["index"] for x in batch if not x["ordinary"]],
        credited=[x["index"] for x in batch if x["shortlisted"] and x["git_mark"] != "D"],
        other=[x["index"] for x in batch if not x["shortlisted"] and x["git_mark"] == "D"],
        conflict=total("code_conflict") + total("git_conflict"),
        overlap=dict(sorted(Counter(x["code_mark"] + x["git_mark"] for x in batch).items())),
        shared=sum(bool(x["shared"]) for x in batch),
        common=sum(bool(x["shared_code"]) for x in batch),
        candidates=total("git_sources"),
        code_chars=total("code_characters"),
        git_chars=total("git_characters"),
    )
    for key in ("within", "fusion", "attribution"):
        out[key] = {str(n): sum(0 < x[key] <= n for x in batch) for n in [1, 5, 20, 100]}
    out["union5"] = total("union5")
    if store:
        out.update(
            verified=total("checked"),
            unknown=total("unknown"),
            incomplete=total("rank_limit"),
            pending=total("pending"),
            saved=total("saved"),
            linked=total("linked"),
            pending_n=total("pending_n"),
            union5_n=total("union5_n"),
            returned_n=total("returned_n"),
            fresh_n=total("fresh_n"),
        )
        for k in ("returned", "fresh", "priority"):
            rows = [x for x in batch if x[k] and (k != "priority" or x[k] <= 5)]
            out[k] = dict(
                hits=len(rows),
                five=sum(x[k] <= 5 for x in rows),
                upper=len(rows) + sum(x["unknown"] and not x[k] for x in batch)
                if k != "priority"
                else None,
                extra=[x["index"] for x in rows if not x["ordinary"]],
                extra_full=[
                    x["index"] for x in rows if not x["ordinary"] and not x["clipped_or_limited"]
                ],
                robust=[x["index"] for x in rows if not x["generous"]],
                beyond_union=[x["index"] for x in rows if not x["ordinary"] and not x["union5"]],
                displaced=[x["index"] for x in batch if x["shortlisted"] and not 0 < x[k] <= 5],
            )
    return out


def describe(rows, store):
    result = {}
    for key, codes in (("engineering", "FCK"), ("undo", "B"), ("all", "FCKB")):
        group = [r for r in rows if r["grade"][0] in codes]
        result[key] = counts(group, store)
        for cut, rule in (
            ("other", lambda r: r["project"] != "django/django"),
            ("reason", lambda r: r["source"] == "R"),
            ("goal", lambda r: r["source"] == "G"),
            ("supported", lambda r: r["fate"] == "S"),
            ("qualified", lambda r: r["fate"] == "Q"),
            ("full", lambda r: not r["clipped_or_limited"]),
            ("no_code", lambda r: r["empty"]),
            ("present", lambda r: not r["empty"] and not r["clipped_or_limited"]),
            ("gap", lambda r: not r["ordinary"]),
            ("prior", lambda r: r["grade"][1] == "1"),
            ("known", lambda r: store and not r["rank_limit"]),
        ):
            if cut != "known" or store:
                result[key + "_" + cut] = counts([r for r in group if rule(r)], store)
    return result


if __name__ == "__main__":
    from threads import check
    from ticket_paths import emit_table

    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--write", action="store_true")
    p.add_argument("--without-store", action="store_true")
    args = p.parse_args()
    rows = list(reconstructed())
    name = "cited-substitution" if args.without_store else "cited-access"
    if not args.without_store:
        rows = list(enrich(rows))
    result = describe(rows, not args.without_store)
    print(result["engineering"])
    emit_table(name, rows, args.write)
    check(name + ".json", json.dumps(result, indent=2, sort_keys=True) + "\n", args.write)
