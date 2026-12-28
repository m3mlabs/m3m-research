"""Reconstruct the Helm reminder with Git, a read-only program slice and isolated m3m."""

import argparse
import json
import subprocess
import tempfile
from pathlib import Path

from field_lab.history import digest, git, show
from native_lab.world import isolated
from replay_lab.sources import RAW
from replay_lab.validate import safety

from .citation_review import BINARY, invoke
from .collect import sha, write
from .design import ROOT
from .routes import prepare
from .workspace import CLI

REPO = (RAW / "mirrors/helm__helm.git").resolve()
EARLY = "46aa53ad22948b257e389e71147427c3d74ffcc1"
FIRST = "9a7c362dd115431f9f5c17606113769ec036530c"
BEFORE = "ee382eb169bab70a3b44571ce5c363b80f1399e1"
AFTER = "808a2d1908088137a16d086dd86802ece7bd13b3"
FINAL = "390dacae321c43801d78a7e8d931e1ec14eb6b69"
BASE = "3072ce42d9538470548634e1aad79dbb538204ae"
R = "internal/resolver/resolver.go"
C = "internal/experimental/registry/client.go"
U = "internal/experimental/registry/util.go"
D = "pkg/downloader/chart_downloader.go"
TEXT = (
    "Review note in Helm #10521. When OCI tag listing arrives, convert underscores to plus "
    "signs for the resolver. Check the implementation of (*Resolver).Resolve."
)
PINS = ["github.com/Masterminds/semver/v3 v3.1.1", "github.com/pkg/errors v0.9.1"]


def source(rev, name, start=1, stop=None):
    raw = git(REPO, "show", f"{rev}:{name}").decode()
    return "".join(raw.splitlines(keepends=True)[start - 1 : stop])


def evidence():
    source_pr = json.loads((ROOT / "paper/helm-reminder-source.json").read_text())
    assert source_pr["merge_commit_sha"] == EARLY
    assert show(REPO, "rev-parse", EARLY + "^2") == source_pr["head_sha"]
    assert show(REPO, "rev-parse", AFTER + "^1") == BEFORE
    assert show(REPO, "rev-parse", FINAL + "^2") == AFTER
    assert show(REPO, "rev-parse", FINAL + "^1") == BASE
    assert show(REPO, "merge-base", BEFORE, BASE) == BASE
    for a, b in [(EARLY, BASE), (BASE, FIRST), (FIRST, BEFORE)]:
        git(REPO, "merge-base", "--is-ancestor", a, b)
    assert show(REPO, "diff", "--name-only", BEFORE, AFTER) == C
    assert source(BEFORE, C).replace(
        "semver.StrictNewVersion(tag)", 'semver.StrictNewVersion(strings.ReplaceAll(tag, "_", "+"))'
    ) == source(AFTER, C, 1, 606) + source(AFTER, C, 609)
    assert source(BEFORE, U) == source(AFTER, U)
    assert source(AFTER, C) == source(FINAL, C)
    assert "registryClient.Tags" in source(BEFORE, R, 148, 148)
    assert "GetTagMatchingVersionOrConstraint" in source(BEFORE, D, 157, 157)
    assert "RegistryClient.Tags" in source(BEFORE, D, 145, 145)
    assert "underscore" in source(EARLY, C, 41, 45)
    revisions = {}
    for rev in [EARLY, FIRST, BASE, BEFORE, AFTER, FINAL]:
        a, c = map(int, show(REPO, "show", "-s", "--format=%at %ct", rev).split())
        revisions[rev] = dict(
            authored=a,
            committed=c,
            files={name: digest(source(rev, name).encode()) for name in [C, R, U, D]},
        )
    matches = {}
    all_hits = (
        git(REPO, "grep", "-inE", "underscore|10166|10521", BEFORE, "--", "*.go")
        .decode()
        .splitlines()
    )
    for word in ("underscore", "10166", "10521"):
        matches[word] = [
            ":".join(t.split(":", 3)[1:3]) for t in all_hits if word in t.split(":", 3)[3].lower()
        ]
    return dict(revisions=revisions, matches=matches)


def routes():
    assert sha(CLI) == BINARY
    # The original tree includes test links to external paths. Mount ONLY these
    # files. Cover the complete diff and verify the actual sparse worktree.
    assert all(safety(REPO, x) == "unsafe_link" for x in (EARLY, BASE, BEFORE))
    files = set(show(REPO, "diff", "--name-only", BASE, BEFORE).splitlines())
    assert len(files) == 12 and {R, U, C, D}.issubset(files)
    for x in (EARLY, BASE, BEFORE):
        tree = show(REPO, "ls-tree", "-r", x, "--", *sorted(files)).splitlines()
        assert len(tree) == len(files) and all(t.startswith("100644 blob ") for t in tree)
    entries = []
    with tempfile.TemporaryDirectory(prefix="helm-note-") as td:
        root = Path(td).resolve()
        repo, g = prepare(root, REPO, files, EARLY)

        def select(rev):
            g("checkout", "-qB", "main", rev)
            mounted = {
                p.relative_to(repo).as_posix()
                for p in repo.rglob("*")
                if ".git" not in p.relative_to(repo).parts and (p.is_symlink() or p.is_file())
            }
            assert mounted == files
            assert all(
                not (repo / p).is_symlink()
                and (repo / p).read_bytes() == git(REPO, "show", rev + ":" + p)
                for p in mounted
            )

        for target in [f"{R}:54-55", f"{R}:136-142", f"{C}:41-45"]:
            for tier in ["proposed", "confirmed"]:
                env = isolated(root / str(len(entries)))

                def call(*args):
                    return invoke(CLI, repo, env, *args)

                select(EARLY)
                rec = call("link", target, "--reason", TEXT)
                if tier == "confirmed":
                    rec = call("confirm", rec["id"], "--expect", rec["token"])
                assert rec["tier"] == tier
                select(BASE)
                drift = call("drift", "--all", "--max-rows", "all")
                pending = any(m["reason"] == TEXT for d in drift["groups"] for m in d["raises"])
                select(BEFORE)
                observed = {}
                for loc in [f"{R}:148", f"{R}:58-203", R, f"{C}:607", f"{C}:577-624", C]:
                    look = call("lookup", loc)
                    observed[loc] = any(
                        m["reason"] == TEXT for s in look["sites"] for m in s["raises"]
                    )
                result = call("review", BASE + "..HEAD", "--max-rows", "all")
                assert result["selection"]["base"] == BASE
                assert all(m["reason"] == TEXT and m["tier"] == tier for m in result["mems"])
                entries.append(
                    dict(
                        target=target,
                        tier=tier,
                        prior=pending,
                        lookup=observed,
                        review=[m["sections"] for m in result["mems"]],
                    )
                )
    return dict(binary=BINARY, note=TEXT, mounted=sorted(files), entries=entries)


