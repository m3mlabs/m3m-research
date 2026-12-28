"""Audit access times and the sensitivity to missing pull request text."""

import argparse
import re
from collections import Counter
from datetime import datetime
from pathlib import Path

if __package__:
    from .intent import KINDS
    from .other_readings import P, digest, refs, sha, tsv
    from .portfolios import emit, encode, read
    from .prediction import csv_text
else:
    from intent import KINDS
    from other_readings import P, digest, refs, sha, tsv
    from portfolios import emit, encode, read
    from prediction import csv_text

CHECKS = (
    "wide",
    "early",
    "original",
    "extended",
    "distinct",
    "thread",
    "branch",
    "issue",
    "review",
    "description",
)
RENAMED = {
    "joshuakgoldberg/template-typescript-node-package": "joshuakgoldberg/create-typescript-app"
}


def inspect(x, d, private):
    n = int(x["n"])
    assert d["n"] == n
    for key in ("project", "landing"):
        assert d[key] == x[key]
    assert d["cut"] == int(x["cut"])
    assert all(re.fullmatch("[0-9a-f]{40}", t) for t in d["parents"])
    assert d["parents"] and len({v["url"] for v in d["events"]}) == len(d["events"])
    extra = d["extra"]
    project = x["project"]
    canonical = RENAMED.get(project, project)
    if x["source"] == "git":
        assert (
            len(extra["candidates"])
            == len(extra["matched"])
            == len(extra["matches"])
            == extra["total"]
            == 1
        )
        m = extra["matched"][0]
        a = extra["matches"][0]
        assert a["merge"] == x["landing"] and m["number"] == a["number"]
        assert m["at"] == int(
            datetime.fromisoformat(a["merged"].replace("Z", "+00:00")).timestamp()
        )
        assert m["at"] >= d["cut"]
        assert d["extended"] == m["at"]
        assert extra["candidates"] == [dict(number=m["number"], merge=x["landing"], at=m["at"])]
        assert all(v["pr"] == m["number"] for v in extra["issues"])
    else:
        assert not extra and d["extended"] == d["cut"]
    if private:
        original, shown = read(private / "questions/channels/supplement" / str(n) / "display.jsonl")
        assert original == d
        assert set(shown) == {r["key"] for r in d["events"] if r["allowed"]}
    index = {}
    for k, r in enumerate(d["events"], 1):
        key = r["key"]
        assert key == "u" + str(k) and x["url"] != r["url"]
        for field in ("shown", "digest"):
            digest(r[field])
        if r["kind"] == "branch":
            assert len(d["parents"]) > 1
            assert re.fullmatch(
                re.escape(f"https://github.com/{project}/commit/") + "[a-f0-9]{40}", r["url"]
            )
            assert r["url"].split("/")[-1] not in (x["landing"], d["parents"][0])
            limit = d["cut"]
        else:
            assert extra and r["kind"] in KINDS
            if r["kind"].startswith("issue"):
                base = ["issues/" + str(v["number"]) for v in extra["issues"] if v["found"]]
            else:
                base = ["pull/" + str(m["number"])]
            assert any(
                re.fullmatch(
                    re.escape("https://github.com/" + canonical + "/" + s) + r"(#[\w-]+)?",
                    r["url"].lower(),
                )
                for s in base
            )
            limit = d["extended"]
        assert r["allowed"] == (r["at"] <= limit)
        if r["allowed"]:
            assert r["lines"] > 0
            index[key] = dict(target=r, begin=1, end=r["lines"])
            if private:
                assert sha(shown[key]) == r["shown"] and len(shown[key]) == r["chars"]
                assert len(shown[key].split("\n")) == r["lines"]
    return index


