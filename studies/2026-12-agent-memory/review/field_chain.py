"""Audit the public replay from available antecedent to observed delivery."""

import argparse
from collections import Counter

if __package__:
    from .inspection import LABELS, P, csv_text, emit, encode, key, read
else:
    from inspection import LABELS, P, csv_text, emit, encode, key, read

RUBRIC = ("states", "locates", "other", "conflicts", "absent")


def assignments():
    f = [r for r in read(P / "inspection-pairs.csv") if int(r["field"])]
    versions = {(r["id"], v["id"]): v for r in read(P / "field.jsonl") for v in r["notes"]}
    assert len(f) == len(versions) == 614 and set(map(key, f)) == set(versions)
    return [dict(r, pointer=versions[key(r)].get("pointer", "")) for r in f]


def entries():
    return [r for r in assignments() if r["assessment"] in LABELS[:2]]


def precision(complete=True):
    items = entries()
    output = []
    for path in sorted((P / "precision").glob("*.tsv")):
        assert path.name == f"case-{len(output) + 1:04}.tsv"
        for line in path.read_text().splitlines():
            i, rating, rationale = line.split("\t")
            record = items[len(output)]
            assert int(i) == len(output) + 1 and rating in RUBRIC
            assert bool(record["pointer"]) == (rating != "absent")
            assert len(rationale) > 25 and rationale.endswith(".")
            output.append(
                dict(
                    number=int(i),
                    id=record["id"],
                    earlier=record["earlier"],
                    pointer=record["pointer"],
                    assessment=record["assessment"],
                    precision=rating,
                    reason=rationale,
                )
            )
    if complete:
        assert len(output) == len(items)
    return output


def coverage(rows):
    def size(items):
        return dict(
            pairs=len(items),
            jobs=len({r["id"] for r in items}),
            sources=len({r["earlier"] for r in items}),
        )

    out = dict(total=size(rows), by_category=Counter(r["assessment"] for r in rows))
    actions = [r for r in rows if r["precision"]]
    out["relevant"] = size(actions)
    out["precision"] = Counter(r["precision"] for r in actions)
    for label, subset in (
        ("all", rows),
        ("decisions", actions),
        ("states", [r for r in actions if r["precision"] == "states"]),
        ("content_or_lead", [r for r in actions if r["precision"] in ("states", "locates")]),
        ("revise", [r for r in actions if r["assessment"] == "revise"]),
    ):
        metrics = dict(base=size(subset))
        for col in (
            "written",
            "ever",
            "ever_full",
            "prior",
            "prior_full",
            "after_only",
            "no_edit",
            "unsure",
            "read_hook",
            "search_hook",
            "explicit",
            "archive",
            "archive_reset",
        ):
            metrics[col] = size([r for r in subset if r[col]])
        out[label] = metrics
    return out


def chain():
    source = assignments()
    coding = {key(r): r["precision"] for r in precision()}
    runs = {(r["id"], r["arm"]): r for r in read(P / "field-repairs.csv")}
    receipts = {(r["id"], r["arm"]): r["events"] for r in read(P / "field-delivery.jsonl")}
    assert len(runs) == 118 and len(receipts) == 113
    rows = []
    for r in source:
        job, earlier = key(r)
        arm = (job, "inherited")
        before = runs[arm]
        has_edit = int(before["submitted"])
        timed = int(before["timed"])
        events = [e for e in receipts[arm] if e["prior"] == earlier]
        archive = [e for e in events if e["route"] == "archive_reference"]
        memory = [e for e in events if e["route"] != "archive_reference"]
        assert not memory or r["pointer"]
        pre = [e for e in memory if timed and e["before"]]
        assert not pre or has_edit
        rows.append(
            dict(
                id=job,
                earlier=earlier,
                assessment=r["assessment"],
                support=r["support"],
                precision=coding.get(key(r), ""),
                written=int(bool(r["pointer"])),
                ever=int(bool(memory)),
                ever_full=int(any(e["full"] for e in memory)),
                prior=int(bool(pre)),
                prior_full=int(any(e["full"] for e in pre)),
                after_only=int(bool(memory) and timed and not pre),
                no_edit=int(bool(memory) and not timed and not has_edit),
                unsure=int(bool(memory) and has_edit and not timed),
                **{
                    mode: int(any(e["route"] == mode for e in pre))
                    for mode in ("search_hook", "read_hook", "explicit")
                },
                archive=int(bool(archive)),
                archive_reset=int(
                    any(
                        e["prior"] == earlier and e["route"] == "archive_reference"
                        for e in receipts[job, "reset"]
                    )
                ),
            )
        )
    summary = coverage(rows)
    projects = {r["id"]: r["project"] for r in read(P / "field.jsonl")}
    assert set(projects) == {job for job, _ in runs}
    jobs = []
    for identifier in sorted({r[0] for r in runs}):
        subset = [r for r in rows if r["id"] == identifier]
        yes = runs[identifier, "inherited"]
        no = runs[identifier, "reset"]
        assert len(subset) == int(yes["eligible"]) == sum(r["written"] for r in subset)
        assert sum(r["ever"] for r in subset) == int(yes["distinct"])
        if int(yes["timed"]):
            assert sum(r["prior_full"] for r in subset) == int(yes["before_full"])
        useful = [r for r in subset if r["precision"]]
        jobs.append(
            dict(
                id=identifier,
                project=projects[identifier],
                total=len(subset),
                decisions=len(useful),
                written=sum(r["written"] for r in useful),
                states=sum(r["precision"] == "states" for r in useful),
                any_pre=sum(r["prior"] for r in subset),
                prior=sum(r["prior"] for r in useful),
                prior_full=sum(r["prior_full"] for r in useful),
                stated_full=sum(r["prior_full"] for r in useful if r["precision"] == "states"),
                any_full=sum(r["ever_full"] for r in useful),
                archive=sum(r["archive"] for r in useful),
                archive_reset=sum(r["archive_reset"] for r in useful),
                inherited=int(yes["resolved"]),
                reset=int(no["resolved"]),
                delta=int(yes["resolved"]) - int(no["resolved"]),
            )
        )
    summary["by_job"] = {
        k: dict(
            n=sum(bool(r[k]) for r in jobs),
            up=sum(r["delta"] > 0 and bool(r[k]) for r in jobs),
            down=sum(r["delta"] < 0 and bool(r[k]) for r in jobs),
        )
        for k in (
            "total",
            "decisions",
            "written",
            "states",
            "any_pre",
            "prior",
            "prior_full",
            "stated_full",
            "any_full",
        )
    }
    assert len(jobs) == 59
    return rows, jobs, summary


def publish(write, first=False):
    coded = precision()
    emit(P / "field-precision.csv", csv_text(coded), write)
    print(len(coded), Counter(r["precision"] for r in coded))
    if not first:
        pairs, jobs, summary = chain()
        emit(P / "field-chain.csv", csv_text(pairs), write)
        emit(P / "field-chain-jobs.csv", csv_text(jobs), write)
        emit(P / "field-chain.json", encode(summary), write)
        print(summary["by_job"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--write", action="store_true")
    parser.add_argument("--first", action="store_true")
    opts = parser.parse_args()
    publish(opts.write, opts.first)
