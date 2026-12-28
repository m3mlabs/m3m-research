"""Rebuild the ledger of reported decisions before consulting their changes."""

from collections import Counter, defaultdict

if __package__:
    from .citation_frame import histories, sha
    from .intent import sources
    from .portfolios import P, read
else:
    from citation_frame import histories, sha
    from intent import sources
    from portfolios import P, read

FOLDER = P / "questions"


def tsv(file):
    return [s.split("\t") for s in (FOLDER / file).read_text(encoding="utf-8").splitlines()]


def frame():
    reports = [r for r in read(P / "channel-readings.csv") if int(r["either"])]
    labels = tsv("channel-targets.tsv")
    assert len(reports) == len(labels) == 92
    tasks, events = sources()
    conversations = defaultdict(list)
    for t in events:
        conversations[t["task"]].append(t["event"])
    known = {r["landing"] for r in tasks.values()}
    projects = {r["project"] for r in reports}
    histories_by_project = {r["project"]: r for r in histories() if r["project"] in projects}
    table = []
    for report, (n, code, terms, claim, reason) in zip(reports, labels):
        assert report["n"] == n
        assert len(code) == 2 and code[0] in "DAI" and code[1] in "SEP"
        terms = terms.split(",")
        assert 2 <= len(terms) <= 5 and all(t == t.strip() and t for t in terms)
        assert len({q.lower() for q in terms}) == len(terms)
        assert claim.endswith(".") and (reason == "-" or reason.endswith("."))
        unit = report["unit"]
        history = histories_by_project[report["project"]]
        idx = int(report["event"])
        assignment = ""
        question = None
        if report["source"] == "conversation":
            assignment = unit
            row = tasks[assignment]
            canonical = {"apple/swift-syntax": "swiftlang/swift-syntax"}
            assert row["project"] == canonical.get(report["project"], report["project"])
            landing = row["landing"]
            question = events[idx - 1]
            assert all(
                question[a] == b
                for a, b in [
                    ("task", assignment),
                    ("url", report["url"]),
                    ("scrubbed", report["sha"]),
                ]
            )
            assert question["at"] == int(report["time"])
            pos = next(i for i, r in enumerate(history["events"]) if r[0] == landing)
            cut = question["cut"]
            assert cut >= history["events"][pos][1]
            available = [v for v in conversations[assignment] if v != idx]
        else:
            pos = idx
            assert report["source"] == "git"
            landing = unit
            assert landing not in known
            assert history["events"][pos][:2] == [unit, int(report["time"])]
            cut = int(report["time"])
            available = []
        assert pos > 0
        table.append(
            dict(
                n=int(n),
                at=int(report["time"]),
                project=report["project"],
                url=report["url"],
                landing=landing,
                position=pos,
                parent=history["events"][pos - 1][0],
                cut=cut,
                tip=history["tip"],
                later=len(history["events"]) - pos - 1,
                task=assignment,
                source=report["source"],
                event=idx,
                other=available,
                partial=question["partial"] if question else None,
                grades=report["grade"] + report["again_grade"],
                both=int(report["both"]),
                code=code,
                terms=terms,
                claim=claim,
                reason=reason,
                sha=report["sha"],
                channel=report["channel"],
                again=report["again_channel"],
                private=int(report["private"]),
                again_private=int(report["again_private"]),
                target=sha("\t".join((n, code, ",".join(terms), claim, reason))),
            )
        )
    assert len({r["n"] for r in table}) == 92 and len({r["landing"] for r in table}) == 86
    assert sum(r["both"] for r in table) == 81
    assert sum(bool(r["task"]) for r in table) == 64
    return table, events, histories_by_project


if __name__ == "__main__":
    data, _, _ = frame()
    print("Targets", len(data), Counter((v["code"], v["both"]) for v in data))