def flags(labelled, x):
    retained = {}
    for choice in ("choice", "why"):
        earlier = int(x["wide_" + choice])
        different = int(x["wide_noncopy_" + choice])

        def found(q, field=choice):
            return int(
                any(q(r) for r in labelled if (r["why"] if field == "why" else r["label"] in "SI"))
            )

        retained.update(
            {
                k + "_" + choice: v
                for k, v in dict(
                    wide=earlier,
                    early=found(lambda r: r["target"]["at"] < int(x["integrated"])),
                    original=max(earlier, found(lambda r: r["target"]["at"] <= int(x["cut"]))),
                    extended=max(earlier, found(lambda r: True)),
                    distinct=max(different, found(lambda r: not r["copy"])),
                    thread=found(lambda r: r["target"]["kind"] != "branch"),
                    branch=found(lambda r: r["target"]["kind"] == "branch"),
                    issue=found(lambda r: r["target"]["kind"].startswith("issue")),
                    review=found(
                        lambda r: r["target"]["kind"] in ("review", "pr_comment", "inline")
                    ),
                    description=found(lambda r: r["target"]["kind"] == "pr"),
                ).items()
            }
        )
    return retained


def join(private=None):
    cases = [r for r in read(P / "channel-choices.csv") if int(r["main"])]
    supplement = read(P / "channel-supplement.jsonl")
    ratings = tsv("channel-supplement.tsv")
    assert len(cases) == len(supplement) == 55
    assert [int(r[0]) for r in ratings] == [
        d["n"] for d in supplement if any(r["allowed"] for r in d["events"])
    ]
    coded = {n: (labels, note) for n, labels, note in ratings}
    result = []
    for x, d in zip(cases, supplement):
        index = inspect(x, d, private)
        labels, note = coded.get(x["n"], ("-", ""))
        observations = refs(labels, "u", index, x)
        assert not note or (len(note) > 30 and note.endswith("."))
        k = d["extra"]
        matched = k.get("matched", [])
        permitted = [r for r in d["events"] if r["allowed"]]
        result.append(
            dict(
                n=d["n"],
                project=x["project"],
                landing=x["landing"],
                source=x["source"],
                url=x["url"],
                has_reason=int(x["has_reason"]),
                agreed=int(x["twice_reason"]),
                landed=x["land"] == "L",
                returning=int(x["any_return"]),
                merged=int(len(d["parents"]) > 1),
                matched=len(matched),
                partial=sum(int(r["partial"]) for r in matched),
                leads=len(k.get("issues", [])),
                issues_found=sum(int(e["found"]) for e in k.get("issues", [])),
                branch_records=sum(e["kind"] == "branch" for e in permitted),
                host_records=sum(e["kind"] != "branch" for e in permitted),
                excluded=len(d["events"]) - len(permitted),
                early_records=sum(e["at"] < int(x["integrated"]) for e in permitted),
                citations=labels,
                reading=note,
                **flags(observations, x),
            )
        )
    return result


def counts(cases):
    reasons = [r for r in cases if r["has_reason"]]
    return dict(
        n=len(cases),
        reasons=len(reasons),
        **{
            k: sum(r[k] for r in cases)
            for k in (
                "merged",
                "matched",
                "partial",
                "leads",
                "issues_found",
                "branch_records",
                "host_records",
                "excluded",
                "early_records",
            )
        },
        **{
            k: dict(
                choices=sum(r[k + "_choice"] for r in cases),
                explanations=sum(r[k + "_why"] for r in cases),
                paired=Counter(str(r[k + "_choice"]) + str(r[k + "_why"]) for r in reasons),
            )
            for k in CHECKS
        },
        found_after=[r["n"] for r in reasons if not r["wide_why"] and r["extended_why"]],
        copies_only=[r["n"] for r in reasons if r["extended_why"] and not r["distinct_why"]],
        unresolved=[r["n"] for r in reasons if not r["extended_why"]],
    )


def main(a):
    rows = join(a.private)
    groups = dict(
        all=rows,
        omitting=[r for r in rows if r["project"] != "fhir/sushi"],
        confirmed=[r for r in rows if r["landed"]],
        returned=[r for r in rows if r["returning"]],
        agreed=[r for r in rows if r["agreed"]],
    )
    for source in ("conversation", "git"):
        groups[source] = [r for r in rows if r["source"] == source]
    output = {k: counts(v) for k, v in groups.items()}
    emit(P / "channel-updated.csv", csv_text(rows), a.write)
    emit(P / "channel-updated.json", encode(output), a.write)
    for k, r in output.items():
        print(k, r["n"], r["reasons"], r["extended"], r["unresolved"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    p.add_argument("--private", type=Path)
    main(p.parse_args())
