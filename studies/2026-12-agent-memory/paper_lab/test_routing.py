"""Route the net changes already evaluated in the later-test study to earlier tests."""

import argparse
import json
import shutil
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from field_lab.history import git
from native_lab.world import command, isolated, service

from .accumulation import PTR, replica, text_ok
from .after_plan import frame
from .after_run import read_body
from .attribution import collect
from .collect import sha, write
from .effects import DEST, bundle, lines_of
from .packets import tag
from .real import population
from .represent import sections
from .score import get, lines
from .sequence import checkout
from .survival import change, overlay
from .workspace import CLI

SERVER = CLI.with_name("m3m-server")
SERVER_SHA = "e2664d1f1bf9e54e81ea0492663675add8206006e3f70973e2dc7bec23f66011"
BUILDS = {
    "installed": "96a286c1471bbe994cd9f11adaa23b1d1e7dd2ce3a97e3bc4b49a61457d2ac59",
    "study": "86ba4345d3ccda6f333b7530af44d31f4005de2d1de698447d4605ae70c13be3",
}


def plan():
    queue = {}
    for row in lines_of("after-inputs"):
        if row["grade"] and row["variant"]:
            v = queue.setdefault((row["id"], row["variant"], 0), set())
            v.add("control" if row["panel"] == "reference" else "submission")
    for row in lines_of("after-reverse"):
        if row["mode"] == "undo" and row["runs"][0]["status"] != "patch_conflict":
            assert row["runs"][0] == row["runs"][1]
            queue[row["id"], row["variant"], row["number"]] = {"undo"}
    assert len(queue) == 667
    rows = [
        dict(id=k, variant=sig, undo=n, panels=sorted(v))
        for (k, sig, n), v in sorted(queue.items())
    ]
    return bundle(rows, lambda r: r["id"])


def install(root, repo, g, programs, seeds, mirror, url, credentials):
    # The reasons and locations must refer only to the original landing.
    stores = {}
    for name, cli in programs.items():
        env = isolated(root / name)
        assert command(root, env, cli, "--version").strip() == "m3m 0.1.2"
        if name == "installed":
            assert url.startswith("http://127.0.0.1:")
            command(
                repo,
                dict(env, M3M_SERVICE_TOKEN=credentials["editor"]),
                cli,
                "init",
                "--service",
                url,
            )
        stores[name] = env
    written = {}
    for s in seeds:
        rev = s["commit"]
        g("checkout", "-qB", "main", rev)
        assert g("rev-parse", "HEAD").strip() == rev and s["written"]
        message = PTR.format(slot=s["slot"], short=rev[:11])
        assert tag(message) == s["tag"] and message not in written
        for loc in s["registered"]:
            path = loc.rsplit(":", 1)[0]
            f = repo / path
            assert text_ok(path) and f.resolve() == f
            assert f.read_bytes() == git(mirror, "show", rev + ":" + path)
        for name, cli in programs.items():
            env = stores[name]
            ack = json.loads(
                command(repo, env, cli, "link", *s["registered"], "--reason", message, "--json")
            )
            assert ack["tier"] == "proposed" and len(ack["adjusted"]) == s["adjusted"]
            confirmed = json.loads(
                command(repo, env, cli, "confirm", ack["id"], "--expect", ack["token"], "--json")
            )
            assert confirmed["tier"] == "confirmed" and confirmed["id"] == ack["id"]
        written[message] = s["number"]
    return stores, written


def observe(repo, temp, cli, store, written, base):
    env = replica(store, temp)
    r = json.loads(command(repo, env, cli, "review", "HEAD^1..HEAD", "--max-rows", "all", "--json"))
    assert r["selection"]["base"] == base and r["rule"] == "lines-bytes-v1"
    assert not r.get("branch_retirements") and len(r["mems"]) == r["counts"]["raises"]
    records = []
    for m in r["mems"]:
        assert m["scope"] == "global" and m["tier"] == "confirmed" and "raises" in m["sections"]
        records.append(
            dict(
                number=written[m["reason"]],
                unchanged=m["content_unchanged"],
                total=len(m["sides"]),
                unresolved=sum(q["resolution"] != "resolved" for q in m["sides"]),
            )
        )
    return sorted(records, key=lambda x: x["number"])