GO = r"""
package main
import (
    "fmt"
    "os"
    "sort"
    "encoding/json"
    "github.com/Masterminds/semver/v3"
    "github.com/pkg/errors"
    STRINGS
)
func tags(registryTags []string) ([]string,error) {
LOOP
MATCHER
func main() {
    var source []string
    if err:=json.Unmarshal([]byte(os.Args[1]), &source);err!=nil{panic(err)}
    listed,err:=tags(source)
    if err!=nil{panic(err)}
    found,err:=GetTagMatchingVersionOrConstraint(listed,os.Args[2])
    encoded,err2:=json.Marshal(map[string]any{"listed":listed,"match":found,"error":err!=nil})
    if err2!=nil{panic(err2)}
    fmt.Println(string(encoded))
}
"""


def check(root, fetch=False):
    root = root.resolve()
    run = root / "probe"
    run.mkdir(exist_ok=True, parents=True)
    env = dict(
        HOME=str(root),
        GOENV="off",
        GOTOOLCHAIN="local",
        GOMAXPROCS="2",
        GOPROXY="https://proxy.golang.org" if fetch else "off",
        GOTELEMETRY="off",
        CGO_ENABLED="0",
        GOFLAGS="-p=2",
        PATH="/opt/homebrew/bin:/bin:/usr/bin",
    )

    def go(*args):
        return subprocess.check_output(
            ["go", *args], cwd=run, env=env, text=True, timeout=180
        ).strip()

    req = source(BEFORE, "go.mod")
    hashes = source(BEFORE, "go.sum")
    assert all(("\t" + x + "\n") in req for x in PINS)
    module = (
        "module historical.local/tagprobe\n\ngo 1.22.0\n\nrequire (\n"
        + "".join("\t" + x + "\n" for x in PINS)
        + ")\n"
    )
    sums = [s for s in hashes.splitlines(True) if any(s.startswith(pin) for pin in PINS)]
    assert len(sums) == 4
    (run / "go.mod").write_text(module)
    (run / "go.sum").write_text("".join(sums))
    if fetch:
        go("mod", "download")
        assert go("mod", "verify") == "all modules verified"
        return
    assert go("mod", "verify") == "all modules verified"
    data = dict(
        go=go("version"), pins=PINS, sums=digest("".join(sums).encode()), sources={}, runs=[]
    )
    for rev in [BEFORE, AFTER]:
        program = (
            GO.replace("STRINGS", '"strings"' if rev == AFTER else "")
            .replace("LOOP", source(rev, C, 605))
            .replace("MATCHER", source(rev, U, 51, 86))
        )
        data["sources"][rev] = digest(program.encode())
        (run / "test.go").write_text(program)
        go("build", "-trimpath", "-mod=readonly", "-o", "probe", "test.go")
        exe = run / "probe"
        policy = """(version 1)
(deny default)
(allow sysctl-read)
(allow file-read-metadata)
(allow process-exec (literal "EXE"))
(allow file-map-executable (literal "EXE") (subpath "/System") (subpath "/usr/lib"))
(allow file-read* (literal "EXE") (literal "/") (subpath "/System") (subpath "/usr/lib")
 (subpath "/private/var/db/dyld") (subpath "/private/var/db/timezone")
 (subpath "/usr/share") (subpath "/private/etc")
 (literal "/dev/null") (literal "/dev/random") (literal "/dev/urandom"))
""".replace("EXE", str(exe))
        plain = "0.3.0"
        encoded = "0.3.0_build.1"
        for repeat in (1, 2):
            for tags in [[plain], [encoded], [plain, encoded], [encoded, plain]]:
                for request in [plain, encoded.replace("_", "+")]:
                    out = subprocess.check_output(
                        ["/usr/bin/sandbox-exec", "-p", policy, exe, json.dumps(tags), request],
                        cwd=run,
                        env=env,
                        text=True,
                        timeout=10,
                    )
                    data["runs"].append(
                        dict(rev=rev, repeat=repeat, tags=tags, request=request, **json.loads(out))
                    )
    return data


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--scratch", type=Path, required=True)
    p.add_argument("--fetch", action="store_true")
    p.add_argument("--output", type=Path, default=ROOT / "paper/helm-evidence.json")
    a = p.parse_args()
    if a.fetch:
        check(a.scratch, True)
    else:
        facts = evidence()
        facts["probe"] = check(a.scratch)
        facts.update(routes())
        if a.output.is_file():
            assert json.loads(a.output.read_text()) == facts
        else:
            write(a.output, facts)
        print("Checked Helm", len(facts["entries"]), len(facts["probe"]["runs"]))
