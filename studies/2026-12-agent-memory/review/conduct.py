"""A private commit and collection chronology. No authors, paths or client messages."""

import argparse
import collections
import csv
import datetime
import hashlib
import io
import json
import re
import subprocess
from pathlib import Path

if __package__:
    from . import local_window
else:
    import local_window

ROOT = Path(__file__).resolve().parents[1]
STORE = ROOT / "paper"
LOG = STORE / "conduct-plans.csv"
RECEIPTS = STORE / "conduct-receipts.csv"
SCHEDULE = {
    "contracts": ("registration", 480),
    "writers": ("registration-handoff", 128),
    "handoff": ("registration-handoff", None),
    "additional": ("registration-handoff", None),
    "field": ("registration-extensions", 113),
    "joined": ("registration-extensions", 128),
    "inline": ("same-information", 128),
    "authors": ("registration-public", 166),
    "local": ("registration-public", 1002),
    "strong": ("registration-extensions", 501),
    "direct": ("public-sensitivity", 501),
    "triage_author": ("triage", 114),
    "triage": ("triage", 342),
    "ownership": ("ownership", 192),
    "replication": ("replication", 642),
    "continuity": ("continuity", 128),
    "tickets": ("tickets", 337),
    "merge": ("merge", 128),
    "unmarked": ("unmarked", 446),
    "slate_writer": ("shortlist", 2409),
    "slate_reader": ("shortlist", 4872),
    "ratify-qwen": ("ratification", 768),
    "ratify-opus": ("ratification", 768),
    "supersession": ("supersession", 3072),
    "receipts": ("receipts", 5760),
    "units": ("units", 1152),
    "queue_writer": ("allocation", 5152),
    "queue_reader": ("allocation", 4480),
    "late_writer": ("at-review", 3030),
    "late_reader": ("at-review", 1236),
    "quiet": ("quiet-search", 5184),
    "forecast": ("prospective", 867),
    "integration": ("second-writer", 844),
    "argo": ("argo", 1600),
}


def utc(t):
    return datetime.datetime.fromtimestamp(t, tz=datetime.timezone.utc).isoformat(
        timespec="seconds"
    )


def digest(body):
    return hashlib.sha256(body).hexdigest()


def load(p):
    return json.loads(p.read_bytes())


def read(p):
    with p.open(encoding="utf-8", newline="") as h:
        return list(csv.DictReader(h))


def save(p, rows):
    if not rows:
        raise RuntimeError("Cannot create an empty inventory")
    file = io.StringIO()
    tab = csv.DictWriter(file, fieldnames=list(rows[0]), lineterminator="\n")
    tab.writeheader()
    tab.writerows(rows)
    encoded = file.getvalue().encode()
    if p.exists():
        assert p.read_bytes() == encoded
    else:
        p.write_bytes(encoded)


def plans(repository):
    def git(*args):
        return subprocess.check_output(["git", "-C", str(repository), *args])

    for md in sorted(STORE.glob("*.md")):
        short = md.relative_to(ROOT).as_posix()
        revs = git("log", "--reverse", "--format=%H %ct", "--", short).decode().splitlines()
        assert revs, short
        for i, rev in enumerate(revs, 1):
            revision, when = rev.split()
            source = git("show", revision + ":" + short)
            yield dict(
                plan=md.stem, version=i, utc=utc(int(when)), commit=revision, sha256=digest(source)
            )
        assert (repository / short).read_bytes() == source == md.read_bytes(), short


def stamp(panel, job, arm, rep, attempt, model, path, opened="", session="", status="sealed"):
    return dict(
        panel=panel,
        id=job,
        arm=arm,
        copy=rep,
        attempt=attempt,
        model=model,
        state=status,
        requested_utc=opened,
        receipt_utc=utc(path.stat().st_mtime),
        sha256=digest(path.read_bytes()),
        session_sha256=session,
        response_sha256=digest(load(path)["visible"].encode())
        if panel
        in (
            "authors",
            "local",
            "direct",
            "strong",
            "triage",
            "triage_author",
            "replication",
            "forecast",
            "integration",
            "argo",
            "ratify-qwen",
            "ratify-opus",
            "supersession",
            "receipts",
            "units",
            "quiet",
            "queue_reader",
        )
        and status != "incomplete"
        else "",
    )


