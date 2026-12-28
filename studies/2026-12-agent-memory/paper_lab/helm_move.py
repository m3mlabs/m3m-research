"""Hold the Helm versions and content fixed and vary the response to the move."""

import hashlib
import json
import tempfile
from pathlib import Path

from field_lab.history import git, show
from native_lab.world import isolated

from .citation_review import BINARY, invoke
from .collect import sha, write
from .design import ROOT
from .helm_history import LATER, MOVE, NEW, NOTE, NT, OLD, OPEN, OT, REPO, START
from .routes import prepare
from .workspace import CLI

PRE = show(REPO, "rev-parse", MOVE + "^1")
KEYS = (START, PRE, MOVE, OPEN, LATER)
VERSIONS = {OLD, OT, NEW, NT}


def catalog():
    rows = {}
    links = set()
    for rev in KEYS:
        regular = {}
        omitted = []
        for record in git(REPO, "ls-tree", "-rz", rev).decode().rstrip("\0").split("\0"):
            meta, name = record.split("\t")
            mode, kind, blob = meta.split()
            assert kind == "blob" and not {".git", ".", "..", ""}.intersection(
                name.lower().split("/")
            )
            assert not set("\\![]*?\n\r").intersection(name)
            if mode == "120000":
                omitted.append(name)
                links.add(name)
            else:
                assert mode in ("100644", "100755")
                regular[name] = blob
        rows[rev] = regular, omitted
    assert all(not links.intersection(reg) for reg, _ in rows.values())
    return rows, links


def visits(repo, g, sizes, wide):
    catalogues, links = catalog()
    if wide:
        g("config", "core.symlinks", "false")
        (repo / ".git/info/sparse-checkout").write_text(
            "/*\n" + "".join("!/" + x + "\n" for x in sorted(links))
        )
        g("read-tree", "-mu", "HEAD")

    def visit(rev):
        g("checkout", "-qB", "main", rev)
        regular, omitted = catalogues[rev]
        chosen = set(regular) if wide else VERSIONS.intersection(regular)
        actual = set()
        for leaf in repo.rglob("*"):
            path = leaf.relative_to(repo)
            if ".git" in path.parts:
                continue
            assert not leaf.is_symlink()
            if not leaf.is_file():
                continue
            buf = leaf.read_bytes()
            key = path.as_posix()
            assert hashlib.sha1(b"blob %d\0" % len(buf) + buf).hexdigest() == regular[key]
            actual.add(key)
        assert actual == chosen
        record = dict(
            files=len(actual),
            omitted_links=len(omitted),
            inventory=hashlib.sha256(
                json.dumps(sorted((p, regular[p]) for p in actual)).encode()
            ).hexdigest(),
        )
        assert sizes.setdefault(rev, record) == record

    return visit


def measure(call):
    x = call("drift", "--all", "--max-rows", "all")
    groups = x["groups"]
    if not groups:
        return None
    (row,) = groups
    (msg,) = row["raises"]
    assert msg["reason"] == NOTE and msg["tier"] == "confirmed"
    (spot,) = msg["sides"]
    return {k: spot[k] for k in ("resolution", "path", "found", "drifted", "start", "end")}


def run(root, wide):
    sizes = {}
    repo, g = prepare(root, REPO, VERSIONS, START)
    select = visits(repo, g, sizes, wide)
    jobs = []
    for i, target in enumerate([OLD + ":73-75", OT + ":221"]):
        for act in [False, True]:
            env = isolated(root / str(len(jobs)))

            def call(*args):
                return invoke(CLI, repo, env, *args)

            select(START)
            msg = call("link", target, "--reason", NOTE)
            uid = msg["id"]
            assert call("confirm", uid, "--expect", msg["token"])["tier"] == "confirmed"
            select(PRE)
            past = measure(call)
            select(MOVE)
            moved = measure(call)
            if act:
                current = call("show", uid)
                (side,) = current["sides"]
                anchor = side["basis"]
                text = (repo / side["found"]).read_text().splitlines()
                assert anchor == "\n".join(text[side["start"] - 1 : side["end"]])
                assert current["reason"] == NOTE and side["resolution"] == "moved"
                done = call("confirm", uid, "--expect", current["token"])
                assert done["tier"] == "confirmed"
                assert call("show", uid)["reason"] == NOTE
            post = measure(call)
            select(OPEN)
            prior = measure(call)
            loc = [NEW + ":76", NT + ":219"][i]
            lookup = call("lookup", loc)
            seen = any(x["reason"] == NOTE for s in lookup["sites"] for x in s["raises"])
            select(LATER)
            after = measure(call)
            changes = call("review", "HEAD^1..HEAD", "--max-rows", "all")
            assert changes["selection"]["base"] == OPEN
            assert all(x["id"] == uid and x["reason"] == NOTE for x in changes["mems"])
            jobs.append(
                dict(
                    site=target,
                    confirm=act,
                    before=past,
                    move=moved,
                    post=post,
                    prior=prior,
                    lookup=seen,
                    after=after,
                    review=[
                        dict(sections=m["sections"], unchanged=m["content_unchanged"])
                        for m in changes["mems"]
                    ],
                )
            )
            print("wide", wide, "trial", len(jobs), flush=True)
    return dict(wide=wide, inventory=sizes, runs=jobs)


if __name__ == "__main__":
    assert sha(CLI) == BINARY
    data = dict(binary=BINARY, text=NOTE, versions=list(KEYS), cases=[])
    for wide in (False, True):
        with tempfile.TemporaryDirectory(prefix="move-check-") as td:
            data["cases"].append(run(Path(td).resolve(), wide))
    dest = ROOT / "paper/helm-move.json"
    if dest.is_file():
        assert json.loads(dest.read_text()) == data
    else:
        write(dest, data)
    print("Complete")
