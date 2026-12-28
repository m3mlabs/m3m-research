"""Run both halves of the historic action test, then exchange sole test edits."""

import argparse
import json
import re
import tempfile
from pathlib import Path

from field_lab.history import digest, git
from review.citation_frame import PAPER

from .lint_build import ROOT, WARNING, cmd, export, jobs, location, mirror, rev, validate
from .lint_charts import invoke
from .projected_review import blobid
from .score import get, lines, stable

SOURCE = "pkg/action/lint_test.go"
FIXTURE = "testdata/charts/chart-with-no-templates-dir/Chart.yaml"
BLOB = "d3458f6a22ca50b2e680a9b6eb3e7dc409eb7450"
FUNCTION = "TestLint_ChartWith"
PAIRS = ((0, 1), (2, 3), (4, 5), (16, 12))


def schedule():
    for i in range(17):
        yield i, i
    for a, b in PAIRS:
        yield a, b
        yield b, a


def variants():
    return jobs() + [(rev(WARNING + "^"), "branch")]


def fixture(h):
    path = "pkg/action/" + FIXTURE.rsplit("/", 1)[0]
    spec = git(mirror(h), "ls-tree", "-r", h, "--", path)
    assert spec.decode() == f"100644 blob {BLOB}\tpkg/action/{FIXTURE}\n"
    b = git(mirror(h), "cat-file", "blob", BLOB)
    assert blobid(b) == BLOB and b"apiVersion: v1" in b and len(b) < 2048
    return b


def pieces(f):
    body = f.read_bytes()
    pre, post = body.split(("func " + FUNCTION).encode())
    test, after = post.split(b"\n}", 1)
    assert b"testLint.Strict = false" in test and b"testLint.Strict = true" in test
    assert test.count(b"chartWithNoTemplatesDir") == 2
    return pre, after


def exe(i, j):
    return ROOT / "bin" / f"action-{i}-{j}"


def build():
    v = variants()
    export(16, *v[16])
    for i, j in schedule():
        print("actions", i, j, flush=True)
        h, k = v[i]
        production = validate(i, h, k)
        assert cmd(location(i), "mod", "verify") == "all modules verified"
        fixture(h)
        a, b = [location(q) / SOURCE for q in (i, j)]
        assert pieces(a) == pieces(b)
        target = exe(i, j)
        overlay = target.with_suffix(".json")
        stable(
            overlay, json.dumps(dict(Replace={} if a == b else {str(a): str(b)}), sort_keys=True)
        )
        cmd(
            location(i),
            "test",
            "-c",
            "-vet=off",
            "-trimpath",
            "-buildvcs=false",
            "-mod=readonly",
            "-overlay=" + str(overlay),
            "-p=3",
            "-o",
            str(target),
            "./pkg/action",
        )
        stable(
            target.with_suffix(".stamp"),
            json.dumps(
                dict(
                    head=h,
                    manifest=production["run"],
                    fixture=BLOB,
                    original=blobid(a.read_bytes()),
                    test=blobid(b.read_bytes()),
                    binary=digest(target.read_bytes()),
                ),
                sort_keys=True,
            )
            + "\n",
        )
        assert production == validate(i, h, k)


def run():
    rows = []
    v = variants()
    for i, j in schedule():
        path = exe(i, j)
        data = get(path.with_suffix(".stamp"))
        assert data["binary"] == digest(path.read_bytes())
        assert data["manifest"] == validate(i, *v[i])["run"]
        name = FUNCTION + ("NoTemplatesDir" if j in (5, 8) else "Warnings")
        with tempfile.TemporaryDirectory(dir=ROOT / "tmp", prefix="action-") as f:
            box = Path(f)
            work = box / "work"
            dst = work / FIXTURE
            dst.parent.mkdir(parents=True)
            dst.write_bytes(fixture(data["head"]))
            for copy in (1, 2):
                sandbox = box / str(copy)
                sandbox.mkdir()
                r = invoke(path, work, sandbox, "-test.v", "-test.run=^" + name + "$")
                report = r["out"]
                assert "SKIP" not in report
                pattern = r"--- (PASS|FAIL): " + name + r"/(\w+) "
                children = re.findall(pattern, report)
                assert (
                    len(children) == 2
                    and children[0][1] == "should_pass_when_not_strict"
                    and children[1][1].endswith("_strict")
                ), report[:600]
                ordinary, strict = [v[0] == "PASS" for v in children]
                assert bool(r["rc"]) == (not (ordinary and strict))
                output = report + "\0" + r["err"]
                masked = re.sub(r"\([0-9]+\.[0-9]+s\)", "(duration)", output)
                rows.append(
                    dict(
                        i=i,
                        j=j,
                        rep=copy,
                        build=data,
                        name=name,
                        ordinary=ordinary,
                        strict=strict,
                        receipt=digest(output.encode()),
                        masked=digest(masked.encode()),
                    )
                )
            assert rows[-2]["masked"] == rows[-1]["masked"]
            print("result", i, j, ordinary, strict, children[1][1], flush=True)
    lines(PAPER / "helm-action.jsonl", rows)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["build", "run"])
    if parser.parse_args().mode == "build":
        build()
    else:
        run()
