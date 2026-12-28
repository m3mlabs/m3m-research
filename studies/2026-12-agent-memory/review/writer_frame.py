"""Recover the second release writer's eligibility, calendar and two reading orders."""

import argparse
import re
from collections import Counter

if __package__:
    from .portfolios import P, emit, read
    from .prediction import csv_text, digest, fields, plan, presentation
else:
    from portfolios import P, emit, read
    from prediction import csv_text, digest, fields, plan, presentation

CALLS = 844
PROMPT = "de58615a16beaa16967ac0846263b44ecd524c969289ce396db6d52caaedc4fe"
TOKENS = ("input", "read", "write", "output")


def hash_ok(s):
    return bool(re.fullmatch("[a-f0-9]{64}", s))


def calendar():
    authors, old, marked, sample = plan()
    rows = [r for r in read(P / "inventory.csv") if int(r["calendar"])]
    pairs = {(r["id"], r["earlier"]): r for r in rows}
    assert len(pairs) == len(rows) == 3932 and old.keys() <= pairs.keys()
    decisions = {k: r for k, r in pairs.items() if r["assessment"] in ("preserve", "revise")}
    assert Counter(v["assessment"] for v in decisions.values()) == dict(preserve=447, revise=73)
    for pair, r in marked.items():
        assert all(decisions[pair][key] == r[key] for key in ("assessment", "interpretation"))
    sources = {k for _, k in decisions}
    assert len(sources) == 287 and len(sources | sample) == 460
    assert len({k for k, _ in decisions}) == 295
    return authors, pairs, decisions, sample


def assignments(authors):
    queue = fields(read(P / "author-plan.jsonl"))
    assert list(queue) == list(authors)
    counts, changes, holds = Counter(), Counter(), Counter()
    requests = set()
    exact = 0
    for key, r in queue.items():
        w = authors[key]
        assert (r["payload"], r["slot"], r["task"]) == (w["payload"], w["slot"], PROMPT)
        state = r["state"]
        counts[state] += 1
        assert (not w["menu"]) == (state == "no_site")
        if state == "withheld":
            holds[r["hold"]] += 1
        if state != "enrolled":
            assert not {"seq", "request", "body"}.intersection(r)
            continue
        assert r["seq"] == counts["enrolled"] and hash_ok(r["request"]) and hash_ok(r["body"])
        requests.add(r["request"])
        assert all(isinstance(n, int) and n >= 0 for n in r["changes"].values())
        changes.update(r["changes"])
        assert (r["payload"] == r["body"]) == (not any(r["changes"].values()))
        exact += r["payload"] == r["body"]
    assert counts == dict(enrolled=CALLS, no_site=31, withheld=23)
    assert holds == {1: 5, 2: 2, 3: 7, 4: 3, 5: 6}
    assert changes == dict(links=1355, addresses=244, handles=948, opaque=199)
    assert len(requests) == CALLS and exact == 131
    return queue


def results(authors, queue):
    outcomes = fields(read(P / "author-replies.jsonl"))
    texts = fields(read(P / "author-text.jsonl"))
    assert list(outcomes) == list(queue)
    observed = []
    for key, r in outcomes.items():
        q = queue[key]
        w = authors[key]
        assert r["project"] == w["project"] and r["slot"] == w["slot"]
        assert r["count"] == len(w["menu"])
        state = r["status"]
        assert (state == "save") == (key in texts)
        if q["state"] != "enrolled":
            assert state == q["state"] and "seq" not in r
            continue
        assert r["seq"] == q["seq"] and r["request_hash"] == q["request"]
        if state == "missing":
            continue
        assert r["seq"] == len(observed) + 1
        assert r["model"] == "claude-opus-5-5" and r["client"] and 0 <= r["seconds"]
        assert all(hash_ok(r[x]) for x in ("receipt", "response", "message", "trace"))
        assert state in ("skip", "format", "site", "save")
        assert all(r[k] >= 0 for k in TOKENS) and sum(r[k] for k in TOKENS[:3]) > 0
        assert (not r["expanded"]) or state == "format"
        assert r["prefix"] in ("save", "skip", "other")
        assert r["peak"] >= 0 and (r["seq"] == 1 or observed[-1]["peak"] < 65)
        if state == "save":
            assert r["prefix"] == "save" and w["menu"][r["choice"]] == r["location"]
            z = texts[key]
            assert z["hash"] == r["message"] and hash_ok(z["record_hash"])
            assert bool(z["omitted"]) != bool(z["text"])
            assert 1 <= r["words"] <= 65
            if z["text"]:
                body = z["text"]
                assert 12 <= len(body) <= 760 and body.isprintable()
                assert body == " ".join(body.split()) and r["words"] == len(body.split())
                assert digest(body) == r["message"]
                assert (
                    digest(f"Release {w['slot']} at {w['commit'][:11]}. " + body)
                    == z["record_hash"]
                )
        else:
            assert r["message"] == digest("") and r["words"] == 0
            assert r["choice"] is r["location"] is None
        observed.append(r)
    assert set(texts) <= set(outcomes)
    return outcomes, texts, observed


def panels(answers):
    _, _, decisions, sample = calendar()
    saved = {k for k, v in answers.items() if v["status"] == "save"}
    early, late = presentation(decisions, sample, saved)
    repeated = sorted(late, key=lambda pair: digest("repeat-release", *pair))[:52]
    return dict(
        basis=early, match=late, again=sorted(repeated, key=lambda p: digest("again-release", *p))
    )


def main(args):
    writers, _, points, _ = calendar()
    queue = assignments(writers)
    print("Writers", len(queue), "invited", CALLS, "decision pairs", len(points))
    if not args.inputs:
        items, notes, seen = results(writers, queue)
        if seen:
            emit(P / "author-sessions.csv", csv_text(seen), args.write)
        print(
            "Delivered calls",
            len(seen),
            "notes",
            len(notes),
            "reading schedule",
            {k: len(v) for k, v in panels(items).items()},
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--inputs", action="store_true")
    parser.add_argument("--write", action="store_true")
    main(parser.parse_args())
