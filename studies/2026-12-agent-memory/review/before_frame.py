"""Derive all question cutoffs, controls and target identities without inspecting a rank."""

import csv
from collections import defaultdict

if __package__:
    from .intent import PAPER, sources
    from .intent_frame import sha
else:
    from intent import PAPER, sources
    from intent_frame import sha


def targets():
    with (PAPER / "intent-follow.csv").open(encoding="utf-8") as f:
        full = [row for row in csv.DictReader(f) if int(row["primary"])]
    with (PAPER / "questions/targets.tsv").open(encoding="utf-8") as f:
        labels = list(csv.reader(f, delimiter="\t"))
    included = [i for i, r in enumerate(full, 1) if r["outcome"] in set("LCPO")]
    assert len(full) == 198 and len(included) == 76
    assert included == [int(x[0]) for x in labels]
    tasks, events = sources()
    by_project = defaultdict(list)
    for e in events:
        by_project[tasks[e["task"]]["project"]].append(e)
    reports = []
    for i, kind, suggested, terms, claim in labels:
        i = int(i)
        x = full[i - 1]
        q, line = map(int, x["question"].split("."))
        a, m = map(int, x["reference"].split("."))
        u, v = events[q - 1], events[a - 1]
        assert x["task"] == u["task"] == v["task"]
        assert 0 < line <= u["lines"] and 0 < m <= v["lines"]
        assert x["question_url"] == u["url"] and x["reference_url"] == v["url"]
        assert (q != a and u["at"] < v["at"]) or int(suggested)
        assert kind in ("contract", "constraint", "reason")
        assert suggested in ("0", "1") and terms and claim.endswith(".")
        cut = min(u["at"], v["at"])
        task = tasks[x["task"]]
        records = by_project[task["project"]]
        (issue,) = [e for e in records if e["kind"] == "issue" and e["task"] == x["task"]]
        prior = [e["event"] for e in records if e["at"] < cut and e["task"] == x["task"]]
        archive = [e for e in records if e["at"] < cut and e["task"] != x["task"]]
        assert q not in prior and a not in prior
        info = dict(
            number=i,
            task=x["task"],
            project=task["project"],
            landing=task["landing"],
            reported=x["outcome"],
            kind=kind,
            leading=int(suggested),
            claim=claim,
            query=terms,
            question=q,
            line=line,
            answer=a,
            answer_line=m,
            cut=cut,
            answer_lag=v["at"] - u["at"],
            issue=issue["event"] if issue["at"] < cut else None,
            same_task=prior,
            archive=sha("".join(f"{e['event']}|{e['scrubbed']}\n" for e in archive)),
        )
        reports.append((info, [e["event"] for e in archive]))
    return full, events, reports


def schedule(reports):
    return sorted((r["number"] for r, _ in reports), key=lambda n: sha(f"twin|{n}"))[:16]


def shortlists(record, repeat=False):
    keys = {
        r["digest"]
        for c in record["collections"].values()
        for q in c["queries"].values()
        for r in q["positions"]
    }
    return sorted(keys, key=(lambda v: sha("reread|" + v)) if repeat else None)


if __name__ == "__main__":
    full, ev, rows = targets()
    print(len(rows), "of", len(full), schedule(rows))
