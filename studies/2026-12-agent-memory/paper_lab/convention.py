"""Did an expansion-positive convention remain detectable in another module?"""

import argparse
import io
import json
import tarfile
import tempfile
from collections import Counter
from contextlib import contextmanager
from pathlib import Path

from field_lab.history import digest, git
from replay_lab.controls import restricted
from replay_lab.validate import EMBEDDED, normalized

from .adjudicate import CHECK
from .effects import DEST
from .real import envs, population
from .score import lines, table
from .survival import check_env

FIRST = "de5cee903013f5c3aa25bd39b876144bdd4a798c"
LATER = "351cc00be3be983d4dca6a3ad3cdc7728c53afa9"
TIP = "18d7b50e6f55eef477665005d1fb522ed3390f98"
SCRIPT = r"""
import sys, os, json, resource, importlib
resource.setrlimit(resource.RLIMIT_CPU,(50,50))
resource.setrlimit(resource.RLIMIT_FSIZE,(2**20,2**20))
sys.path.insert(0,os.getcwd())
import sympy
assert sympy.__file__.startswith(os.getcwd()+"/")
from sympy import simplify
from sympy.physics.vector import Point, ReferenceFrame, dynamicsymbols
from sympy.physics.mechanics.pathway import LinearPathway
m=importlib.import_module("sympy.physics."+sys.argv[1]+".musculotendon")
a=importlib.import_module("sympy.physics."+sys.argv[1]+".activation")
axis=ReferenceFrame("N").x
origin=Point("origin")
insertion=Point("insertion")
q=dynamicsymbols("q")
insertion.set_pos(origin, q*axis)
path=LinearPathway(origin,insertion)
act=a.FirstOrderActivationDeGroote2016("line")
muscle=m.MusculotendonDeGroote2016("line",path,act,
           musculotendon_dynamics=m.MusculotendonFormulation.RIGID_TENDON)
# Normalize the signed force component at each end by a symbolic tension
# and by the signed projection of the unit path direction on the x axis.
out={}
for point,force in muscle.to_loads():
    ratio=simplify(force.dot(axis)*path.length/(muscle._F_T*q))
    assert ratio in (-1,1)
    out[point.name]=int(ratio)
assert sorted(out)==["insertion","origin"]
print(json.dumps(out))
"""


def package_only(repo, rev):
    # Neither snapshot goes to a model. Export only regular library files and data.
    # Omit embedded instructions even in the offline evaluator.
    paths = {}
    for row in git(repo, "ls-tree", "-rz", rev, "--", "sympy").rstrip(b"\0").split(b"\0"):
        meta, name = row.split(b"\t", 1)
        if EMBEDDED.intersection(name.split(b"/")):
            continue
        assert meta.split()[0] in (b"100644", b"100755")
        parts = name.decode().split("/")
        assert parts[0] == "sympy" and all(
            normalized(t) not in ("..", ".", ".git", "") for t in parts
        )
        for j in range(1, len(parts) + 1):
            path = "/".join(parts[:j])
            assert paths.setdefault(normalized(path), path) == path
    return git(repo, "archive", "--format=tar", rev, "sympy")


@contextmanager
def checkout(content, topic, undo):
    with tempfile.TemporaryDirectory() as d:
        root = Path(d).resolve()
        with tarfile.open(fileobj=io.BytesIO(content)) as stream:
            for info in stream:
                if EMBEDDED.intersection(info.name.encode().split(b"/")):
                    continue
                assert info.isfile() or info.isdir()
                assert info.name.split("/")[0] == "sympy"
                stream.extract(info, root, filter="data")
        package = Path("sympy/physics") / topic
        path = root / package / "musculotendon.py"
        src = path.read_text()
        assert src.count("self._force = -self._F_T") == 1
        assert "forces are contractile" in src
        loc = next(
            i for i, line in enumerate(src.splitlines(), 1) if "self._force = -self._F_T" in line
        )
        if undo:
            path.write_text(src.replace("self._force = -self._F_T", "self._force = self._F_T"))
        yield root, path, loc


def trial(venv, content, topic, undo):
    with checkout(content, topic, undo) as (root, path, loc):
        package = path.parent.relative_to(root)
        script = restricted(venv, root, SCRIPT, topic, timeout=90)
        if script.returncode:
            raise ValueError(script.stderr[-800:])
        forces = json.loads(script.stdout)
        names = sorted(
            str(p.relative_to(root)) for p in (root / package / "tests").glob("test_*.py")
        )
        assert len(names) == 4
        # Optional-dependency skips occur during setup. Preserve them separately.
        code = CHECK.replace(
            "else 'unavailable'",
            "else ('skipped' if report.skipped else report.when+'_failure')",
        )
        assert code != CHECK
        run = restricted(venv, root, code, "sympy", *names, timeout=240)
        if run.returncode or b"\n__OUTCOME__" not in run.stdout:
            raise ValueError((run.stderr[-480:], run.stdout[-540:]))
        record = json.loads(run.stdout.rsplit(b"\n__OUTCOME__", 1)[1])
        result = Counter(record["outcomes"].values())
        if record["exit"] not in (0, 1):
            raise ValueError((result, run.stdout[:640]))
        return dict(
            line=loc,
            path=str(path.relative_to(root)),
            sha=digest(path.read_bytes()),
            files=names,
            loads=forces,
            tests=record,
        )


def main(folder):
    check_env(folder)
    item = population()["sympy__sympy-25071"]
    repo = item["mirror"]
    assert item["meta"]["landing"] == FIRST
    # The later tree requires 3.10+. Use the same existing 3.12 runtime on both trees.
    version = "3.12.14"
    venv = envs(folder)["controls", version].resolve()
    revs = git(repo, "rev-list", "--first-parent", TIP).decode().splitlines()
    assert revs.index(FIRST) > revs.index(LATER)
    parent = revs[revs.index(LATER) + 1]
    prev = git(repo, "show", parent + ":sympy/physics/mechanics/actuator.py").decode().splitlines()
    prior = [n for n, s in enumerate(prev, 1) if "expansile" in s]
    assert prior
    results = []
    summary = []
    for rev, topic in [(LATER, "_biomechanics"), (TIP, "biomechanics")]:
        content = package_only(repo, rev)
        for undo in (False, True):
            for attempt in range(2):
                result = trial(venv, content, topic, undo)
                counts = Counter(result["tests"]["outcomes"].values())
                label = dict(
                    rev=rev,
                    runtime=version,
                    parent_of_introduction=parent,
                    earlier_lines="|".join(map(str, prior)),
                    distance=revs.index(FIRST) - revs.index(rev),
                    remove_minus=int(undo),
                    repeat=attempt,
                )
                results.append(dict(**label, **result))
                summary.append(
                    dict(
                        **label,
                        path=result["path"],
                        line=result["line"],
                        **result["loads"],
                        tested=counts.total(),
                        **counts,
                    )
                )
                print(rev[:10], undo, attempt, counts, result["loads"], flush=True)
    lines(DEST / "convention-checks.jsonl", results)
    table(DEST / "convention.csv", summary)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--envs", type=Path, required=True)
    a = p.parse_args()
    main(a.envs.resolve())
