"""Compile pinned Helm test functions into separate local test executables."""

import argparse
import json
import re
import tempfile
from pathlib import Path

from field_lab.history import digest, git
from review.citation_frame import PAPER
from review.verify import records

from .lint_build import FIX, REPO, ROOT, RULES, cmd, jobs, location, validate
from .lint_charts import invoke
from .projected_review import blobid
from .score import get, lines, stable

FIXTURE = "pkg/lint/rules/testdata/badcrdfile"
ADDED = (
    "TestMissingTemplatesDir",
    "TestTemplatesPathIsNotADirectory",
    "TestMissingTemplatesDirValidatesSubchartSchema",
)
PRIOR = ("TestMissingTemplatesDirIsInfo",)
HAND = ("TestBadCrdFile",)


def schedule():
    for i in [2, 3]:
        yield i, "pkg/lint", i, HAND
    for i in [14, 15, 4, 5, 7, 8]:
        for path in RULES:
            yield i, path, 15 if i in (14, 15) else 5, PRIOR if i in (14, 15) else ADDED


def targets(i, path, source):
    root = location(i)
    src = location(source)
    test = "lint_test.go" if path == "pkg/lint" else "template_test.go"
    a, b = (t / path / test for t in (root, src))
    assert a.is_file() and b.is_file()
    if source != i and i not in (7, 8):
        assert b.read_bytes().startswith(a.read_bytes().rstrip())
    return a, b


def executable(i, path):
    return ROOT / "bin" / ("test-" + str(i) + "-" + path.replace("/", "_"))


def build():
    for i, path, source, tests in schedule():
        print("build tests", i, path, flush=True)
        for j in {i, source}:
            validate(j, *jobs()[j])
        exe = executable(i, path)
        a, b = targets(i, path, source)
        for name in tests:
            assert ("func " + name + "(") in b.read_text()
        overlay = exe.with_suffix(".json")
        doc = json.dumps(dict(Replace={} if a == b else {str(a): str(b)}), sort_keys=True)
        stable(overlay, doc)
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
            str(exe),
            "./" + path,
        )
        stamp = dict(
            test_source=digest(b.read_bytes()),
            original=digest(a.read_bytes()),
            program=digest(exe.read_bytes()),
        )
        stable(exe.with_suffix(".stamp"), json.dumps(stamp, sort_keys=True) + "\n")


def material(root, ref):
    raw = git(REPO, "ls-tree", "-rz", ref, "--", FIXTURE).decode().rstrip("\0").split("\0")
    result = {}
    for row in raw:
        spec, name = row.split("\t")
        mode, kind, blob = spec.split()
        assert kind == "blob" and mode == "100644"
        dest = Path(name).relative_to("pkg/lint")
        assert dest.parent.as_posix() in (
            "rules/testdata/badcrdfile",
            "rules/testdata/badcrdfile/crds",
            "rules/testdata/badcrdfile/templates",
        )
        assert dest.suffix == ".yaml" or dest.name == ".gitkeep"
        f = root / dest
        f.parent.mkdir(exist_ok=True, parents=True)
        f.write_bytes(git(REPO, "cat-file", "blob", blob))
        assert blobid(f.read_bytes()) == blob
        result[name] = blob
    return result


def test(i, path, source, tests, ref=None):
    exe = executable(i, path)
    stamp = get(exe.with_suffix(".stamp"))
    assert stamp["program"] == digest(exe.read_bytes())
    tag = ref or jobs()[i][0]
    with tempfile.TemporaryDirectory(dir=ROOT / "tmp", prefix="test-") as d:
        work = Path(d) / "work"
        work.mkdir()
        fixture = material(work, tag) if path == "pkg/lint" else {}
        for name in tests:
            for rep in (1, 2):
                sandbox = Path(d) / (name + str(rep))
                sandbox.mkdir()
                r = invoke(exe, work, sandbox, "-test.run=^" + name + "$", "-test.v")
                report = r["out"]
                assert (
                    "=== RUN   " + name in report
                    and "SKIP" not in report
                    and "--- " + ("FAIL" if r["rc"] else "PASS") + ": " + name + " " in report
                ), r
                if rep == 1 and r["rc"]:
                    print("Failed", i, name, path, report.replace("\n", " ")[:400], flush=True)
                combined = report + "\0" + r["err"]
                clean, n = re.subn(r"\(0x[0-9a-f]+\)", "(ADDRESS)", combined)
                timed = re.sub(r"\([0-9]+\.[0-9]+s\)", "(duration)", clean)
                yield dict(
                    order=i,
                    source=source,
                    path=path,
                    **stamp,
                    revision=tag,
                    fixture=fixture,
                    test=name,
                    replicate=rep,
                    passed=not r["rc"],
                    receipt=digest(combined.encode()),
                    masked=digest(timed.encode()),
                    addresses=n,
                    extra=(
                        "should have 2 item(s), but has 3" in report
                        and "[WARNING] templates/" in report
                    ),
                )


def run():
    out = []
    for i, path, source, tests in schedule():
        out.extend(test(i, path, source, tests))
        if i == 3:
            out.extend(test(i, path, source, tests, FIX))
    dest = PAPER / "helm-lint-tests.jsonl"
    for a, b in zip(out[::2], out[1::2], strict=True):
        assert a["masked"] == b["masked"] and a["passed"] == b["passed"]
    if dest.exists():
        fields = {"receipt", "addresses", "masked", "extra"}

        def core(row):
            return {k: v for k, v in row.items() if k not in fields}

        assert [core(v) for v in out] == [core(r) for r in records("helm-lint-tests")]
    else:
        lines(dest, out)
    path = PAPER / "helm-lint-retake.jsonl"
    if not path.exists():
        lines(path, out)
    else:
        assert [r["masked"] for r in records("helm-lint-retake")] == [r["masked"] for r in out]
    print("Helm unit checks", len(out), sum(q["passed"] for q in out))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["build", "run"])
    if parser.parse_args().mode == "build":
        build()
    else:
        run()
