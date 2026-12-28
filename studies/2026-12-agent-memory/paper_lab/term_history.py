"""Trace surviving terms against entire reachable object histories and quantify provenance."""

import argparse
import json
from collections import Counter
from pathlib import Path

from field_lab.history import digest

from .content import archive
from .effects import DEST, bundle, write_summary
from .interfaces import history
from .ranking import diff
from .score import get, lines, table
from .spellings import location, rows, shared


def path_name(path, project):
    return path / "reachable" / (project.replace("/", "__") + ".jsonl")


def load_scan(home):
    cases = []
    for t, repo, group, ranks in rows():
        d = get(location(home, t["id"]))
        assert d["project"] == t["repo"] and d["base"] == t["base"] and d["archive"] == len(ranks)
        assert sorted(set(d["terms"])) == d["terms"]
        assert d["evidence"].keys() <= set(d["terms"])
        cases.append((d, repo))
    return cases


def collect(home):
    scans = load_scan(home)
    for n, (project, items) in enumerate(bundle(scans, lambda p: p[0]["project"]).items(), 1):
        output = path_name(home, project)
        if output.is_file():
            continue
        tasks = [
            dict(id=t["id"], project=project, base=t["base"], absent_current=sorted(t["evidence"]))
            for t, _ in items
        ]
        assert len(set(repo for _, repo in items)) == 1
        print(n, project, len(tasks), flush=True)
        history(items[0][1], tasks)
        lines(output, tasks)


def flags(case, d):
    hits = d["hits"]
    matched = set(r["source"] for r in hits)
    inclusion = set(d["substrings"])
    assert matched <= inclusion
    cold = not case
    issue, discussion, prior = "issue" in matched, "discussion" in matched, "archive" in matched
    missing = not (inclusion & {"issue", "discussion", "archive"})
    top = min((j["rank"] for j in hits if j["source"] == "archive"), default=None)
    unique = cold and prior and not ({"issue", "discussion"} & inclusion)
    old = any(r["early"] for r in hits if r["source"] == "archive")
    return dict(
        git=int(bool(case)),
        git_alone=int(bool(case) and missing),
        not_git=int(cold),
        issue=int(issue),
        discussion=int(discussion),
        archive=int(prior),
        after_issue=int(cold and "issue" not in inclusion),
        archive_after_issue=int(cold and prior and "issue" not in inclusion),
        archive_top=int(prior and top <= 5),
        archive_old=int(old),
        archive_alone=int(unique),
        archive_alone_old=int(unique and old),
        archive_alone_top=int(unique and top <= 5),
        current_discussion_alone=int(
            cold and discussion and not ({"issue", "archive"} & inclusion)
        ),
        only_substrings=int(cold and not missing and not (issue or discussion or prior)),
        issue_and_no_git=int(cold and issue),
        missing=int(cold and missing),
        first_later=int(cold and missing and "subsequent" in matched),
        no_match=int(cold and missing and "subsequent" not in inclusion),
    )


def summarize(tasks):
    stages = {
        key: dict(tasks=sum(int(t[key] > 0) for t in tasks), terms=sum(t[key] for t in tasks))
        for key in ("shared", "absent", *flags(None, dict(hits=[], substrings=[])))
    }
    return dict(
        n=len(tasks),
        projects=len({t["project"] for t in tasks}),
        partial=sum(t["partial"] for t in tasks),
        files=sum(t["files"] for t in tasks),
        with_archive=sum(t["archive_size"] > 0 for t in tasks),
        with_issue_comments=sum(t["comments"] > 0 for t in tasks),
        many_prior=sum(t["archive_size"] >= 20 for t in tasks),
        stages=stages,
    )


