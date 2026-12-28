"""Screen copies of Helm Go sources, then build ordinary binaries offline."""

import argparse
import json
import re
import subprocess
from pathlib import Path

from field_lab.history import digest, git
from replay_lab.validate import normalized

from .helm_history import REPO
from .projected import BLOCK
from .projected_review import blobid, bytes_for
from .score import stable

OLD = "b12139a6ecca1798e4a36ffeba5305149e76272a"
MID = "08909e030bac5feae3911c87dc7d9e0261a43856"
FIX = "0ddbd8b07b55c2a9120ca2a5a343eead71cc8e37"
NEW = "d17e603d477414c0a99a15f561a834a710d6853c"
ROOT = Path("../helm-lint").resolve()
GO = ROOT / "go/bin/go"
BUILD = "fc3e42ad253316ca380b8c79650e5949a2070035240bcba14020400eef19d2b0"
RULES = ("pkg/chart/v2/lint/rules", "internal/chart/v3/lint/rules")
LEGACY = ("pkg/lint/rules",)
START = "b703d5b4bb109c6ec679fc3327021eb7b90c3bc1"
ERROR = "eea2d4577bf08d5cac2bf8f054439db01e0cf97d"
WARNING = "35434947a36d8859e16a81c0d4349266d35f0314"
OPEN = "a5552edf9fb0e23b475310d943a2ecd1df5aeafd"
ATTEMPT = "ad2848b1566838cf7b4f25b24e5623e8279b2527"
EXTRA = ROOT / "unmerged.git"


def mirror(h):
    return EXTRA if h == ATTEMPT else REPO


def rev(s):
    return git(REPO, "rev-parse", "--verify", s + "^{commit}").decode().strip()


def jobs():
    return [(rev(h), "published") for h in (OLD + "^", OLD, MID + "^", MID, NEW + "^", NEW)] + [
        (MID, "info"),
        (rev(NEW + "^"), "info"),
        (NEW, "warning"),
        (rev(START + "^"), "branch"),
        (START, "branch"),
        (ERROR, "branch"),
        (WARNING, "branch"),
        (rev(MID + "^2"), "branch"),
        (OPEN, "base"),
        (ATTEMPT, "proposal"),
    ]


def select(h):
    raw = git(mirror(h), "ls-tree", "-rz", h)
    names = {}
    seen = {}
    for row in raw.rstrip(b"\0").split(b"\0"):
        meta, name = row.decode().split("\t")
        if not (name in ("go.mod", "go.sum") or name.endswith(".go")):
            continue
        mode, kind, oid = meta.split()
        assert kind == "blob" and mode in ("100755", "100644")
        assert re.fullmatch(r"[a-zA-Z0-9._/-]+", name) and not name.startswith(("/", "-"))
        parts = name.split("/")
        for i, part in enumerate(parts):
            assert normalized(part) not in BLOCK
            prefix = "/".join(parts[: i + 1])
            assert seen.setdefault(normalized(prefix), prefix) == prefix
        names[name] = oid
    assert {"cmd/helm/helm.go", "go.mod", "go.sum"} <= names.keys()
    return names


def transform(h, kind, name, raw):
    if kind in ("published", "branch", "base", "proposal"):
        return raw
    assert kind in ("info", "warning")
    rules = LEGACY if h == MID else RULES
    if name not in {k + "/template.go" for k in rules}:
        return raw
    before, after = b"support.WarningSev", b"support.InfoSev"
    if kind == "warning":
        before, after = after, before
    body = raw.splitlines(keepends=True)
    (match,) = [
        t for t in body if b"templatesDirExists(templatesPath)" in t and b"RunLinterRule" in t
    ]
    assert match.count(before) == 1
    return raw.replace(match, match.replace(before, after))


def home():
    return dict(
        HOME=str(ROOT / "home"),
        GOPATH=str(ROOT / "work"),
        GOMODCACHE=str(ROOT / "work/pkg/mod"),
        GOCACHE=str(ROOT / "cache"),
        GOENV="off",
        GOWORK="off",
        GOMAXPROCS="3",
        CGO_ENABLED="0",
        GOTOOLCHAIN="local",
        GOTELEMETRY="off",
        GOPROXY="off",
        GOVCS="*:off",
        GOPRIVATE="",
        GIT_CONFIG_NOSYSTEM="1",
        GIT_ALLOW_PROTOCOL="",
        GIT_CONFIG_GLOBAL="/dev/null",
        PATH="/usr/bin:/bin:/opt/homebrew/bin",
        TMPDIR=str(ROOT / "tmp"),
    )


def cmd(repo, *args, fetch=False):
    env = home()
    if fetch:
        assert args[0] == "list" or args == ("mod", "verify")
        env["GOPROXY"] = "https://proxy.golang.org"
        env["GOSUMDB"] = "sum.golang.org"
    process = subprocess.run([GO, *args], cwd=repo, env=env, capture_output=True, timeout=2400)
    if process.returncode:
        print(process.stderr.decode(errors="replace")[-2600:], flush=True)
        raise RuntimeError((repo.name, args[:2], process.returncode))
    return process.stdout.decode().strip()


