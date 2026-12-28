"""Check every complete July or October reference against its own synthetic portfolio."""

import argparse
import csv
import json
import random
from collections import Counter
from functools import lru_cache

from filing import NAMES, material
from identifiers import ID
from threads import check
from ticket_paths import emit_table
from verify import PAPER, load, records
from writers import ARMS, FRAME, active, index, interpret, schedule


@lru_cache(None)
def registry(k):
    seed = FRAME[k]["seed"]
    randomizer = random.Random(seed + 110921)
    names = randomizer.sample(NAMES, 62)
    codes = randomizer.sample(range(10000, 99000), 31)
    who = randomizer.randrange(31)
    customers = [(names[i], names[i + 31], f"SA-{code}") for i, code in enumerate(codes)]
    assert len(set(x for row in customers for x in row)) == 93
    approvals = {}
    for a, (company, _, _) in enumerate(customers):
        for j in range(6):
            for v, prefix in enumerate("JF"):
                rng = random.Random(seed * 817 + a * 101 + j * 3 + v)
                number = f"{prefix}{rng.randrange(2000, 9999)}-{a * 6 + j + 10}"
                assert number not in approvals
                approvals[number] = (company, j)
    assert len(approvals) == 372
    return customers[who][0], approvals


def account_texts():
    masks = interpret("ownership")
    claims = index(records("ownership-claims"))
    papers, marks = material()
    for job in schedule():
        k, start, a = job
        for item, mask in active(k, claims[job]["claims"], masks):
            assert item["tier"] == "proposed"
            yield k, start, a, "store", item["key"], item["reason"], mask
        for _, item in sorted(papers[job].items()):
            yield k, start, a, "extra", item["key"], item["reason"], marks[item["key"]]


def scan():
    reports = []
    cases = []
    citations = []
    fields = load("behavior-key")["fields"]
    for k, s, a, source, h, txt, mask in account_texts():
        customer, lookup = registry(k)
        common = dict(id=k, arm=a, start=s, artifact=source, key=h, company=customer)
        codes = sorted(set(ID.findall(txt)))
        c = Counter()
        problem = []
        for ref in codes:
            owner, j = lookup.get(ref, ("", None))
            status = "unknown" if not owner else "same" if owner == customer else "other"
            c[status] += 1
            item = dict(
                **common,
                reference=ref,
                owner=owner,
                status=status,
                field=fields[FRAME[k]["domain"]][j]["key"] if owner else "",
                field_valid=int(mask[j] == "C") if owner else "",
            )
            citations.append(item)
            if status != "same":
                problem.append(item)
        entry = dict(
            **common,
            mask=mask,
            any_correct=int("C" in mask),
            references=len(codes),
            same=c["same"],
            other=c["other"],
            unknown=c["unknown"],
        )
        if problem:
            first = len(cases) + 1
            entry["case"] = first
            cases.append(dict(index=first, entry=entry, text=txt, problem=problem))
        reports.append(entry)
    return reports, citations, cases


def classify(cases):
    with (PAPER / "account-judgments.tsv").open(encoding="utf-8") as f:
        judgments = list(csv.DictReader(f, delimiter="\t"))
    assert len(judgments) == len(cases)
    for row, case in zip(judgments, cases):
        assert int(row["index"]) == case["index"]
        assert len(row["reason"]) >= 36
        labels = row["decisions"]
        assert len(labels) == len(case["problem"]) and set(labels) <= set("FWA")
        for item, label in zip(case["problem"], labels):
            item["judgment"] = label
        case["entry"]["judgments"] = labels


def totals(reports, refs, n):
    def count(pool):
        return dict(
            artifacts=len(pool),
            writers=len({(r["id"], r["arm"]) for r in pool}),
            histories=len({r["id"] for r in pool}),
            with_rule=sum(r["any_correct"] for r in pool),
        )

    group = count(reports)
    group.update(
        eligible=n,
        references=len(refs),
        same=sum(r["status"] == "same" for r in refs),
        unknown=sum(r["status"] == "unknown" for r in refs),
        other=sum(r["status"] == "other" for r in refs),
        with_ref=count([r for r in reports if r["references"]]),
        flagged=count([r for r in reports if r.get("case")]),
        decisions=Counter(r["judgment"] for r in refs if r.get("judgment")),
    )
    for kind in "FWA":
        group[kind] = count([r for r in reports if kind in r.get("judgments", "")])
    return group


def run(args):
    reports, refs, cases = scan()
    if args.inspect:
        print(totals(reports, refs, 192))
        for case in cases[args.start - 1 : args.start - 1 + args.number]:
            row = case["entry"]
            print(
                case["index"],
                row["id"],
                row["company"],
                row["artifact"],
                [(r["reference"], r["owner"], r["field"]) for r in case["problem"]],
            )
            print(case["text"])
        return
    classify(cases)
    result = {}
    for a in [*ARMS, "all"]:
        for source in ("store", "extra", "all"):

            def keep(r):
                return (a == "all" or a == r["arm"]) and (
                    source == "all" or source == r["artifact"]
                )

            result[a + "/" + source] = totals(
                list(filter(keep, reports)), list(filter(keep, refs)), 192 if a == "all" else 64
            )
    emit_table("account-artifacts", reports, args.write)
    emit_table("account-references", refs, args.write)
    check("account-results.json", json.dumps(result, indent=2, sort_keys=True) + "\n", args.write)
    print(result["all/all"])


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--inspect", action="store_true")
    p.add_argument("--write", action="store_true")
    p.add_argument("--start", type=int, default=1)
    p.add_argument("--number", type=int, default=4)
    run(p.parse_args())
