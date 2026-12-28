"""A purpose-built search baseline. The query itself reads only participant data."""

import argparse
import ast
import csv
import io
import json
import re
from pathlib import Path
from random import Random

from .budget import guard
from .collect import allocate, completed, fingerprint, receipt
from .design import ROOT, plan
from .history import REGISTRY, SCHEMA, archive, briefing, signoff, sources, task
from .score import lines
from .workspace import setup


def join(question, registry, schema, worklog):
    """No awareness of a case, assignment, randomized rule, model or treatment."""
    m = re.search(r"Implement (\w+)'s (\w+) export", question)
    name, job = m.groups()
    matched = [row for row in csv.DictReader(io.StringIO(registry)) if row["name"] == name]
    (entry,) = matched
    identities = {"acceptance": name, "onboarding": entry["onboarding"], "handoffs": entry["agreement"]}
    mapping = next(x for x in ast.parse(schema).body if isinstance(x, ast.Assign))
    keys = set(ast.literal_eval(mapping.value).values())
    selected = {}
    for path, body in worklog.items():
        channel = path.split("/")[1]
        if channel not in identities:
            continue
        header, sep, rest = body.partition("\n")
        parts = [x.strip() for x in header.split("|")]
        if len(parts) != 5 or not sep:
            continue
        _, date, identity, topic, status = parts
        if identity != identities[channel] or topic != job or status != "approved":
            continue
        field = re.match(r"Production requirement for (\w+) ", rest)
        if field and field[1] in keys:
            selected[field[1]] = max(selected.get(field[1], ("", "")), (date, path))
    return {k: p for k, (_, p) in sorted(selected.items())}


def envelope(c, docs):
    base = sources(c)[0]
    return join(task(c), base[REGISTRY], base[SCHEMA], docs)


def order():
    rng = Random(141471)
    tasks = [c for c in plan() if not c["lapse"] and c["model"] == "opus"]
    rng.shuffle(tasks)
    for c in tasks:
        arms = ["current", "joined"]
        rng.shuffle(arms)
        yield dict(id=c["id"], arms=arms)


def validate():
    from .policies import FIELDS

    controls = {x["id"]: x["hits"] for x in json.loads((ROOT / "paper/controls.json").read_text())}
    rows = []
    for c in plan():
        docs = archive(c)
        result = envelope(c, docs)
        if c["lapse"]:
            alt = dict(
                c,
                bits=[
                    1 - x if v == "handover" else x for x, v in zip(c["bits"], c["levels"], strict=True)
                ],
            )
            alt_docs = archive(alt)
            assert result == envelope(alt, alt_docs) and docs == alt_docs
        for j, f in enumerate(FIELDS[c["domain"]]):
            path, _, ref, _ = signoff(c, j, 1)
            available = path in docs
            hit = result.get(f.key)
            rows.append(
                dict(
                    id=c["id"],
                    field=f.key,
                    tier=c["levels"][j],
                    available=available,
                    ref=ref,
                    selected=hit,
                    correct=hit == path,
                    wrong=bool(hit and hit != path),
                    search=path in controls[c["id"]],
                )
            )
    lines(ROOT / "paper/joined.jsonl", rows)
    lines(ROOT / "paper/join-order.jsonl", list(order()))
    for key in ("available", "search", "correct", "wrong"):
        print(key, sum(row[key] for row in rows))


def run(folder, model, cap, again):
    folder.mkdir(exist_ok=True, parents=True)
    build = fingerprint()
    cohort = {x["id"]: x for x in plan()}
    for job in order():
        c = cohort[job["id"]]
        base = folder / c["id"]
        active = [arm for arm in job["arms"] if not completed(base / arm)]
        if not active:
            continue
        for old in base.glob("*/try*/request.json"):
            if json.loads(old.read_text())["model"] != model:
                raise ValueError("Model changed within pair")
        guard(folder, model, cap)
        docs = archive(c)
        prompt, hits, _ = briefing(c, docs)
        found = list(envelope(c, docs).values())
        extra = "\n\nThe portfolio search also joined the account registry with the latest approved records.\n\n"
        extra += "\n".join(p + "\n" + docs[p] for p in found)
        for arm in active:
            dest = allocate(base / arm, again)
            with setup(c, "archive" if arm == "joined" else arm, docs) as w:
                request = prompt + extra if arm == "joined" else prompt
                receipt(
                    dest,
                    model,
                    cap,
                    w,
                    request,
                    dict(
                        id=c["id"],
                        arm=arm,
                        build=build,
                        hits=hits,
                        joined=found if arm == "joined" else [],
                    ),
                )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--verify", action="store_true")
    p.add_argument("--out", type=Path)
    p.add_argument("--model", default="opus", choices=["opus", "sonnet", "haiku"])
    p.add_argument("--limit", type=int, default=78, choices=range(1, 91), metavar="PCT")
    p.add_argument("--retry", action="store_true")
    a = p.parse_args()
    if a.verify:
        validate()
    else:
        run(a.out.resolve(), a.model, a.limit, a.retry)
