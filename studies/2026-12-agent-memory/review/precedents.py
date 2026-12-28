"""Check temporal identities, returned term statistics and blinded-window classifications."""

import argparse
import json
import math
import re
from collections import Counter

from after_frame import SHA, index
from available import ratings, ratings_by_id
from decisions import constant, digest
from threads import check
from ticket_paths import emit_table
from verify import records, rows

GROUPS = ("checkout", "discussions", "messages", "additions")
SEARCH = ("request", "informed")


def score(corpus, report, candidate, held):
    size = corpus["windows"]
    assert 1 <= candidate["size"] and SHA.fullmatch(candidate["digest"])
    if not held:
        assert candidate["offset"] % 900 == 0 and 1 <= candidate["chars"] <= 1200
    else:
        assert candidate["source"] == "held-out" and candidate["offset"] == 0
    frequencies = report["frequency"]
    hits = dict(candidate["hits"])
    assert len(hits) == len(candidate["hits"]) and sum(hits.values()) <= candidate["size"]
    terms = []
    for i, count in hits.items():
        assert 0 <= i < len(frequencies) and count > 0
        freq = frequencies[i]
        assert 0 <= freq <= size and (freq or held)
        scale = math.log1p((size - freq + 0.5) / (freq + 0.5))
        norm = 1.2 * (0.25 + 0.75 * candidate["size"] * size / corpus["tokens"])
        terms.append(scale * count * 2.2 / (norm + count))
    assert abs(math.fsum(terms) - candidate["score"]) < 1e-9
    return -candidate["score"], candidate["digest"], candidate["source"], candidate["offset"]


def reconstruct():
    truths = ratings_by_id()
    ids = index(records("tickets"), lambda r: r["id"])
    points = index(rows("thread-effects"), lambda r: r["id"])
    probes = constant("choices.py", "CHECKS")
    archive = index(records("precedents"), lambda r: r["id"])
    assert archive.keys() == truths.keys()
    for k, v in truths.items():
        n = int(v["number"])
        item = archive[k]
        ticket = ids[k]
        assert item["number"] == n and item["issue"] == ticket["issue"]
        assert item["base"] == ticket["base"] and item["archive"] == ticket["earlier"]
        assert item["comment"] == int(v["comment"])
        query = points[k]["point"] + "\n" + probes[n]
        assert item["queries"]["informed"] == digest(query)
        known = sorted(digest(w) for w in set(re.findall("[a-z0-9]+", query.lower())))
        vocab = {"informed": known}
        assert set(item["collections"]) == set(GROUPS)
        for group in GROUPS:
            c = item["collections"][group]
            if group == "discussions":
                assert c["documents"] == ticket["worklog"]
            assert 0 <= c["windows"] <= c["tokens"] and set(c["queries"]) == set(SEARCH)
            for s in SEARCH:
                report = c["queries"][s]
                words = report["terms"]
                assert words == sorted(set(words)) == vocab.setdefault(s, words)
                assert all(SHA.fullmatch(t) for t in words)
                assert len(words) == len(report["frequency"]) and all(
                    0 <= f <= c["windows"] for f in report["frequency"]
                )
                found = report["positions"]
                assert (
                    len(found) == min(report["scoring"], 3) and report["scoring"] <= c["documents"]
                )
                assert len({r["source"] for r in found}) == len(found)
                prior = [score(c, report, a, False) for a in found]
                assert prior == sorted(prior) and all(order[0] < 0 for order in prior)
                control = report["witness"]
                rank = None
                assert bool(control) == bool(
                    group == "discussions" and item["comment"] and c["windows"]
                )
                if control:
                    order = score(c, report, control, True)
                    rank = control["position"]
                    assert bool(rank) == bool(control["score"])
                    if rank:
                        assert min(rank, len(found) + 1) == 1 + sum(x < order for x in prior)
                        assert rank <= 1 + report["scoring"]
                yield (
                    (n, group, s),
                    dict(
                        number=n,
                        id=k,
                        group=group,
                        search=s,
                        documents=c["documents"],
                        windows=c["windows"],
                        tokens=c["tokens"],
                        calibration=int(bool(control)),
                        rank=rank or "",
                        hit=int(bool(rank and rank <= 2)),
                        returned=len(found[:2]),
                        first=found[0]["digest"] if found else "",
                        second=found[1]["digest"] if len(found) > 1 else "",
                    ),
                )


def match(audit):
    entries = index(
        ratings("precedent-judgments"), lambda r: (int(r["number"]), r["group"], r["search"])
    )
    assert entries.keys() == audit.keys()
    for key, fields in audit.items():
        raw = entries[key]
        reason = raw["reason"]
        support = raw["support"]
        comp = int(raw["competing"])
        pos = int(raw["position"])
        assert support in ("D", "P", "I", "N") and comp in (0, 1)
        assert comp == 0 or support in ("D", "P")
        assert len(reason) >= 20 and 0 <= pos <= fields["returned"]
        assert bool(pos) == bool(fields["returned"]) and (pos > 0 or support == "N")
        given = fields[("", "first", "second")[pos]] if pos else ""
        assert given == raw["digest"]
        fields.update(support=support, competing=comp, position=pos)


def counts(audit):
    trial = ratings_by_id()
    names = ("request", "informed", "union")

    def positive(labels):
        result = {}
        for name in names:
            table = Counter()
            for k, v in trial.items():
                n = int(v["number"])
                options = [
                    r["support"]
                    for (i, g, s), r in audit.items()
                    if n == i and (s == name or name == "union")
                ]
                previous = bool(labels.intersection(options))
                request = v["request"] in labels
                thread = v["discussion"] in labels
                note = v["handoff"] in labels
                table["n"] += 1
                table["prior"] += previous
                table["request"] += request
                table["either"] += previous or request
                table["note_only_beyond_prior"] += note and not previous
                table["already_in_request"] += note and request and not previous
                table["additional_note"] += note and not (request or previous)
                table["additional_thread"] += thread and not (request or previous)
                table["thread_or_note"] += (thread or note) and not (request or previous)
                table["neither"] += not (request or previous or note or thread)
                table[f"{int(request)}{int(previous)}{int(thread)}{int(note)}"] += 1
            result[name] = table
        return result

    coverage = {}
    for g in GROUPS:
        for s in SEARCH:
            vs = [v for (n, grp, q), v in audit.items() if g == grp and s == q]
            coverage[g + "/" + s] = dict(
                support=Counter(v["support"] for v in vs),
                trials=sum(v["calibration"] for v in vs),
                found=sum(v["hit"] for v in vs),
                returns=sum(v["returned"] for v in vs),
            )
    return dict(
        direct=positive({"D"}),
        inclusive=positive({"D", "P"}),
        coverage=coverage,
        unique=len(
            {(v["number"], v[q]) for v in audit.values() for q in ("first", "second") if v[q]}
        ),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--inputs", action="store_true")
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    work = dict(reconstruct())
    assert len(work) == 192
    print("Reconstructed", len(work), "searches")
    if not a.inputs:
        match(work)
        report = counts(work)
        emit_table("precedent-evidence", [work[key] for key in sorted(work)], a.write)
        check(
            "precedent-results.json", json.dumps(report, sort_keys=True, indent=2) + "\n", a.write
        )
        print(report["direct"]["union"])
        print(report["inclusive"]["union"])
