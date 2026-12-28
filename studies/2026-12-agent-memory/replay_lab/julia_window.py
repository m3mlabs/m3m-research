"""Render the dated schedule and a private diagnostic timeline from the Julia replay."""

import argparse
import csv
import json

from .availability import read_changes
from .dataset import index, sheet
from .julia import CHANGES, EXPECTED, MODES, PROJECT, parse
from .release import embedded
from .sources import HERE

NAMES = {
    393: "Operators after a blank line",
    397: "Report a missing comma",
    452: "Equality and hashing",
    478: "A Unicode identifier",
    480: "Command strings",
    495: "Source lines with semicolons",
    497: "Generator separators",
    518: "Unfinished calls",
    523: "Operator tokens",
    538: "Multiline input with comments",
    566: "A comment after let",
    583: "Qualified macro names",
}


def window(pool, readers, changes):
    choices = sorted(
        (r for r in pool if r["project"] == PROJECT and r["in_queue"] == "1" and r["reviewable"] == "1"),
        key=lambda r: r["opened"],
    )
    pending = [r for r in choices if r["id"] == PROJECT.replace("/", "__") + "-" + str(CHANGES[0])]
    if len(pending) != 1:
        raise ValueError("Missing starting job")
    start = choices.index(pending[0])
    chosen = choices[start : start + len(CHANGES)]
    if tuple(int(r["id"].rsplit("-", 1)[1]) for r in chosen) != CHANGES:
        raise ValueError("Expected a complete window")
    jobs = []
    for step, row in enumerate(chosen, 1):
        k = row["id"]
        reader = readers[k]
        if (
            k in changes
            or reader["commit"] != row["opening_base"]
            or reader["documents"] != row["document_hash"]
            or reader["archive"] != int(row["worklog"])
            or reader["tree"] != "checked"
            or reader["at"] != row["opened"]
            or not all(
                other["writer_slot"] in reader["prior"] and other["integrated"] < row["opened"]
                for other in chosen[: step - 1]
            )
        ):
            raise ValueError("Dated handoff mismatch")
        jobs.append(
            dict(
                step=step,
                id=k,
                issue=row["issue"],
                pr=row["pr"],
                opened=row["opened"],
                integrated=row["integrated"],
                checkout=row["opening_base"],
                landing=row["landing"],
                prior_documents=row["worklog"],
                documents=row["document_hash"],
                allowed_earlier_jobs="|".join(j["id"] for j in jobs),
            )
        )
    return jobs


def join(jobs, results):
    if len(results) != len(jobs) * 2 or len(jobs) != len(CHANGES):
        raise ValueError("Need a pair of controls per job")
    record = []
    for i, (job, n) in enumerate(zip(jobs, CHANGES, strict=True)):
        control = []
        for j, (stage, which) in enumerate([("parent", "checkout"), ("landed", "landing")]):
            row = results[2 * i + j]
            if (
                row["revision"] != job[which]
                or int(row["pr"]) != n
                or row["stage"] != stage
                or row["request"] != ("true" if j else "false")
            ):
                raise ValueError("Wrong revision or request control")
            checks = parse(
                "".join(
                    f"CHECK\t{k}\t{v}\n" for k, v in row.items() if k not in ("revision", "pr", "stage")
                )
            )
            control.append(checks)
        record.append(
            dict(
                number=n,
                title=NAMES[n],
                date=job["opened"][:10],
                docs=int(job["prior_documents"]),
                issue=job["issue"],
                pr=job["pr"],
                before=control[0],
                after=control[1],
            )
        )
    if any(record[-1]["after"][key + "_" + m] != v for key, v in EXPECTED.items() for m in MODES):
        raise ValueError("Incorrect reference")
    return record


def build(folder, verify):
    with (folder / "replay.csv").open() as f:
        pool = list(csv.DictReader(f))
    events = map(json.loads, (folder / "replay-stream.jsonl").read_text().splitlines())
    readers = index(e for e in events if e["role"] == "reader")
    jobs = window(pool, readers, read_changes(folder))
    with (folder / "replay-julia.csv").open() as f:
        record = join(jobs, list(csv.DictReader(f)))
    template = (HERE.parent / "templates/replay-julia.html").read_text()
    receipt = json.loads((folder / "replay-julia-delivery.json").read_text())
    if (
        not receipt["scripted"]
        or receipt["runs"] != 2
        or any(
            p["start"] != "none" or (arm == "empty" and (p["hook"] != "none" or p["lookup"] != "none"))
            for arm, probes in receipt["results"].items()
            for p in probes.values()
        )
    ):
        raise ValueError("Unverified delivery control")
    data = embedded(dict(rows=record, expected=EXPECTED, delivery=receipt["results"]))
    if template.count("__JULIA_DATA__") != 1:
        raise ValueError("Missing data slot")
    for name, body in {
        "replay-julia-window.csv": sheet(jobs),
        "replay-julia.html": template.replace("__JULIA_DATA__", data),
    }.items():
        if verify:
            if (folder / name).read_bytes() != body.encode():
                raise ValueError("Changed timeline")
        else:
            (folder / name).write_text(body)
    print(len(jobs), "requests with paired controls and", sum(range(len(jobs))), "possible handoffs")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--verify", action="store_true")
    build(HERE.parent / "results", p.parse_args().verify)
