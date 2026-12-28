"""Raise fixed pointers against every subsequent integration. Never run project code here."""

import argparse
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from native_lab.world import isolated

from .accumulation import install
from .change_review import invoke, review
from .collect import write
from .effects import DEST, bundle, lines_of
from .packets import tag
from .routes import windows
from .score import get, lines
from .sequence import advance, checkout, verify


def add(repo, env, mirror, meta, item, prior):
    k = meta["id"]
    n = meta["number"]
    slot = prior[k]["slot"] if k in prior else tag("sequence|" + k)[:16]
    writer = {"commit": meta["landing"], "slot": slot}
    requests = windows(mirror, item["meta"])[:8]
    message, trace = install(repo, env, mirror, writer, requests)
    if k in prior:
        old = prior[k]
        assert old["commit"] == writer["commit"] and old["wider"] == trace
    if trace["written"]:
        existing = invoke(repo, env, "status")["proposed"]
        assert existing["count"] == 1
        (entry,) = existing["entries"]
        assert entry["reason"] == message
        done = invoke(repo, env, "confirm", entry["id"], "--expect", entry["token"])
        assert done["tier"] == "confirmed" and done["id"] == entry["id"]
    return message, dict(number=n, id=k, **writer, **trace)


def project(directory, items, cases, prior, chain):
    name = chain[0]["repo"]
    decisions = {r["number"]: r for r in cases if r["repo"] == name and "number" in r}
    mirror = items[decisions[chain[0]["active"][0]]["id"]]["mirror"]
    written = {}
    anchors = {}
    active = set()
    registrations = []
    observations = []
    pending = []
    with tempfile.TemporaryDirectory(prefix="continuous-review-") as folder:
        p = Path(folder).resolve()
        repo, g = checkout(p, mirror, chain[0])
        env = isolated(p / "confirmed")
        for i, row in enumerate(chain):
            assert row["tree"] == "checked"
            destination = directory / (row["head"] + ".json")
            result = dict(head=row["head"], parent=row["parent"], repo=name, pending=pending)
            if i:
                assert chain[i - 1]["head"] == row["parent"]
                advance(g, row)
                changed = set(
                    g(
                        "diff",
                        "--name-only",
                        "--no-ext-diff",
                        "--no-renames",
                        "-z",
                        "HEAD^1",
                        "HEAD",
                    )
                    .rstrip("\0")
                    .split("\0")
                )
                changed.discard("")
                work = {n: set(decisions[n]["files"]) for n in active}
                watch = set().union(*work.values(), *anchors.values())
                important = sorted(changed & watch)
                observed = review(repo, env, row["parent"], "confirmed", written)
                result.update(
                    changed=len(changed),
                    paths=important,
                    direct=sorted(n for n in active if work[n] & changed),
                    linked=sorted(n for n in anchors if anchors[n] & changed),
                    alerts=[dict(number=n, **observed[n]) for n in sorted(observed)],
                )
            # At a landing the older decisions are reviewed before inserting the new one.
            for n in sorted(set(row["active"]) - active):
                meta = decisions[n]
                assert meta["landing"] == row["head"] and meta["end"] == row["step"]
                message, r = add(repo, env, mirror, meta, items[meta["id"]], prior)
                registrations.append(r)
                if r["written"]:
                    assert message not in written
                    written[message] = n
                    anchors[n] = {loc.rsplit(":", 1)[0] for loc in r["registered"]}
                active.add(n)
            assert active == set(row["active"])
            if i + 1 < len(chain):
                d = invoke(repo, env, "drift", "--all", "--max-rows", "all")
                pending = sorted({written[m["reason"]] for x in d["groups"] for m in x["raises"]})
            if destination.exists():
                assert get(destination) == result
            else:
                write(destination, result)
            if i:
                observations.append(result)
            if (i + 1) % 100 == 0 or i in (0, len(chain) - 1):
                print(name, i + 1, "of", len(chain), len(anchors), "linked", flush=True)
        assert not g("status", "--porcelain", "--untracked-files=no")
    return registrations, observations


def main(parent, workers):
    items, cases, sequence, _ = verify()
    assert {t["tree"] for t in sequence} == {"checked"}
    prior = {w["id"]: w for r in lines_of("accumulation") for w in r["writers"]}
    directory = parent / "sequence" / "review"
    directory.mkdir(exist_ok=True, parents=True)
    chains = list(bundle(sequence, lambda v: v["repo"]).values())

    def handle(chain):
        return project(directory, items, cases, prior, chain)

    with ThreadPoolExecutor(workers) as pool:
        all_results = list(pool.map(handle, sorted(chains, key=lambda chain: -len(chain))))
    links = sorted([r for reg, obs in all_results for r in reg], key=lambda x: x["number"])
    checks = sorted(
        [r for reg, obs in all_results for r in obs], key=lambda x: (x["repo"], x["head"])
    )
    assert len(links) == 24 and len(checks) == 7199
    lines(DEST / "sequence-links.jsonl", links)
    lines(DEST / "sequence-review.jsonl", checks)
    print(len(checks), "changes and", len(links), "registrations")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--workers", type=int, default=2)
    a = p.parse_args()
    main(a.root.resolve(), a.workers)
