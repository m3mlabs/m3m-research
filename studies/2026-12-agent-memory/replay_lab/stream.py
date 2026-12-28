"""Build dated reader and integrated-review events without selecting on future relevance."""

import argparse
import json
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import digest

from .catalog import encode
from .opening import adjust, table
from .session import archive, iso
from .sources import RAW, repositories
from .timeline import load, visible
from .validate import queue, safety


def key_for(key, role):
    return digest(("desk-v1/" + role + "/" + key).encode())[:16]


def writer_prior(group, t):
    return visible(group, dict(t, start=t["end"], base_time=t["available"], created=t["available"] + 1))


def event(role, t, past, states, tree, documents):
    # An earlier human record is still in worklog even if a writer cannot run on that checkout.
    keys = [r["id"] for r in past if r["id"] in states]
    available = [key_for(k, "writer") for k in keys if states[k] == "checked"]
    return dict(
        id=t["id"],
        slot=key_for(t["id"], role),
        project=t["repo"],
        role=role,
        at=iso(t["available"] if role == "writer" else t["created"]),
        commit=t["landing"] if role == "writer" else t["base"],
        documents=documents,
        tree=tree,
        archive=len(past),
        cohort=len(keys),
        prior=available,
    )


def summarize(events):
    readers = [e for e in events if e["role"] == "reader"]
    writers = [e for e in events if e["role"] == "writer"]
    if (
        len({e["slot"] for e in events}) != len(events)
        or len(readers) != len(writers)
        or {t["id"] for t in readers} != {t["id"] for t in writers}
    ):
        raise ValueError("Duplicate or mismatched sessions")
    ledger = {e["slot"]: e for e in writers}
    for e in events:
        for slot in e["prior"]:
            other = ledger[slot]
            if (
                other["tree"] != "checked"
                or e["project"] != other["project"]
                or other["id"] == e["id"]
                or other["at"] > e["at"]
                or (other["at"] == e["at"] and e["role"] == "reader")
            ):
                raise ValueError("Inaccessible writer")
    runs = [r for r in readers if r["tree"] == "checked"]
    used = Counter(k for e in runs for k in e["prior"])
    return dict(
        readers=Counter(r["tree"] for r in readers),
        writers=Counter(r["tree"] for r in writers),
        paired_tasks=sum(bool(e["prior"]) for e in runs),
        eligible_pairs=used.total(),
        earlier_writers=len(used),
        three_or_more=sum(len(e["prior"]) >= 3 for e in runs),
        no_later_reader=sum(e["tree"] == "checked" and e["slot"] not in used for e in writers),
        by_project=Counter(r["project"] for r in readers),
    )


def build(raw, workers):
    rows = load(raw)
    cuts = table(raw)
    checks = {r["id"]: r for r in map(json.loads, (raw / "validation.jsonl").read_text().splitlines())}
    ordered = queue([r for r in rows if r["id"] in cuts], cuts)[:1000]
    if len(ordered) != 1000 or [checks[k]["rank"] for k in ordered] != list(range(1, 1001)):
        raise ValueError("Changed desk sample")
    selected = set(ordered)
    projects = defaultdict(list)
    for r in rows:
        projects[r["repo"]].append(r)
    mirrors = {n: p for n, p, _ in repositories(raw)}

    def verify(t):
        return t["id"], safety(mirrors[t["repo"]], t["landing"])

    with ThreadPoolExecutor(max_workers=workers) as pool:
        states = dict(pool.map(verify, [r for r in rows if r["id"] in selected]))
    events = []
    for name, group in projects.items():
        if not any(t["id"] in selected for t in group):
            continue
        docs = json.loads((raw / "events" / (name.replace("/", "__") + ".json")).read_text())
        for t in group:
            k = t["id"]
            if k not in selected:
                continue
            cut = cuts[k]
            now = adjust(t, cut)
            past = visible(group, now)
            if len(past) != cut["audit"]["archive_tasks"]:
                raise ValueError("Reader cutoff changed")
            events.append(
                event("reader", now, past, states, checks[k]["tree"], cut["audit"]["document_hash"])
            )
            files, after = archive(group, docs, t, review=True)
            if after != writer_prior(group, t):
                raise ValueError("Reviewer cutoff changed")
            fp = digest(encode({p: digest(text.encode()) for p, text in files.items()}).encode())
            events.append(event("writer", t, after, states, states[k], fp))
    position = {r["id"]: r["end"] for r in rows}
    events.sort(key=lambda t: (t["project"], t["at"], t["role"], position[t["id"]], t["slot"]))
    summary = summarize(events)
    (raw / "stream.jsonl").write_text("".join(encode(t) + "\n" for t in events))
    (raw / "stream.json").write_text(encode(summary) + "\n")
    print(encode({k: v for k, v in summary.items() if k != "by_project"}))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path, default=RAW)
    p.add_argument("--workers", type=int, default=2)
    a = p.parse_args()
    build(a.raw, a.workers)
