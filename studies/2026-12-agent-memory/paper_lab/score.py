"""Read only sealed attempts, blind-grade submissions and keep coverage denominators."""

import argparse
import csv
import io
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .collect import sha, write
from .design import ROOT, plan
from .handoff import previous
from .history import FIELDS, versions
from .judge import grade
from .observe import classify


def get(path):
    return json.loads(path.read_text())


def lines(file, rows):
    content = "".join(
        json.dumps(r, sort_keys=True, separators=(",", ":"), allow_nan=False) + "\n" for r in rows
    )
    stable(file, content)


def stable(file, body):
    file.parent.mkdir(exist_ok=True, parents=True)
    if file.exists():
        if file.read_text() != body:
            raise ValueError(f"Different results at {file}")
    else:
        file.write_text(body)


def table(path, rows):
    rows = list(rows)
    out = io.StringIO()
    headers = list(dict.fromkeys(k for r in rows for k in r))
    wr = csv.DictWriter(out, fieldnames=headers, lineterminator="\n")
    wr.writeheader()
    wr.writerows(rows)
    stable(path, out.getvalue())


def integrity(path):
    done = get(path / "complete.json")
    for name, expected in done["hashes"].items():
        if sha(path / name) != expected:
            raise ValueError("Corrupt attempt")
    return done


def project(c, path):
    final = integrity(path)
    submitted = get(path / "source.json")
    destination = path / "grade.json"
    if not destination.exists():
        verdict = grade(c, submitted)
        write(destination, verdict)
    else:
        verdict = get(destination)
    meta = get(path / "request.json")
    if c["id"] != meta["id"]:
        raise ValueError("Wrong receipt")
    data = get(path / "session.json")
    actions = classify(c, data, meta["prompt"], submitted)
    observed = actions.pop("decisions")
    fresh = final["tokens"]
    after = get(path / "after.json")
    moves = actions["usage_by_action"]
    if any(n < 0 for n in fresh.values()):
        raise ValueError("Bad usage accounting")
    ledger = dict(
        id=c["id"],
        nominal=c["model"],
        model=meta["model"],
        client=meta["client"],
        logged="|".join(actions["models"]),
        block=c["block"],
        domain=c["domain"],
        lapse=int(c["lapse"]),
        arm=path.parent.name,
        attempt=int(path.name[3:]),
        head=meta["head"],
        session_hash=final["hashes"]["session.json"],
        submission_hash=final["hashes"]["source.json"],
        grader_hash=sha(destination),
        **fresh,
        seconds=final["seconds"],
        tools=actions["tools"],
        failed=moves["failed"] if "failed" in moves else 0,
        denied=actions["denied"],
        hook_returns=moves.get("hook", 0),
        shell_or_tool_search=moves.get("search", 0),
        explicit=moves.get("manual", 0),
        writes=sum(moves.get(v, 0) for v in ("link", "update", "retire", "confirm")),
        truncated=moves.get("truncated", 0),
        proposed=len(after),
        schema_named=int(actions["read_schema"]),
        submitted=int(actions["changed_source"]),
        first_edit=actions["first_edit"],
        timed=int(actions["edit_timed"]),
        form=int(verdict["form"]),
        correct=sum(verdict["correct"]),
        resolved=int(verdict["resolved"]),
        error="|".join(sorted(set(x.get("error") for x in verdict["observations"] if x.get("error")))),
    )
    decisions = []
    old, new = versions(c)
    for j, (field, event) in enumerate(zip(FIELDS[c["domain"]], observed, strict=True)):
        decisions.append(
            dict(
                id=c["id"],
                arm=path.parent.name,
                model=meta["model"],
                order=j,
                name=field.key,
                old=old[j],
                latest=new[j],
                observed=verdict["policy"][j],
                correct=verdict["correct"][j],
                tier=event["tier"],
                revised=int(event["changed"]),
                expired=int(event["expired"]),
                first="|".join(event["first"]),
                recent="|".join(sorted(event["current"])),
                prior="|".join(sorted(event["original"])),
                seen=len(event["deliveries"]),
            )
        )
    return dict(ledger=ledger, decisions=decisions, receipts=observed, verdict=verdict)


def score(root, dest, workers, only=None):
    seals = {r["id"]: r["digest"] for r in get(ROOT / "paper/controls.json")}
    roster = plan()
    jobs = []
    for row in roster:
        models = set()
        heads = set()
        for arm in row["arms"]:
            path = previous(root / row["id"] / arm)
            if path is None:
                continue
            req = get(path / "request.json")
            if req["seal"] != seals[row["id"]] or req["arm"] != arm:
                raise ValueError("Unexpected assignment")
            models.add(req["model"])
            heads.add(req["head"])
            jobs.append((row, path))
        if len(models) > 1 or len(heads) > 1:
            raise ValueError("Split inputs")
    print("Complete receipts", len(jobs), flush=True)
    if only == "grade":

        def check(args):
            row, path = args
            integrity(path)
            if not (path / "grade.json").exists():
                write(path / "grade.json", grade(row, get(path / "source.json")))

        with ThreadPoolExecutor(workers) as pool:
            list(pool.map(check, jobs))
        return
    if len(jobs) != 480:
        raise ValueError("Unfinished enrollment")
    with ThreadPoolExecutor(workers) as pool:
        entries = list(pool.map(lambda z: project(*z), jobs))
    table(dest / "sessions.csv", (z["ledger"] for z in entries))
    table(dest / "decisions.csv", (v for z in entries for v in z["decisions"]))
    lines(
        dest / "delivery.jsonl",
        (
            {
                "id": z["ledger"]["id"],
                "arm": z["ledger"]["arm"],
                "routes": [f["deliveries"] for f in z["receipts"]],
            }
            for z in entries
        ),
    )
    lines(
        dest / "observations.jsonl",
        (
            {
                "id": z["ledger"]["id"],
                "arm": z["ledger"]["arm"],
                "observations": z["verdict"]["observations"],
            }
            for z in entries
        ),
    )
    print("Histories", len(roster), "receipts", len(entries))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--dest", type=Path, default=ROOT / "paper")
    p.add_argument("--workers", type=int, default=3)
    p.add_argument("--grade-only", action="store_true")
    a = p.parse_args()
    score(a.root, a.dest, a.workers, "grade" if a.grade_only else None)
