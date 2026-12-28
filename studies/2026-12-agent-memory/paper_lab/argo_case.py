"""Isolate the reviewed historical functions and independently verify the boundary sweep."""

import json
import shutil
import subprocess
import tempfile
from pathlib import Path

from field_lab.history import digest, git
from replay_lab.sources import RAW, repositories
from review.argo import PATH, PROJECT, REVS, STATES, formatted, sha, sweep

from .collect import write
from .design import ROOT
from .score import get

PINNED = {
    "parent": "7eebc8a8aac6f3781435094ff5b0c4f9ba7a10e2d58d5bca986e004f9bf42397",
    "landed": "01a698f9d92422ef3ab77cc4d1afc9d22d669be1ce22e4d7694eeb5c615749a2",
}
OUTPUT = ROOT / "paper/argo-source.json"
HEADER = """package main
import ("regexp";"strings";"fmt";"bufio";"os")
"""
PROBE = """func main(){
 r:=bufio.NewScanner(os.Stdin)
 for r.Scan(){
  fmt.Println(before(r.Text()),candidate(r.Text()),alternative(r.Text()))
 }
}
"""


def inspect_source():
    repo = {n: p.resolve() for n, p, _ in repositories(RAW)}[PROJECT]
    history = {}
    contents = {}
    tests = {}
    for k, rev in REVS.items():
        code = git(repo, "show", rev + ":" + PATH)
        test = git(repo, "show", rev + ":" + PATH.replace(".go", "_test.go"))
        history[k] = dict(
            commit=rev,
            source=digest(code),
            tests=digest(test),
            day=git(repo, "show", "-s", "--format=%cs", rev).decode().strip(),
        )
        contents[k] = code.decode()
        tests[k] = test.decode()
    assert git(repo, "rev-parse", REVS["landed"] + "^1").decode().strip() == REVS["parent"]
    assert all("value[len(value)-63:]" in c for c in contents.values())
    assert contents["move"] == contents["parent"]
    trim = 'strings.TrimLeft(value, "-")'
    assert trim in contents["prior"].splitlines()[21]
    assert trim in contents["parent"].splitlines()[29]
    assert trim not in contents["landed"]
    for token in (
        'strings.Repeat("x", 63) + "y"',
        'strings.Repeat("x", 62)+"y"',
        'strings.Repeat("-", 63) + "y"',
        '"!@#$%^&*()--__" + strings.Repeat("y", 35) + "__--!@#$%^&*()"',
        'strings.Repeat("y", 35), wf.Labels',
    ):
        assert token in tests["landed"], token
    assert 'strings.Repeat("-", 63) + "y"' in tests["prior"]
    helpers = {}
    for k, h in PINNED.items():
        text = contents[k]
        code = text[text.index("func dnsFriendly") :]
        if sha(code) != h:
            raise ValueError("Unreviewed helper")
        helpers[k] = code
    helpers["alternative"] = helpers["landed"].replace(
        "\treturn value", '\treturn strings.TrimLeft(value, "-_.")'
    )
    assert helpers["alternative"] != helpers["landed"]
    owner = (
        git(
            repo,
            "blame",
            "--first-parent",
            "--porcelain",
            "-L",
            "30,30",
            REVS["parent"],
            "--",
            PATH,
        )
        .split()[0]
        .decode()
    )
    hits = git(
        repo,
        "log",
        "--first-parent",
        "-S",
        "strings.TrimLeft",
        "--format=%H",
        REVS["parent"],
        "--",
        PATH,
    )
    info = dict(
        history=history,
        helpers={k: sha(s) for k, s in helpers.items()},
        owner=owner,
        literal=hits.decode().splitlines(),
    )
    return helpers, info


def compile_and_check(helpers, inputs):
    go = shutil.which("go")
    if not go:
        raise ValueError("Go required for native confirmation")
    assert {k: sha(helpers[k]) for k in PINNED} == PINNED
    names = {"parent": "before", "landed": "candidate", "alternative": "alternative"}
    program = (
        HEADER + "".join(helpers[k].replace("dnsFriendly", v) for k, v in names.items()) + PROBE
    )
    with tempfile.TemporaryDirectory(prefix="pure-label-") as temp:
        root = Path(temp).resolve()
        (root / "probe.go").write_text(program)
        env = dict(
            PATH="/usr/bin:/bin:/opt/homebrew/bin",
            HOME=str(root),
            TMPDIR=str(root),
            GOTOOLCHAIN="local",
            GOPATH=str(root / "go"),
            GOCACHE=str(root / "cache"),
            GOPROXY="off",
            GOSUMDB="off",
            GOENV="off",
            GO111MODULE="off",
            CGO_ENABLED="0",
            GOMAXPROCS="2",
        )

        def command(*argv, data=b""):
            p = subprocess.run(
                argv, cwd=root, env=env, input=data, capture_output=True, timeout=120
            )
            if p.returncode:
                raise ValueError(p.stderr.decode(errors="replace")[-800:])
            return p.stdout.decode()

        version = command(go, "version").strip()
        command(go, "build", "-buildvcs=false", "-trimpath", "-o", "probe", "probe.go")
        binary = json.dumps(str(root / "probe"))
        profile = f"""(version 1)
(deny default)
(allow process-exec (literal {binary}))
(allow file-read-metadata)
(allow file-read* (literal "/") (literal {binary}) (subpath "/usr/lib") (subpath "/System") (literal "/dev/urandom") (literal "/dev/null"))
(allow file-map-executable (literal {binary}) (subpath "/usr/lib") (subpath "/System"))
(allow sysctl-read)
"""
        hashes = {k: [] for k in names}
        for _ in range(2):
            text = command(
                "/usr/bin/sandbox-exec",
                "-p",
                profile,
                str(root / "probe"),
                data=("\n".join(inputs) + "\n").encode(),
            )
            values = [row.split(" ") for row in text.splitlines()]
            assert len(values) == len(inputs) and all(len(r) == 3 for r in values)
            for idx, k in enumerate(names):
                out = [r[idx] for r in values]
                assert all(o == formatted(s, k) for s, o in zip(inputs, out, strict=True))
                hashes[k].append(sha(json.dumps(out, ensure_ascii=True, separators=(",", ":"))))
        return dict(go=hashes, version=version, program=sha(program))


def main():
    helpers, info = inspect_source()
    inputs = [s for _, s, _ in sweep()]
    info.update(compile_and_check(helpers, inputs))
    if not OUTPUT.exists():
        write(OUTPUT, info)
    stored = get(OUTPUT)
    assert all(v == stored[k] for k, v in info.items() if k != "version")
    print(info["version"], "two runs of", len(inputs), "inputs in", len(STATES) + 1, "functions")


if __name__ == "__main__":
    main()