def report(home):
    docs = {}
    terms = []
    tasks = []
    leads = []
    for d, repo in load_scan(home):
        k = d["id"]
        project = d["project"]
        if project not in docs:
            docs[project] = {
                r["id"]: r
                for r in map(json.loads, path_name(home, project).read_text().splitlines())
            }
        audit = docs[project].pop(k)
        assert audit["base"] == d["base"] and audit["absent_current"] == sorted(d["evidence"])
        assert audit["earlier_occurrences"].keys() <= d["evidence"].keys()
        link_count = Counter({j: 0 for j in flags(None, dict(hits=[], substrings=[]))})
        details = archive(project)[k]
        for name, r in sorted(d["evidence"].items()):
            obj = audit["earlier_occurrences"].get(name)
            values = flags(obj, r)
            link_count.update(values)
            pairs = [dict(**v) for v in r["hits"]]
            ref = dict(id=k, word_sha=digest(name.encode()))
            terms.append(dict(**ref, **values, tree=obj, substring=r["substrings"], sources=pairs))
            for flag in ["archive_alone", "current_discussion_alone"]:
                if values[flag]:
                    leads.append(dict(**ref, tag=flag))
        assert link_count["git"] + link_count["not_git"] == len(d["evidence"])
        assert (
            link_count["missing"]
            + link_count["archive_alone"]
            + link_count["current_discussion_alone"]
            <= link_count["not_git"]
        )
        tasks.append(
            dict(
                id=k,
                project=project,
                language=d["language"],
                base=d["base"],
                issue_url=d["issue"],
                pr=d["pr"],
                partial=int(d["partial"]),
                files=int(bool(d["production"] and d["tests"])),
                comments=sum(
                    e["kind"] == "issue_comment" and e["at"] < d["opened"] for e in details
                ),
                archive_size=d["archive"],
                shared=len(d["terms"]),
                absent=len(d["evidence"]),
                objects=audit.get("total_objects", 0),
                **link_count,
            )
        )
    assert not any(docs.values()) and len(tasks) == 2168
    lines(DEST / "term-evidence.jsonl", terms)
    table(DEST / "term-tasks.csv", tasks)
    lines(DEST / "term-leads.jsonl", (dict(number=n, **v) for n, v in enumerate(leads, 1)))
    result = dict(
        all=summarize(tasks),
        complete=summarize([q for q in tasks if not q["partial"]]),
        large=summarize([q for q in tasks if q["archive_size"] >= 20]),
        projects={
            project: summarize(group)
            for project, group in bundle(tasks, lambda t: t["project"]).items()
        },
    )
    write_summary("term-counts", result)
    print(result["all"])


def inspect(home, indices):
    leads = list(map(json.loads, (DEST / "term-leads.jsonl").read_text().splitlines()))
    cases = {t["id"]: (t, repo) for t, repo, _, _ in rows()}
    for n in indices:
        lead = leads[n - 1]
        assert n == lead["number"]
        d = get(location(home, lead["id"]))
        t, repo = cases[lead["id"]]
        (term,) = [w for w in d["evidence"] if digest(w.encode()) == lead["word_sha"]]
        print(n, lead["tag"], d["id"], term)
        prod, test, names = shared(repo, t)
        assert term.encode() in names
        docs = archive(t["repo"])
        for h in d["evidence"][term]["hits"]:
            if h["source"] == "subsequent":
                continue
            print(h["rank"], h["url"], "early", h["early"])
            e = next(e for e in docs[h["document"] or d["id"]] if e["url"] == h["url"])
            raw = e.get("title", "") + "\n" + e["body"]
            center = raw.lower().index(term)
            print(" ".join(raw[max(0, center - 240) : center + 240].split()))
        for side, paths in [("p", prod), ("t", test)]:
            matches = [
                s[1:].strip()
                for s in diff(repo, t, sorted(paths)).decode(errors="replace").splitlines()
                if s.startswith("+") and term in s.lower()
            ]
            assert matches
            print(side, " / ".join(v[:140] for v in matches[:4]))


def check():
    def sample(git, marks, hits):
        rows = [dict(source=m, early=True, rank=4) for m in hits]
        return flags(git, dict(substrings=marks, hits=rows))

    a = sample(False, ["archive", "subsequent"], ["archive"])
    assert a["archive_alone"] == a["archive_alone_old"] == a["archive_alone_top"] == 1
    assert not sample(True, ["archive"], ["archive"])["archive_alone"]
    assert not sample(False, ["archive", "issue"], ["archive"])["archive_alone"]
    assert sample(False, ["archive", "issue"], [])["only_substrings"]
    assert sample(False, ["subsequent"], ["subsequent"])["first_later"]
    assert sample(False, ["discussion"], ["discussion"])["current_discussion_alone"]
    print("Verified documentary categories")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["history", "report", "show", "check"])
    p.add_argument("numbers", nargs="*", type=int)
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    if args.action == "history":
        collect(args.out)
    elif args.action == "report":
        report(args.out)
    elif args.action == "show":
        inspect(args.out, args.numbers)
    else:
        check()
