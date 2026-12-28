"""Verify the observed assignments and regenerate tables offline without running submissions."""

import argparse
import json
import re
from pathlib import Path

from native_lab.bundle import VERSIONS, encode, read, write

from .assess import check, judgments, keycode, load, require, timing, validate
from .cases import HISTORIES
from .coverage import EARLIER_REVIEW, SENTENCES
from .exposure import progress, table
from .grade import fingerprint, grade, references
from .history import digest, git

OUT = Path(__file__).resolve().parents[1] / "results"
COLLECTION = {
    "reader": ("ddaf8e8", 2, 1, 16),
    "writer": ("ddaf8e8", 2, 1, 4),
    "build": ("a0568fe", 2, 2, 6),
    "access": ("00c0eec", 1, 2, 6),
    "coverage": ("ed446ef", 1, 3, 5),
}
GROUPS = [f"{panel}-{i}" for panel, (_, _, runs, _) in COLLECTION.items() for i in range(runs)]
PRIVATE = re.compile(
    r"/Users/|/var/folders/|m3m-case-|rate_limit_info|toolu_|Bearer\s+|sk-[A-Za-z0-9_]{18}"
    r"|/private/tmp/|decision-study\.|pytest-of-(?!user\b)|[A-Za-z0-9._+-]{2,}@[\w.-]+\.[a-zA-Z]{2,}"
)


def public(text):
    text = re.sub(r"/(?:private/)?tmp/decision-study\.[\w-]+", "<study>", text)
    text = re.sub(r"/(?:private/)?tmp/claude-\d+", "<sandbox>", text)
    text = text.replace("/private/tmp/", "<tmp>/")
    text = re.sub(r"pytest-of-[\w-]+", "pytest-of-user", text)
    return re.sub(r"[A-Za-z0-9._+-]+@[\w.-]+\.[a-zA-Z]{2,}", "<email>", text)


def clean(data):
    if isinstance(data, dict):
        return {k: clean(v) for k, v in data.items()}
    if isinstance(data, list):
        return [clean(v) for v in data]
    return public(data) if isinstance(data, str) else data


def sanitize(row):
    # Keep the same masked answer and exact bytes of the public project submissions.
    # The capture is bounded by the native adapters, even before redaction.
    edited = clean(
        {
            k: v
            for k, v in row.items()
            if k not in ("changes", "shell_failures", "seconds", "api_estimate_usd")
        }
    )
    if "changes" in row:
        edited["changes"] = row["changes"]
    require(
        keycode(edited) == keycode(row) and timing(edited) == timing(row), "Redaction changed evidence"
    )
    require(not PRIVATE.search(encode(edited).decode()), "Inspect personal or provider data")
    return edited


def licenses(source):
    result = {}
    for name, rev in [
        ("pytest", HISTORIES["skip"].proposal),
        ("pytest-xdist", HISTORIES["worker"].plugin[1]),
        ("attrs", HISTORIES["copy"].proposal),
        ("django", HISTORIES["schema"].proposal),
    ]:
        result[name] = git(source / (name + ".git"), "show", f"{rev}:LICENSE").decode()
    return result


def expected():
    for phase, (_, count, repeats, size) in COLLECTION.items():
        models = ("sol", "sonnet") if count == 2 else (("sol",) if phase == "coverage" else ("sonnet",))
        for repeat in range(repeats):
            for model in models:
                for order in range(1, size + 1):
                    yield phase, repeat, model, order


def provenance(rows, repo):
    seen = {}
    for row in rows:
        commit = COLLECTION[row["phase"]][0]
        for name, checksum in row["fingerprint"].items():
            if name.endswith((".md", ".py")):
                if (commit, name) not in seen:
                    seen[commit, name] = digest(git(repo, "show", commit + ":" + name))
                require(checksum == seen[commit, name], f"Unmatched collection code {name} at {commit}")


