"""Run verified binaries against synthetic local charts with all external access denied."""

import argparse
import json
import re
import subprocess
import tempfile
from pathlib import Path

from field_lab.history import digest
from review.citation_frame import PAPER

from .lint_build import BUILD, ROOT, jobs, validate
from .score import get, lines, stable

CHART = """apiVersion: v2
name: umbrella
version: 0.1.0
dependencies:
  - name: sub
    version: 0.1.0
"""
SUB = "apiVersion: v2\nname: sub\nversion: 0.1.0\n"
SCHEMA = '{"type":"object","properties":{"image":{"type":"object","properties":{"tag":{"type":"string"}}}}}\n'
TEMPLATE = """apiVersion: v1
kind: ConfigMap
metadata:
  name: probe
data:
  tag: "{{ .Values.sub.image.tag }}"
"""
SCENARIOS = ("missing", "empty", "populated", "file")
COMMANDS = {
    "ordinary": ("lint", "chart"),
    "strict": ("lint", "--strict", "chart"),
    "template": ("template", "probe", "chart"),
}


def bundle(destination, layout, case):
    files = {
        "Chart.yaml": CHART,
        "charts/sub/Chart.yaml": SUB,
        "charts/sub/values.schema.json": SCHEMA,
        "values.yaml": "sub:\n  image:\n    tag: "
        + ("123" if case == "number" else '"123"')
        + "\n",
    }
    if layout == "empty":
        (destination / "templates").mkdir(parents=True)
    elif layout == "populated":
        files["templates/config.yaml"] = TEMPLATE
    elif layout == "file":
        files["templates"] = "this path is a regular file\n"
    else:
        assert layout == "missing"
    for name, body in files.items():
        target = destination / name
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_text(body)
    return digest(json.dumps([layout, files], sort_keys=True).encode())


def invoke(exe, work, user, *args):
    assert work.resolve() == work and user.resolve() == user and exe.is_file()
    assert all(
        re.fullmatch(r"[/a-zA-Z0-9._-]+", str(p)) and p.is_relative_to(ROOT)
        for p in (work, user, exe)
    )
    policy = (
        """(version 1)
(deny default)
(allow sysctl-read)
(allow file-read-metadata)
(allow process-exec (literal "EXE"))
(allow file-map-executable (literal "EXE") (subpath "/System") (subpath "/usr/lib"))
(allow file-read* (literal "EXE") (literal "/") (subpath "WORK") (subpath "TEMP")
 (subpath "/System") (subpath "/usr/lib")
 (subpath "/private/var/db/dyld") (subpath "/private/var/db/timezone")
 (subpath "/usr/share") (literal "/private/etc/localtime")
 (literal "/dev/null") (literal "/dev/random") (literal "/dev/urandom"))
(allow file-write* (subpath "TEMP") (literal "/dev/null"))
""".replace("EXE", str(exe))
        .replace("WORK", str(work))
        .replace("TEMP", str(user))
    )
    # The early client logs a timestamped warning about the deliberately
    # missing file. Supply the same empty client configuration to every run.
    local = user / "empty"
    local.write_text("apiVersion: v1\nkind: Config\nclusters: []\ncontexts: []\nusers: []\n")
    env = dict(
        HOME=str(user),
        GOMAXPROCS="2",
        HELM_NO_PLUGINS="1",
        KUBECONFIG=str(local),
        TMPDIR=str(user),
        PATH=str(user / "bin"),
        TZ="UTC",
        HELM_PLUGINS=str(user / "plugins"),
        HELM_CACHE_HOME=str(user / "cache"),
        HELM_CONFIG_HOME=str(user / "config"),
        HELM_DATA_HOME=str(user / "data"),
        GOTELEMETRY="off",
    )
    run = subprocess.run(
        ["/usr/bin/sandbox-exec", "-p", policy, exe, *args],
        cwd=work,
        env=env,
        capture_output=True,
        timeout=30,
    )

    def plain(blob):
        return (
            blob.decode()
            .replace(str(work), "<fixture>")
            .replace(str(user), "<scratch>")
            .replace(str(ROOT), "<root>")
        )

    out = plain(run.stdout)
    err = plain(run.stderr)
    assert run.returncode in (0, 1), (run.returncode, out[:650], err[:1000])
    assert all(
        t not in out + err
        for t in ("sandbox-exec:", "panic:", "fatal error:", "operation not permitted")
    ), (out[:610], err[:960])
    return dict(rc=run.returncode, out=out, err=err)


def score(reply):
    body = reply["out"] + "\n" + reply["err"]
    compact = body.lower()
    if not ("==> Linting" in body or "chart(s)" in body) and "Error:" in body:
        assert any(
            k in compact for k in ("schema", "not a directory", "cannot read", "templates")
        ), body[:570]
    warnings = [line for line in body.splitlines() if "templates/" in line.lower()]
    return dict(
        rc=reply["rc"],
        warning=any("[WARNING]" in s for s in warnings),
        info=any("[INFO]" in s for s in warnings),
        error=any("[ERROR]" in s for s in warnings),
        mismatch="schema" in compact
        and "string" in compact
        and ("number" in compact or "integer" in compact),
        wrong_type="not a directory" in compact,
        rendered="kind: ConfigMap" in body,
        output=digest(json.dumps(reply, sort_keys=True).encode()),
    )


def private(i, subset):
    h, k = jobs()[i]
    sealed = get(ROOT / "results" / f"build{i}.json")
    exe = ROOT / "bin" / f"helm{i}"
    run = validate(i, h, k)
    assert sealed == dict(
        **run,
        version="go version go1.27.5 darwin/arm64",
        toolchain=BUILD,
        binary=digest(exe.read_bytes()),
    )
    outcomes = []
    for layout in SCENARIOS if not subset else (subset,):
        for case in ("number", "string"):
            with tempfile.TemporaryDirectory(dir=ROOT / "tmp", prefix="chart-") as t:
                base = Path(t)
                work = base / "work"
                mark = bundle(work / "chart", layout, case)
                replies = {}
                for key, command in COMMANDS.items():
                    for repeat in range(2):
                        user = base / (key + str(repeat))
                        user.mkdir()
                        reply = invoke(exe, work, user, *command)
                        assert replies.setdefault(key, reply) == reply, (
                            i,
                            key,
                            reply,
                            replies[key],
                        )
                out = dict(layout=layout, case=case, mark=mark, observations=replies)
                if subset:
                    for label, v in replies.items():
                        print(label, v["rc"], (v["out"] + " " + v["err"])[:510], flush=True)
                outcomes.append(out)
    if not subset:
        stable(ROOT / "results" / f"cli{i}.json", json.dumps(outcomes, sort_keys=True) + "\n")
        print(
            i,
            [
                (s["layout"], s["case"], [s["observations"][k]["rc"] for k in COMMANDS])
                for s in outcomes
            ],
            flush=True,
        )


def publish():
    entries = []
    for i, (h, k) in enumerate(jobs()):
        name = ROOT / "results"
        doc = get(name / f"build{i}.json")
        assert doc["head"] == h and doc["variant"] == k
        for item in get(name / f"cli{i}.json"):
            scores = {j: score(r) for j, r in item.pop("observations").items()}
            entries.append(dict(order=i, build=doc, **item, tests=scores, copies=2))
    lines(PAPER / "helm-lint.jsonl", entries)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--layout", choices=SCENARIOS)
    p.add_argument("--publish", action="store_true")
    p.add_argument("indices", nargs="*", type=int)
    a = p.parse_args()
    if a.publish:
        publish()
    else:
        for i in a.indices or range(len(jobs())):
            private(i, a.layout)
