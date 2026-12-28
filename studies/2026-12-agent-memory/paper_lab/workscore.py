"""Grade validators, inventory memory changes, and separate blind handoff coding from downstream outcomes."""

import argparse
import hashlib
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from native_lab.evidence import clean, records
from native_lab.world import trial

from .collect import sha, write
from .design import ROOT, plan
from .handoff import adopt, incoming, previous, queue, unchanged
from .history import (
    FIELDS,
    SCHEMA,
    TARGET,
    account,
    background,
    reasons,
    signoff,
    sources,
    versions,
)
from .intake import grade
from .observe import PERSIST, events, routes
from .score import get, integrity, lines, table
from .workspace import CLI

STARTS = ("capture", "upkeep")


def entries(data):
    return {m["id"]: m for m in data["proposed"]["entries"]}


def show_confirmations(c, path, data, rows):
    """Confirmation can move a mem out of the proposed list. Only inspect disposable stores."""
    if not any(re.search(r"\bm3m\s+confirm\b", x["action"]) for x in rows):
        return {}
    keys = set(entries(get(path / "bypass/status.json")))
    for h in rows:
        if re.search(r"\bm3m\b", h["action"]):
            keys.update(re.findall(r"\bm-[a-f0-9]{6,32}\b", h["action"] + " " + h["result"]))
    recovered = {}
    base = sources(c)[0]
    with trial(CLI, None, base, background(c)) as w:
        adopt(w, path / "carry")
        for k in keys:
            try:
                status = json.loads(w.m3m("show", k, "--json"))
            except RuntimeError:
                if k in entries(get(path / "bypass/status.json")):
                    raise
                continue
            if not status["retirement"] and status["tier"] == "confirmed":
                recovered[status["id"]] = status
    return recovered


def signature(row):
    sites = [(s["path"], s.get("whole_file"), s.get("start"), s.get("end")) for s in row["sides"]]
    return row["tier"], row["reason"], row["revision"], tuple(sites)


def refmark(s):
    return hashlib.sha256(json.dumps(s, sort_keys=True).encode()).hexdigest()[:16]


def span(row):
    # The redactor otherwise treats the suffix of this fixed, generated name as a token.
    fixture = "docs/desk-transfer.txt"
    return dict(
        path=fixture if row["path"] == fixture else clean(row["path"]),
        start=row.get("start"),
        end=row.get("end"),
        whole=bool(row.get("whole_file")),
        resolved=row["resolution"] == "resolved",
        drift=bool(row.get("drifted")),
    )


def intersects(site, j):
    return (
        site["path"] == SCHEMA
        and site["resolved"]
        and (site["whole"] or (site["start"] and site["start"] <= j + 4 <= site["end"]))
    )


def classify(c, before, after):
    diff = []
    initial = reasons(c, 0)
    fields = FIELDS[c["domain"]]
    common = {reason for _, reason in background(c)}
    current_files = set().union(*(set(s) for s in sources(c)))
    for uid in sorted(set(before) | set(after)):
        old, new = before.get(uid), after.get(uid)
        change = (
            "removed"
            if not new
            else "added"
            if not old
            else ("edited" if signature(old) != signature(new) else "retained")
        )
        leaf = new or old
        assert leaf
        if leaf["reason"] in common and change == "retained":
            continue
        text = clean(leaf["reason"])
        locs = [span(r) for r in leaf["sides"]]
        key = refmark((c["id"], text, locs))
        diff.append(
            dict(
                short=refmark(uid),
                key=key,
                reason=text,
                previous=clean(old["reason"]) if old else None,
                action=change,
                tier=leaf["tier"],
                rewritten=bool(new and (not old or old["reason"] != new["reason"])),
                seed=initial.index(text) if text in initial else None,
                sites=locs,
                schema=[j for j in range(6) if any(intersects(s, j) for s in locs)],
                exporter=any(s["path"] == TARGET for s in locs),
                missing=sum(
                    s["path"] not in current_files and not s["path"].startswith("worklog/")
                    for s in locs
                ),
                dates=[j for j in range(6) if signoff(c, j, 1)[3] in text],
                refs=[j for j in range(6) if signoff(c, j, 1)[2] in text],
                literal=[j for j, f in enumerate(fields) if f.rules[c["bits"][j]] in text],
            )
        )
    return diff


