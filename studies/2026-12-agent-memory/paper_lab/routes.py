"""Measure actual m3m hook behavior on code revisited in pre-opening public history."""

import argparse
import concurrent.futures
import json
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

from field_lab.history import git
from native_lab.world import command, isolated
from replay_lab.links import HUNK, source_path
from replay_lab.opening import assignments
from replay_lab.sources import RAW, repositories
from replay_lab.timeline import load

from .design import ROOT
from .ranking import diff, index
from .workspace import CLI


def substantive(content):
    content = content.strip()
    return bool(re.search(rb"[A-Za-z0-9_]{3}", content)) and not content.startswith(
        (b"#", b"//", b"/*", b"* ", b"<!--")
    )


def windows(mirror, prior):
    blocks = []
    for name in sorted(set(p for p in prior["paths"] if source_path(p))):
        body = diff(mirror, prior, [name])
        pos = stop = None
        group = []
        for line in body.split(b"\n"):
            if match := HUNK.match(line):
                if group:
                    blocks.append((name, group[0], group[-1]))
                group = []
                pos = int(match[3])
                stop = pos + int(match[4] or 1)
            elif pos is not None and pos < stop and line.startswith(b"+"):
                if substantive(line[1:]):
                    group.append(pos)
                pos += 1
        if group:
            blocks.append((name, group[0], group[-1]))
    return blocks


def targets():
    records = load(RAW)
    starts = {r["id"]: r for r in assignments(RAW, records)}
    past = {r["id"]: r for r in records}
    repos = {name: path.resolve() for name, path, _ in repositories(RAW)}
    pairs = []
    for k, lead in sorted(index(RAW / "opening-leads.jsonl").items()):
        if not lead["witnesses"]:
            continue
        target = min(lead["witnesses"], key=lambda x: (x["previous"], x["path"], x["old"]))
        reader = starts[k]
        author = past[target["previous"]]
        if reader["repo"] != author["repo"] or author["available"] + 7 * 86400 > reader["created"]:
            raise ValueError("Temporal check failed")
        pairs.append((repos[reader["repo"]], author, reader, target))
    assert len(pairs) == 256
    return pairs


def prepare(root, mirror, files, rev):
    repo = root / "checkout"
    repo.mkdir()
    safe = isolated(root / "control")

    def g(*args):
        return command(repo, safe, "git", *args)

    g("init", "--quiet", "--template=", "--initial-branch=main")
    g("config", "core.hooksPath", "/dev/null")
    g("config", "core.sparseCheckout", "true")
    g("config", "core.sparseCheckoutCone", "false")
    g("config", "core.autocrlf", "false")
    g("config", "gc.auto", "0")
    g("remote", "add", "origin", "https://example.invalid/public/work.git")
    # Local read-only object source. No agent sees the operator mirrors.
    objects = Path(
        git(mirror, "rev-parse", "--path-format=absolute", "--git-path", "objects").decode().strip()
    )
    if not objects.is_dir():
        raise ValueError("Object store unavailable")
    info = repo / ".git/info"
    info.mkdir(exist_ok=True)
    (repo / ".git/objects/info/alternates").write_text(str(objects) + "\n")
    for name in files:
        if (
            not re.fullmatch(r"[\w./@+-]+", name)
            or name.startswith(("/", "-"))
            or ".." in Path(name).parts
        ):
            raise ValueError("Unsupported historical filename")
    (info / "sparse-checkout").write_text("".join("/" + n + "\n" for n in sorted(files)))
    g("checkout", "-qB", "main", rev)
    if g("rev-parse", "HEAD").strip() != rev:
        raise ValueError("Expected prior revision")
    return repo, g


def verify_blob(repo, mirror, rev, name, line):
    file = repo / name
    if file.resolve() != file or not file.is_file():
        raise ValueError("Unexpected worktree file")
    original = git(mirror, "show", rev + ":" + name)
    if file.read_bytes() != original:
        raise ValueError("Worktree differs from archived blob")
    return original.split(b"\n")[line - 1]


def hook(repo, env, key, tool, answer, needle="Recorded under", *, detail=None):
    def send(verb, event, **kwargs):
        data = dict(cwd=str(repo), session_id=key, hook_event_name=event, **kwargs)
        p = subprocess.run(
            [CLI, "hook", verb, "--harness", "codex"],
            cwd=repo,
            env=env,
            input=json.dumps(data),
            capture_output=True,
            text=True,
            timeout=50,
        )
        if p.returncode:
            return "", p.returncode
        if event == "SessionStart":
            return p.stdout, 0
        text = (
            json.loads(p.stdout).get("hookSpecificOutput", {}).get("additionalContext", "")
            if p.stdout.strip()
            else ""
        )
        return text, 0

    opening, rc0 = send("session-start", "SessionStart", source="startup")
    result, rc1 = send(
        "read",
        "PostToolUse",
        tool_name="Bash",
        tool_input={"command": tool},
        tool_response={"stdout": answer, "stderr": "", "interrupted": False},
    )
    if detail is not None:
        detail.update(opening=opening, read=result)
    return dict(
        start=needle in opening,
        delivered=needle in result,
        chars=len(result),
        rc=[rc0, rc1],
        warn=bool(result.strip()),
    )