def location(i):
    return ROOT / f"tree{i}"


def export(i, h, kind):
    names = select(h)
    data = dict(bytes_for(mirror(h), names.values()))
    output = location(i)
    output.mkdir(exist_ok=True)
    changed = []
    for path, oid in sorted(names.items()):
        raw = data[oid]
        if path == "go.mod":
            assert not re.search(rb"(?m)^\s*(?:toolchain|replace)\b", raw)
        if path.endswith(".go"):
            assert b"//go:embed" not in raw
        else:
            assert b"\0" not in raw
        b = transform(h, kind, path, raw)
        if b != raw:
            changed.append(path)
        dest = output / path
        assert dest.resolve() == dest and dest.is_relative_to(output)
        dest.parent.mkdir(exist_ok=True, parents=True)
        if not dest.exists():
            with dest.open("xb") as f:
                f.write(b)
        assert b == dest.read_bytes()
    assert len(changed) == (0 if kind not in ("info", "warning") else 1 if h == MID else 2)
    validate(i, h, kind)


def validate(i, h, kind):
    root = location(i)
    names = select(h)
    manifest = {}
    for f in root.rglob("*"):
        assert f.resolve() == f and not f.is_symlink()
        if f.is_dir():
            continue
        name = f.relative_to(root).as_posix()
        actual = blobid(f.read_bytes())
        if actual != names[name]:
            raw = git(mirror(h), "cat-file", "blob", names[name])
            assert transform(h, kind, name, raw) == f.read_bytes()
        manifest[name] = actual
    assert manifest.keys() == names.keys()
    return dict(
        head=h,
        variant=kind,
        count=len(names),
        modified=sorted(p for p in manifest if manifest[p] != names[p]),
        source=digest(json.dumps(names, sort_keys=True).encode()),
        run=digest(json.dumps(manifest, sort_keys=True).encode()),
        module=names["go.mod"],
        sums=names["go.sum"],
    )


def versions():
    assert digest((ROOT / "downloads/go1275.tgz").read_bytes()) == BUILD
    for sub in ["home", "tmp", "bin", "results", "cache", "work"]:
        (ROOT / sub).mkdir(exist_ok=True)
    version = cmd(ROOT, "version")
    assert version == "go version go1.27.5 darwin/arm64"
    queue = jobs()
    assert rev(FIX + "^") == MID
    assert git(REPO, "diff", "--name-only", MID, FIX).decode().splitlines() == [
        "pkg/lint/rules/testdata/badcrdfile/templates/.gitkeep"
    ]
    assert select(MID) == select(FIX)
    if EXTRA.is_dir():
        assert git(EXTRA, "show", "-s", "--format=%P", ATTEMPT).decode().strip() == OPEN
        assert set(git(EXTRA, "diff", "--name-only", OPEN, ATTEMPT).decode().splitlines()) == {
            f"{r}/template{suffix}.go" for r in RULES for suffix in ("", "_test")
        }
        before = select(OPEN)
        after = select(ATTEMPT)
        for r in RULES:
            name = r + "/template.go"
            b = git(REPO, "cat-file", "blob", before[name])
            assert blobid(transform(OPEN, "info", name, b)) == after[name]
    return version, queue


def main(stage, only):
    v, queue = versions()
    for i, (h, k) in enumerate(queue):
        if only and i not in only:
            continue
        print(stage, i, h[:9], k, flush=True)
        if stage == "prepare":
            export(i, h, k)
            continue
        r = validate(i, h, k)
        root = location(i)
        if stage == "fetch":
            pkg = (
                ["./" + s for s in RULES]
                if i in (4, 5, 14, 15)
                else ["./pkg/lint"]
                if i in (2, 3)
                else []
            )
            cmd(
                root,
                "list",
                "-mod=readonly",
                "-buildvcs=false",
                "-deps",
                *(["-test"] if pkg else []),
                "./cmd/helm",
                *pkg,
                fetch=True,
            )
        elif stage == "graph":
            assert cmd(root, "mod", "verify", fetch=True) == "all modules verified"
        elif stage == "build":
            assert cmd(root, "mod", "verify") == "all modules verified"
            path = ROOT / "bin" / f"helm{i}"
            cmd(
                root,
                "build",
                "-mod=readonly",
                "-trimpath",
                "-buildvcs=false",
                "-p=3",
                "-o",
                str(path),
                "./cmd/helm",
            )
            output = dict(**r, version=v, toolchain=BUILD, binary=digest(path.read_bytes()))
            stable(ROOT / "results" / f"build{i}.json", json.dumps(output, sort_keys=True) + "\n")
        assert validate(i, h, k) == r


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=["prepare", "fetch", "graph", "build"])
    p.add_argument("only", nargs="*", type=int)
    args = p.parse_args()
    main(args.stage, args.only)