def native(root, collection, relative):
    for req in sorted((root / relative).glob("*/*/try*/request.json")):
        d = load(req)
        folder = req.parent
        job = folder.parent.parent.name
        arm = folder.parent.name
        assert d["id"] == job and re.fullmatch("try[0-9]+", folder.name)
        panel = (
            "writers" if collection == "handoff" and arm in ("capture", "upkeep") else collection
        )
        signature = (panel, job, arm, "", int(folder.name[3:]), d["model"])
        complete = folder / "complete.json"
        start = utc(d["t"]) if "t" in d else ""
        if not complete.exists():
            yield stamp(*signature, req, start, status="incomplete")
        else:
            hashes = load(complete)["hashes"]
            assert digest(req.read_bytes()) == hashes["request.json"]
            yield stamp(*signature, complete, start, hashes["session.json"])


def fixed(root):
    for panel, stem, folder, model in (
        ("ratify-qwen", "ratify", root / "ratification/qwen", "qwen4"),
        ("ratify-opus", "ratify", root / "ratification/opus", "opus"),
        ("supersession", "supersession", root / "supersession/ratification/qwen", "qwen4"),
        ("receipts", "receipts", root / "receipts/ratification/qwen", "qwen4"),
        ("units", "units", root / "units/ratification/qwen", "qwen4"),
        ("quiet", "quiet", root / "quiet/ratification/qwen", "qwen4"),
    ):
        if panel in ("receipts", "units", "quiet") and not folder.exists():
            continue
        jobs = [
            json.loads(s)
            for s in (STORE / (stem + "-plan.jsonl")).read_text(encoding="utf-8").splitlines()
        ]
        paths = sorted(folder.glob("*.json"))
        assert len(paths) <= len(jobs)
        for q, f in zip(jobs, paths):
            r = load(f)
            assert f.name == f"{q['seq']:04d}.json" and r["assignment"] == q
            assert r["request_hash"] == q["request_hash"]
            yield stamp(
                panel, q["id"], q["arm"], "", r.get("attempt", 0), model, f, utc(r["started"])
            )
        if model == "opus":
            for trace in sorted((folder / "receipts").glob("*/try*/trace.jsonl")):
                index = int(trace.parent.parent.name)
                attempt = int(trace.parent.name[3:])
                if index <= len(paths) and load(paths[index - 1])["attempt"] == attempt:
                    continue
                q = jobs[index - 1]
                yield stamp(
                    panel, q["id"], q["arm"], "", attempt, model, trace, status="incomplete"
                )
    for f in sorted((root / "argo" / "reviews").glob("*.json")):
        r = load(f)
        assert f.name == f"{r['block']:03d}-{r['sequence']:02d}.json"
        yield stamp(
            "argo",
            "argoproj__argo-4881",
            r["arm"] + "_" + r["state"],
            r["block"],
            0,
            "qwen4",
            f,
            status="reuse" if r["reuse"] else "sealed",
        )
    for f in sorted((root / "predict" / "output").glob("*.json")):
        r = load(f)
        assert r["id"] == f.stem
        yield stamp("forecast", f.stem, "author", "", 0, "qwen4", f)
    for panel, folder in [
        ("authors", "authors"),
        ("local", "readers"),
        ("direct", "direct"),
        ("strong", "strong"),
        ("triage", "triage"),
        ("replication", "replication"),
    ]:
        for f in sorted((root / "real" / folder).glob("*.json")):
            if f.name == "preflight.json":
                continue
            rec = load(f)
            if panel == "authors":
                yield stamp(panel, rec["origin"], "author", "", 0, "qwen4", f)
                continue
            writer = panel == "triage" and f.name.endswith(".author.json")
            sub = "triage_author" if writer else panel
            arm = "author" if writer else rec["arm"]
            rep = "" if writer else rec["copy"]
            model = "opus" if panel in ("strong", "triage", "replication") else "qwen4"
            attempt = ""
            if model == "opus" and not rec.get("reuse"):
                channel = "writer" if writer else arm
                if panel == "replication":
                    channel = f"{rep}.{arm}"
                logs = list((f.parent / "receipts" / rec["id"] / channel).glob("try*"))
                if logs:
                    attempt = max(int(path.name[3:]) for path in logs)
            yield stamp(
                sub,
                rec["id"],
                arm,
                rep,
                attempt,
                model,
                f,
                status="reuse" if rec.get("reuse") else "sealed",
            )