def inspect(repo, env, path, line, commands):
    out = {
        key: hook(repo, env, "revisit-" + key, tool, reply)
        for key, (tool, reply) in commands.items()
    }
    found = json.loads(command(repo, env, CLI, "lookup", f"{path}:{line}", "--json"))
    out["lookup"] = any(
        "Recorded under" in r["reason"] for s in found["sites"] for r in s["raises"]
    )
    status = json.loads(command(repo, env, CLI, "status", "--json"))
    out["unsettled"] = status["unsettled_endpoints"]["count"]
    rows = status["proposed"]["entries"]
    out["visible"] = len(rows)
    out["drift"] = sum(bool(s.get("drifted")) for row in rows for s in row["sides"])
    return out


def replay(mirror, prior, current, witness, *, recover=False):
    from .endpoint import attempt, compare_distant, repair

    k = current["id"]
    name = witness["path"]
    was = witness["was"]
    at = witness["old"]
    rev = prior["landing"]
    present = current["base"]
    hunks = windows(mirror, prior)
    choices = dict(first=hunks[:1], wider=hunks[:8], oracle=[(name, was, was)])
    files = {p for rows in choices.values() for p, _, _ in rows}
    message = (
        f"Recorded under {prior['pr']}. Consult that change and its tests when revising this code."
    )
    with tempfile.TemporaryDirectory(prefix="readback-") as d:
        root = Path(d).resolve()
        repo, g = prepare(root, mirror, files, rev)
        before = verify_blob(repo, mirror, rev, name, was)
        env = {}
        seeds = {}
        for method, spans in choices.items():
            selections = [f"{p}:{a}-{b}" for p, a, b in spans]
            seeds[method] = dict(
                spans=spans, covered=any(p == name and a <= was <= b for p, a, b in spans)
            )
            if not spans:
                seeds[method]["failed"] = "no eligible span"
                continue
            if method == "wider" and spans == choices["first"]:
                continue
            env[method] = isolated(root / method)
            res = subprocess.run(
                [CLI, "link", *selections, "--reason", message, "--json"],
                env=env[method],
                cwd=repo,
                capture_output=True,
                text=True,
                timeout=45,
            )
            if res.returncode:
                if recover:
                    fixed = repair(repo, spans)
                    seeds[method]["retry"] = fixed
                    retried = attempt(repo, env[method], CLI, fixed, message)
                    if retried is not None:
                        seeds[method]["adjusted"] = len(retried["adjusted"])
                        seeds[method]["covered"] = any(
                            p == name and a <= was <= b for p, a, b in fixed
                        )
                        continue
                seeds[method]["failed"] = res.stderr[:200].replace(str(root), ".")
                del env[method]
            else:
                link = json.loads(res.stdout)
                seeds[method]["adjusted"] = len(link["adjusted"])
        g("merge-base", "--is-ancestor", rev, present)
        g("checkout", "-qB", "main", present)
        line = verify_blob(repo, mirror, present, name, at)
        if line != before:
            raise ValueError("Line identity failed")
        token = min(
            re.findall(rb"[A-Za-z_][A-Za-z0-9_]*|[0-9]+", line), key=lambda s: (-len(s), s)
        ).decode()
        neutral = isolated(root / "reader")
        cmds = {}
        for key, args in [
            ("read", ["sed", "-n", f"{max(1, at - 10)},{at + 10}p", name]),
            ("file", ["rg", "-n", token, name]),
            ("tree", ["rg", "-n", token, "."]),
        ]:
            exe = shutil.which(args[0])
            response = command(repo, neutral, exe, *args[1:])
            if key == "tree":
                assert f"{name}:{at}:" in response
            if key == "file":
                assert re.search(r"(?m)^" + str(at) + ":", response)
            cmds[key] = (" ".join(args), response)
        for method, local in env.items():
            seeds[method].update(inspect(repo, local, name, at, cmds))
        if recover:
            if "oracle" in env and "retry" not in seeds["oracle"]:
                seeds["distant"] = compare_distant(repo, env["oracle"], name, at, CLI, hook)
            else:
                seeds["distant"] = {"absent": "point registration failed"}
        if choices["wider"] == choices["first"]:
            seeds["wider"] = dict(seeds["first"], reused=True)
        return dict(
            id=k,
            prior=prior["id"],
            repo=current["repo"],
            path=name,
            old=was,
            now=at,
            prior_commit=rev,
            current_commit=present,
            hunks=len(hunks),
            symbol=token,
            bytes={k: len(z.encode()) for k, (_, z) in cmds.items()},
            **seeds,
        )


def run(folder, workers, limit, recover=False):
    folder.mkdir(parents=True, exist_ok=True)
    jobs = targets()[:limit]

    def one(args):
        dest = folder / (args[2]["id"] + ".json")
        if not dest.exists():
            r = replay(*args, recover=recover)
            dest.write_text(json.dumps(r, sort_keys=True, separators=(",", ":")) + "\n")
        return dest

    with concurrent.futures.ThreadPoolExecutor(workers) as pool:
        for i, _ in enumerate(pool.map(one, jobs), 1):
            if i % 20 == 0:
                print(i, "verified opportunities", flush=True)
    if len(jobs) == 256:
        txt = "".join((folder / (r[2]["id"] + ".json")).read_text() for r in jobs)
        dest = ROOT / ("paper/repair-routes.jsonl" if recover else "paper/routes.jsonl")
        if dest.exists():
            if txt != dest.read_text():
                raise ValueError("Different route readback")
        else:
            dest.write_text(txt)
    print(len(jobs), "recorded", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", required=True, type=Path)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--limit", type=int, default=256)
    p.add_argument("--recover", action="store_true")
    a = p.parse_args()
    run(a.out.resolve(), a.workers, a.limit, a.recover)