def verify(bundle):
    rows = bundle["rows"]
    require(not PRIVATE.search(encode(rows).decode()), "Inspect redactions")
    validate(rows)
    actual = {(r["phase"], r["repeat"], r["model"], r["order"]) for r in rows}
    require(actual == set(expected()), "Missing assignments")
    keyed = {keycode(r): r for r in rows}
    answer = keyed[EARLIER_REVIEW]
    require(answer["phase"] == "writer" and answer["model"] == "sonnet", "Wrong review text")
    require(all(s in answer["answer"] for s in SENTENCES), "Excerpt changed")
    grades = bundle["checks"]["results"]
    evaluations = bundle["judgments"]
    require(
        set(grades).isdisjoint(evaluations) and set(grades) | set(evaluations) == set(keyed),
        "Unmatched grades",
    )
    for code, r in keyed.items():
        check(r)
        source = r["fingerprint"]
        for item in ("engine", "context", "skill"):
            require(source[item] == VERSIONS[item + "_sha256"], "Different m3m release")
        if r["task"] != "implement":
            require(code in evaluations, "Missing review judgment")
            continue
        g = grades[code]
        require(
            g["parent"] == r["snapshot"]["parent"] and fingerprint(r["changes"]) == g["submission"],
            "Wrong patch",
        )
        require(
            g["submitted"] == bool(r["changes"]) and set(g["diff"]) == set(r["changes"]),
            "Unexpected files",
        )
        require(
            g["ok"] == bool(g["submitted"] and g["request"]["ok"] and g["compatibility"]["ok"]),
            "Wrong verdict",
        )
        if g["submitted"]:
            require(
                progress(r)["first_edit"] is not None, "Check when source was first edited in " + code
            )
            t = g["tests"]
            if t:
                require(
                    t["useful"]
                    == (t["good"]["exit"] == 0 and t["bad"]["exit"] == 1 and bool(t["detected"])),
                    "Test verdict",
                )
    for key in ("worker", "skip"):
        for label in ("parent", "historical"):
            g = bundle["checks"]["reference"][key + "-" + label]
            require(
                g["original"]["exit"] == 0
                and g["request"]["ok"] == (label == "historical")
                and g["compatibility"]["ok"] == (label == "parent"),
                "Wrong reference",
            )
    require(set(bundle["licenses"]) == {"attrs", "django", "pytest", "pytest-xdist"}, "Missing licenses")


def csvs(bundle):
    for name, build in [("field.csv", False), ("field-build.csv", True)]:
        yield name, table(bundle["rows"], bundle["judgments"], bundle["checks"]["results"], build)


def collect(raw, source, out):
    rows = load(raw, GROUPS)
    bundle = dict(
        rows=[sanitize(r) for r in rows],
        licenses=licenses(source),
        checks=json.loads((out / "field-checks.json").read_text()),
        judgments=judgments(out / "field-grades.csv"),
    )
    verify(bundle)
    return bundle


def verify_files(out):
    bundle = read(out / "field.zip")
    verify(bundle)
    require(json.loads((out / "field-checks.json").read_text()) == bundle["checks"], "Stale tests")
    require(judgments(out / "field-grades.csv") == bundle["judgments"], "Stale judgments")
    for name, contents in csvs(bundle):
        require((out / name).read_text() == contents, "Stale " + name)
    return bundle


def regrade(bundle, source):
    require(bundle["checks"]["reference"] == references(source), "Different reference behavior")
    for r in bundle["rows"]:
        if r["task"] == "implement":
            code = keycode(r)
            require(grade(source, r) == bundle["checks"]["results"][code], "Behavior changed for " + code)
            print(code, "matched", flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--raw", type=Path)
    p.add_argument("--source", type=Path)
    p.add_argument("--out", type=Path, default=OUT)
    p.add_argument(
        "--history", action="store_true", help="Check each source digest against this Git history"
    )
    p.add_argument(
        "--regrade", action="store_true", help="Run the submitted patches in the macOS grading sandbox"
    )
    a = p.parse_args()
    if a.raw or a.regrade:
        if not a.source:
            p.error("Supply --source with the bare public Git repositories")
        a.source = a.source.resolve()
    if a.raw:
        study = collect(a.raw, a.source, a.out)
        write(a.out / "field.zip", study)
        for file, contents in csvs(study):
            (a.out / file).write_text(contents)
    saved = verify_files(a.out)
    if a.history:
        provenance(saved["rows"], OUT.parent)
    if a.regrade:
        regrade(saved, a.source)
    print(
        "Verified",
        len(saved["rows"]),
        "sessions,",
        len(saved["checks"]["results"]),
        "implementation assignments",
    )