def shortlists(root):
    for label, sub in (("slate_writer", "authors"), ("slate_reader", "readers")):
        for path in sorted((root / "shortlist" / sub).glob("*.json")):
            r = load(path)
            if label == "slate_writer":
                key, arm, rep = r["plan"]["head"], "author", ""
                assert path.stem == key
                content = r["raw"]
            else:
                job = r["meta"]
                key, arm = job["id"], job["trial"][:-1]
                rep = "repeat" if r["repeat"] else job["trial"][-1]
                stem = "repeat" if r["repeat"] else job["trial"]
                assert path.stem == f"{job['seq']:04d}-{stem}"
                content = json.dumps(r["result"], sort_keys=True, separators=(",", ":"))
            entry = stamp(label, key, arm, rep, 0, "qwen4", path, utc(r["started"]))
            entry["response_sha256"] = digest(content.encode())
            yield entry


def allocations(root):
    folder = root / "allocation"
    for path in sorted((folder / "authors").glob("*.json")):
        v = load(path)
        q = v["assignment"]
        assert path.stem == f"{q['seq']:04d}"
        for rep in ("first", "again"):
            if not v[rep]:
                continue
            key = q["uid"].split("-", 1)[1]
            rec = stamp("queue_writer", q["id"], key, rep, 0, "qwen4", path, utc(v[rep]["started"]))
            content = json.dumps(v[rep]["result"], sort_keys=True, separators=(",", ":"))
            rec["response_sha256"] = digest(content.encode())
            yield rec
    for path in sorted((folder / "ratification/qwen").glob("*.json")):
        r = load(path)
        q = r["assignment"]
        assert path.stem == f"{q['seq']:04d}" and r["request_hash"] == q["request_hash"]
        yield stamp("queue_reader", q["id"], q["arm"], "", 0, "qwen4", path, utc(r["started"]))


def after_search(root):
    base = root / "at-review"
    for kind, where in (("late_writer", "authors"), ("late_reader", "readers")):
        for path in sorted((base / where).glob("*.json")):
            r = load(path)
            if where == "authors":
                q = r["plan"]
                assert path.stem == f"{q['seq']:04d}-{q['slot']}"
                arm, copy, body = "author", q["slot"], r["raw"]
            else:
                q = r["meta"]
                arm = "read"
                suffix = "repeat" if r["repeat"] else q["trial"]
                assert path.stem == f"{q['seq']:04d}-{suffix}"
                copy = "repeat" if r["repeat"] else q["trial"][-1]
                body = json.dumps(r["result"], sort_keys=True, separators=(",", ":"))
            row = stamp(kind, q["id"], arm, copy, 0, "qwen4", path, utc(r["started"]))
            row["response_sha256"] = digest(body.encode())
            yield row


def authors(root):
    base = root / "integration-author"
    observed = {}
    for path in sorted(base.glob("*.json")):
        row = load(path)
        q = row["assignment"]
        assert q["state"] == "enrolled" and path.stem == f"{q['seq']:04d}"
        observed[q["seq"]] = row["attempt"]
        yield stamp(
            "integration", q["id"], "author", "", row["attempt"], "opus", path, utc(row["started"])
        )
    for req in sorted((base / "receipts").glob("*/try*/request.json")):
        rec = load(req)
        q = rec["assignment"]
        attempt = int(req.parent.name[3:])
        if observed.get(q["seq"]) != attempt:
            yield stamp(
                "integration",
                q["id"],
                "author",
                "",
                attempt,
                "opus",
                req,
                utc(rec["started"]),
                status="incomplete",
            )