def revision(repo, g, control, parent, item, earlier, job):
    base = item["meta"]["base"]
    g("checkout", "-qB", "main", base)
    assert not g("status", "--porcelain")
    files = read_body(parent, job["variant"])
    assert all(text_ok(p) and p.endswith(".py") for p in files)
    overlay(repo, files, set(item["meta"]["test_paths"]))
    eligible = set(files)
    reverse = ""
    if job["undo"]:
        parts = sections(earlier[job["undo"]])
        eligible.update(parts)
        patch = "".join(parts.values())
        assert change(repo, patch, True)
        reverse = tag(patch)
    assert all(text_ok(p) and p.endswith(".py") for p in eligible)
    # The repository is a fresh disposable checkout with system config and hooks disabled.
    assert (
        repo.parent == Path(control["HOME"]).parent.parent
        and g("config", "core.hooksPath").strip() == "/dev/null"
    )
    g("--literal-pathspecs", "add", "-A", "-f", "--", *sorted(eligible))
    fixed = "@" + str(item["meta"]["created"]) + " +0000"
    env = dict(control, GIT_AUTHOR_DATE=fixed, GIT_COMMITTER_DATE=fixed)
    command(repo, env, "git", "commit", "--allow-empty", "--quiet", "-m", "Proposed change")
    assert not g("status", "--porcelain") and g("rev-parse", "HEAD^1").strip() == base
    rev = g("rev-parse", "HEAD").strip()
    paths = g("diff", "--name-only", "--no-ext-diff", "--no-renames", "-z", base, rev).split("\0")
    changed = sorted(p for p in paths if p)
    assert set(changed) <= eligible
    observations = []
    for path in changed:
        x = collect(repo, path, base, rev)
        x["recent"] = g(
            "--literal-pathspecs",
            "log",
            "-5",
            "--format=%H",
            "--first-parent",
            "--no-renames",
            base,
            "--",
            path,
        ).split()
        observations.append(x)
    return dict(**job, base=base, head=rev, reversal=reverse, files=observations)


def main(parent, workers, check):
    programs = {"installed": Path(shutil.which("m3m")), "study": CLI}
    assert {k: sha(p) for k, p in programs.items()} == BUILDS
    assert sha(SERVER) == SERVER_SHA
    dest = parent / "test-routing"
    dest.mkdir(exist_ok=True)
    items = population()
    schedule = list(frame(items))
    assert schedule == lines_of("after-frame")
    steps = {r["head"]: r for r in lines_of("sequence")}
    records = {v["number"]: v for v in lines_of("sequence-links")}
    by_job = bundle(lines_of("after-links"), lambda r: r["id"])
    queue = plan()
    assert queue.keys() == by_job.keys()

    def run(k):
        item = items[k]
        base = item["meta"]["base"]
        mirror = item["mirror"]
        codes = {r["number"] for r in by_job[k]}
        ordered = sorted(codes, key=lambda n: steps[records[n]["commit"]]["step"])
        seeds = [records[n] for n in ordered]
        assert all(steps[s["commit"]]["tree"] == "checked" for s in seeds)
        assert codes <= set(steps[base]["active"]) and steps[base]["tree"] == "checked"
        earlier = {s["number"]: items[s["id"]] for s in seeds}
        file = dest / (k + ".json")
        if check or not file.exists():
            with (
                tempfile.TemporaryDirectory(prefix="test-route-") as tmp,
                service(Path(tmp).resolve() / "loopback", SERVER) as (url, credentials),
            ):
                root = Path(tmp).resolve()
                repo, g = checkout(root, mirror, steps[base])
                control = isolated(root / "local")
                stores, written = install(root, repo, g, programs, seeds, mirror, url, credentials)
                g("checkout", "-qB", "main", base)
                pending = {}
                for name, cli in programs.items():
                    d = json.loads(
                        command(
                            repo, stores[name], cli, "drift", "--all", "--max-rows", "all", "--json"
                        )
                    )
                    pending[name] = sorted(
                        {written[z["reason"]] for v in d["groups"] for z in v["raises"]}
                    )
                out = []
                for i, job in enumerate(queue[k]):
                    state = revision(repo, g, control, parent, item, earlier, job)
                    raised = {
                        name: observe(repo, root / f"{i}-{name}", cli, stores[name], written, base)
                        for name, cli in programs.items()
                    }
                    out.append(
                        dict(
                            **state,
                            eligible=ordered,
                            builds=BUILDS,
                            server=SERVER_SHA,
                            pending=pending,
                            alerts=raised,
                        )
                    )
                if file.exists():
                    assert get(file) == out
                else:
                    write(file, out)
        saved = get(file)
        assert [{key: r[key] for key in queue[k][0]} for r in saved] == queue[k]
        return saved

    total = []
    with ThreadPoolExecutor(workers) as pool:
        for j, chunk in enumerate(pool.map(run, sorted(queue)), 1):
            total.extend(chunk)
            print("Job", j, "of", len(queue), "patches", len(total), flush=True)
    assert len(total) == 667 and all(s["builds"] == BUILDS for s in total)
    lines(DEST / "test-routes.jsonl", total)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--root", type=Path, required=True)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--check", action="store_true")
    a = p.parse_args()
    main(a.root.resolve(), a.workers, a.check)