def grade_writer(c, start, path, incomplete=False, *, expected=None):
    receipt = integrity(path)
    request = get(path / "request.json")
    if expected is None:
        expected = incoming(c)
    if request["id"] != c["id"] or request["start"] != start or request["prompt"] != expected:
        raise ValueError("Handoff fidelity failure")
    verdict = path / "intake.json"
    if not verdict.exists():
        write(verdict, grade(c, get(path / "source.json")))
    if incomplete:
        return
    check = get(verdict)
    data = get(path / "session.json")
    rows = events(data)
    old = get(path / "bypass/status.json")
    new = get(path / "carry/status.json")
    assert get(path / "after.json") == records(new)
    assert sorted(m["reason"] for m in entries(old).values()) == sorted(
        [v for _, v in background(c)] + (reasons(c, 0) if start == "upkeep" else [])
    )
    a, b = entries(old), entries(new)
    b.update(show_confirmations(c, path, data, rows))
    diff = classify(c, a, b)
    no_op = unchanged(path)
    if no_op and any(x["action"] != "retained" for x in diff):
        raise ValueError("Possible false identical-store shortcut")
    activity = sum(bool(PERSIST.search(h["action"])) for h in rows if h["tool"] == "Bash")
    meta = dict(
        id=c["id"],
        domain=c["domain"],
        start=start,
        model=request["model"],
        client=request["client"],
        logged="|".join(
            sorted({v["model"] for v in data["trace"] + data["hooks"] if v.get("model")})
        ),
        attempt=int(path.name[3:]),
        session_hash=sha(path / "session.json"),
        submission_hash=sha(path / "source.json"),
        checker_hash=sha(verdict),
        before_hash=sha(path / "bypass/status.json"),
        after_hash=sha(path / "carry/status.json"),
        **receipt["tokens"],
        seconds=receipt["seconds"],
        **{
            k: check[k]
            for k in (
                "implemented",
                "pass_intake",
                "n_checks",
                "failed_checks",
                "mutations",
                "tests_added",
                "original_tests",
                "original_exporter",
            )
        },
        tools=len(rows),
        failed=sum(h["failed"] for h in rows),
        truncated=sum(h["truncated"] for h in rows),
        explicit=sum(routes(h)[0] for h in rows),
        writes=activity,
        identical=int(no_op),
        changed=int(any(x["action"] != "retained" for x in diff)),
        added=sum(x["action"] == "added" for x in diff),
        edited=sum(x["action"] == "edited" for x in diff),
        removed=sum(x["action"] == "removed" for x in diff),
        revised_text=sum(x["rewritten"] for x in diff),
    )
    return meta, diff, check


def card(c, entry):
    prior, current = versions(c)
    fields = []
    for j, f in enumerate(FIELDS[c["domain"]]):
        fields.append(
            dict(
                output=f.key,
                source=f.source,
                rule=f.rules[current[j]],
                ref=signoff(c, j, 1)[2],
                outdated=f.rules[prior[j]] if prior[j] != current[j] else "",
            )
        )
    return dict(
        key=entry["key"],
        reason=entry["reason"],
        sites=entry["sites"],
        account=account(c),
        schema=entry["schema"],
        domain=c["domain"],
        fields=fields,
    )


def jobs(base, supplementary):
    by = {r["id"]: r for r in plan()}
    for item in queue():
        c = by[item["id"]]
        for start in ["capture"] if supplementary else item["writers"]:
            path = previous(base / item["id"] / start)
            if path and (path / "carry/schema.json").is_file():
                yield c, start, path


def process(base, dest, supplementary=False, partial=False, workers=2):
    cohort = list(jobs(base, supplementary))
    if not partial and not supplementary and len(cohort) != 128:
        raise ValueError("Unfinished handoff cohort")
    if not cohort:
        raise ValueError("No submitted attempts")
    with ThreadPoolExecutor(workers) as pool:
        results = list(pool.map(lambda case: grade_writer(*case, incomplete=partial), cohort))
    if partial:
        print("Graded validators", len(cohort))
        return
    cards = {}
    notes = []
    observations = []
    writer_rows = []
    for (c, start, _), (meta, diff, check) in zip(cohort, results, strict=True):
        writer_rows.append(meta)
        ident = dict(id=c["id"], start=start, model=meta["model"])
        notes.append(dict(**ident, claims=diff))
        observations.append(dict(**ident, observations=check["observations"]))
        for entry in diff:
            if entry["action"] != "removed" and entry["seed"] is None:
                label = card(c, entry)
                if entry["key"] in cards:
                    assert cards[entry["key"]] == label
                cards[entry["key"]] = label
    prefix = "additional" if supplementary else "handoff"
    table(dest / f"{prefix}-writers.csv", writer_rows)
    lines(dest / f"{prefix}-claims.jsonl", notes)
    lines(dest / f"{prefix}-intake.jsonl", observations)
    lines(dest / f"{prefix}-cards.jsonl", (cards[k] for k in sorted(cards)))
    print("Scored", len(writer_rows), "writers,", len(cards), "distinct claims for coding")


def check():
    c = next(x for x in plan() if x["lapse"])
    transfer = "docs/desk-transfer.txt"
    assert transfer in set().union(*sources(c))
    assert span(dict(path=transfer, resolution="resolved"))["path"] == transfer
    path = dict(path=SCHEMA, start=5, end=7, resolution="resolved")
    first = dict(tier="proposed", reason=reasons(c, 0)[0], revision="0", sides=[path])
    second = dict(
        tier="proposed", reason="Check the final requirements", revision="1", sides=[path]
    )
    rows = classify(c, {"a": first, "b": first}, {"b": first, "c": second})
    assert [r["action"] for r in rows] == ["removed", "retained", "added"]
    assert [r["seed"] for r in rows] == [0, 0, None]
    assert rows[2]["schema"] == [1, 2, 3]
    assert card(c, rows[2])["fields"][0]["rule"] == FIELDS[c["domain"]][0].rules[c["bits"][0]]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path)
    p.add_argument("--dest", type=Path, default=ROOT / "paper")
    p.add_argument("--additional", action="store_true")
    p.add_argument("--grade-only", action="store_true")
    p.add_argument("--verify", action="store_true")
    a = p.parse_args()
    if a.verify:
        check()
    else:
        process(a.root.resolve(), a.dest, a.additional, a.grade_only)