def timeline(root, partial=False):
    for panel, name in [
        ("contracts", "runs"),
        ("handoff", "handoff"),
        ("additional", "ha"),
        ("joined", "joined"),
        ("inline", "inline"),
        ("field", "field"),
        ("ownership", "ownership"),
        ("continuity", "continuity"),
        ("tickets", "tickets"),
        ("merge", "merge"),
        ("unmarked", "unmarked"),
    ]:
        yield from native(root, panel, name)
    yield from fixed(root)
    if not partial:
        yield from shortlists(root)
        yield from allocations(root)
        yield from after_search(root)
        yield from authors(root)


def verify(docs, trials, partial=False):
    book = collections.defaultdict(list)
    for d in docs:
        assert re.fullmatch("[0-9a-f]{40}", d["commit"])
        book[d["plan"]].append(d)
        assert int(d["version"]) == len(book[d["plan"]])
    for doc, revisions in book.items():
        assert digest((STORE / (doc + ".md")).read_bytes()) == revisions[-1]["sha256"]
    assert {m.stem for m in STORE.glob("*.md")} == book.keys()
    ordered = collections.defaultdict(list)
    for t in trials:
        assert t["panel"] in SCHEDULE and t["state"] in ("sealed", "reuse", "incomplete")
        assert re.fullmatch("[0-9a-f]{64}", t["sha256"])
        assert t["requested_utc"] <= t["receipt_utc"]
        ordered[t["panel"]].append(t)
    for name, (plan, total) in SCHEDULE.items():
        items = [x for x in ordered[name] if x["state"] != "incomplete"]
        valid = [x for x in items if x["state"] != "reuse"]
        assert len(items) == len({(x["id"], x["arm"], x["copy"]) for x in items})
        if name == "forecast" and not partial:
            entries = read(STORE / "forecast-writers.csv")
            assert len(entries) == 898
            total -= sum(r["status"] == "missing" for r in entries)
        if name == "argo" and not partial:
            count = load(STORE / "argo-results.json")["blocks"]
            assert 0 <= count <= 160
            total = count * 10
        if name == "integration" and not partial:
            observed = load(STORE / "author-results.json")["author"]["observed"]
            assert 0 <= observed <= total
            total = observed
            if observed:
                records = read(STORE / "author-sessions.csv")
                assert len(records) == len(items) == observed
                for n, (x, y) in enumerate(zip(items, records)):
                    assert x["sha256"] == y["receipt"] and int(y["seq"]) == n + 1
                    assert x["requested_utc"] and x["requested_utc"] < "2026-12-24T22:00:00+00:00"
                    if n:
                        assert x["requested_utc"] >= items[n - 1]["receipt_utc"]
        if name == "tickets" and not partial:
            report = load(STORE / "ticket-results.json")
            assert 0 <= report["physical"] <= total == report["planned"]
            total = report["physical"]
        if name == "unmarked" and not partial:
            report = load(STORE / "unmarked-results.json")
            assert 0 <= report["observed"] <= total == report["planned"]
            total = report["observed"]
            assert all(item["requested_utc"] for item in items)
            for job in {item["id"] for item in items}:
                assert (
                    min(item["requested_utc"] for item in items if item["id"] == job)
                    < "2026-12-24T17:10:00+00:00"
                )
        if name == "merge" and not partial:
            report = load(STORE / "merge-results.json")
            assert report["sessions"] + report["missing"] == total
            total = report["sessions"]
        if (
            name.startswith("ratify-") or name in ("supersession", "receipts", "units", "quiet")
        ) and not partial:
            report = load(STORE / (name + "-results.json"))
            assert 0 <= report["calls"] <= total
            total = report["calls"]
            if total:
                stage = read(STORE / (name + "-sessions.csv"))
                assert len(stage) == total
                for n, (x, y) in enumerate(zip(items, stage), 1):
                    assert int(y["seq"]) == n
                    assert x["sha256"] == y["receipt"] and x["requested_utc"]
                    assert (x["id"], x["arm"]) == (y["id"], y["arm"])
                    if name == "supersession" and n % 6 == 1:
                        assert x["requested_utc"] < "2026-12-24T10:00:00+00:00"
                    if name == "receipts" and n % 9 == 1:
                        assert x["requested_utc"] < "2026-12-24T17:10:00+00:00"
                    if name == "units" and n % 6 == 1:
                        assert x["requested_utc"] < "2026-12-24T17:45:00+00:00"
                    if name.startswith("ratify-") and n % 2:
                        assert x["requested_utc"] < "2026-12-24T06:20:00+00:00"
                    if n > 1:
                        assert x["requested_utc"] >= items[n - 2]["receipt_utc"]
                    assert (
                        y["model"]
                        == {"qwen4": "Qwen4-35B-A3B-4bit", "opus": "claude-opus-5-5"}[x["model"]]
                    )
        if name.startswith("queue_") and not partial:
            count = load(STORE / "queue-results.json")["calls"][name]
            assert 0 <= count <= total
            total = count
            if total:
                stage = read(STORE / (name + "-sessions.csv"))
                assert len(stage) == total
                for n, (x, y) in enumerate(zip(items, stage)):
                    assert x["sha256"] == y["receipt"] and x["requested_utc"]
                    if n and x["copy"] != "again":
                        assert x["requested_utc"] >= items[n - 1]["receipt_utc"]
                    if x["copy"] == "again":
                        assert (
                            items[n - 1]["copy"] == "first"
                            and items[n - 1]["sha256"] == x["sha256"]
                        )
                        assert x["requested_utc"] >= items[n - 1]["requested_utc"]
        if name.startswith("late_") and not partial:
            count = load(STORE / "late-results.json")["costs"]["calls"][name]
            assert 0 <= count <= total
            total = count
            if valid:
                assert all(x["requested_utc"] for x in valid)
        if not partial and total is not None:
            assert len(items) == total, (name, len(items), total)
        if not valid:
            continue
        first = min(x["requested_utc"] or x["receipt_utc"] for x in valid)
        registered = book[plan][0]["utc"]
        print(
            name,
            len(valid),
            "calls,",
            len(items) - len(valid),
            "reused,",
            len(ordered[name]) - len(items),
            "incomplete,",
            "plan",
            registered[5:19],
            "first",
            first[5:19],
            "last",
            max(x["receipt_utc"] for x in valid)[5:19],
        )
        assert registered <= first, (plan, name)
        if name == "ratify-opus":
            for earlier, limit in [("tickets", 337), ("merge", 128)]:
                done = [r for r in ordered[earlier] if r["state"] == "sealed"]
                assert len(done) == limit and max(r["receipt_utc"] for r in done) <= first
        if name == "unmarked":
            done = [r for r in ordered["ratify-opus"] if r["state"] == "sealed"]
            assert len(done) == 768 and max(r["receipt_utc"] for r in done) <= first
        if name == "integration":
            done = [r for r in ordered["unmarked"] if r["state"] == "sealed"]
            assert len(done) == 446 and max(r["receipt_utc"] for r in done) <= first
        if name == "receipts" and not partial:
            for earlier in ("slate_reader", "slate_writer"):
                done = [r for r in ordered[earlier] if r["state"] == "sealed"]
                assert len(done) == SCHEDULE[earlier][1]
                assert max(r["receipt_utc"] for r in done) <= first
        if name == "units":
            done = [r for r in ordered["receipts"] if r["state"] == "sealed"]
            assert len(done) == 5760 and max(r["receipt_utc"] for r in done) <= first
        if name == "quiet":
            for prior in ("late_writer", "late_reader"):
                done = ordered[prior]
                assert len(done) == SCHEDULE[prior][1]
                assert max(r["receipt_utc"] for r in done) <= first
        if name.startswith("queue_"):
            prior = "units" if name == "queue_writer" else "queue_writer"
            done = ordered[prior]
            assert len(done) == SCHEDULE[prior][1] and max(r["receipt_utc"] for r in done) <= first
        also = {
            "integration": (
                "prospective",
                "release-writing",
                "format-sensitivity",
                "issue-first",
                "second-writer",
            ),
            "forecast": ("release-writing", "evidence-distance", "age"),
            "argo": ("release-writing", "prospective"),
            "ownership": ("continuity", "continuity-release"),
            "continuity": (
                "continuity-release",
                "clock-extension",
                "second-read",
                "reward",
                "final-checks",
            ),
            "triage_author": ("triage-content", "triage-decisions"),
            "replication": ("return-to-base", "clock-extension", "final-checks"),
            "tickets": ("ticket-reading", "final-checks", "available", "notification-links"),
            "merge": ("merge", "claims", "ownership", "identifiers"),
            "unmarked": ("triage", "triage-decisions", "tickets", "unmarked"),
            "receipts": ("converter-mistakes", "units", "allocation"),
            "slate_writer": ("shortlist", "return-reading"),
            "slate_reader": ("shortlist", "return-reading"),
        }
        for supplement in also.get(name, ()):
            assert book[supplement][-1]["utc"] <= first, (supplement, name)
        if not partial and name in {
            "contracts",
            "joined",
            "handoff",
            "inline",
            "writers",
            "additional",
            "ownership",
            "continuity",
            "field",
            "tickets",
            "merge",
            "unmarked",
        }:
            filename = {
                "contracts": "sessions",
                "writers": "handoff-writers",
                "additional": "additional-writers",
                "ownership": "ownership-writers",
            }.get(name, name + "-sessions")
            if name == "field":
                filename = "field-repairs"
            rows = read(STORE / (filename + ".csv"))
            if rows and "session_hash" in rows[0]:
                actual = {r["session_hash"] for r in rows if r["session_hash"]}
                expected = {x["session_sha256"] for x in valid}
                assert actual == expected, (name, len(actual), len(expected))
        elif not partial and name == "argo":
            records = (
                json.loads(s) for s in (STORE / "argo-replies.jsonl").read_text().splitlines()
            )
            reported = {(str(r["block"]), r["arm"] + "_" + r["state"]): r["reply"] for r in records}
            assert reported == {(str(r["copy"]), r["arm"]): r["response_sha256"] for r in items}
        elif not partial:
            filename = {
                "authors": "authors",
                "triage_author": "triage-writers",
                "forecast": "forecast-writers",
                "integration": "author-sessions",
            }.get(name, name + "-repairs")
            if name.startswith(("ratify-", "slate_", "queue_", "late_")) or name in (
                "supersession",
                "receipts",
                "units",
                "quiet",
            ):
                filename = name + "-sessions"
            responses = read(STORE / (filename + ".csv"))
            if name == "forecast":
                responses = [r for r in responses if r["status"] not in ("no_site", "missing")]
            left = {
                (
                    r["origin"] if name == "authors" else r["id"],
                    r.get("arm", "author"),
                    r.get("copy", ""),
                ): r["response"]
                for r in responses
            }
            right = {(r["id"], r["arm"], str(r["copy"])): r["response_sha256"] for r in items}
            assert len(responses) == len(items) and left == right, name
            if name.startswith(("slate_", "late_")):
                assert {t["receipt"] for t in responses} == {t["sha256"] for t in items}
                assert all(t["requested_utc"] for t in items)
    if not partial:
        seal = local_window.lock()
        if seal:
            assert book["local-window"][0]["utc"] <= seal["at"]
        print("Local calls by period", local_window.verify(ordered, seal))
    print(len(book), "plans.", len(trials), "receipt entries.")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--git-root", type=Path)
    p.add_argument("--private", type=Path)
    p.add_argument("--partial", action="store_true")
    args = p.parse_args()
    if args.git_root:
        if not args.private:
            p.error("Supply the private receipt root")
        docs = list(plans(args.git_root))
        audit = list(timeline(args.private, args.partial))
        verify(docs, audit, args.partial)
        if not args.partial:
            save(LOG, docs)
            save(RECEIPTS, audit)
    else:
        verify(read(LOG), read(RECEIPTS))
