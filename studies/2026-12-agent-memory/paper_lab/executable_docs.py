"""Post hoc check. Can executable examples detect the otherwise missed force reversal?"""

import argparse
import json
from pathlib import Path

from field_lab.history import digest, git
from replay_lab.controls import restricted

from .convention import LATER, TIP, checkout, package_only
from .effects import DEST
from .real import envs, population
from .score import table
from .survival import check_env

DOCS = "5cc71ab22cdbe4d332bbe0a17191603288d97e2b"
SCRIPT = r"""
import sys,os,json,importlib,resource,doctest as dt
resource.setrlimit(resource.RLIMIT_CPU,(70,70))
resource.setrlimit(resource.RLIMIT_FSIZE,(2**20,2**20))
sys.path.insert(0,os.getcwd())
import sympy
assert sympy.__file__.startswith(os.getcwd()+"/")
from sympy.testing.runtests import SymPyDocTestFinder,SymPyDocTestRunner,SymPyOutputChecker,setup_pprint
module=importlib.import_module("sympy.physics."+sys.argv[1]+".musculotendon")
failed=[]
error=[]
force=[]
def observe_failure(out,test,example,got):
    failed.append(example.source.strip())
def observe_exception(out,test,example,exc):
    error.append(type(exc[1]).__name__)
setup_pprint()
attempts=0
for test in SymPyDocTestFinder().find(module):
    test.globs={}
    runner=SymPyDocTestRunner(verbose=False,optionflags=dt.ELLIPSIS|dt.NORMALIZE_WHITESPACE|dt.IGNORE_EXCEPTION_DETAIL)
    runner._checker=SymPyOutputChecker()
    runner.report_failure=observe_failure
    runner.report_unexpected_exception=observe_exception
    force.extend(e.source.strip() for e in test.examples if e.source.strip().endswith(".force"))
    bad,total=runner.run(test,out=lambda x:None,clear_globs=False)
    attempts+=total
print(json.dumps(dict(attempts=attempts,exceptions=error,failures=failed,targets=force)))
"""


def run(folder):
    check_env(folder)
    item = population()["sympy__sympy-25071"]
    repo = item["mirror"]
    venv = envs(folder)["controls", "3.12.14"].resolve()
    revs = git(repo, "rev-list", "--first-parent", TIP).decode().splitlines()
    assert revs.index(LATER) > revs.index(DOCS)
    intro = git(
        repo,
        "log",
        "--first-parent",
        "--diff-merges=first-parent",
        "--format=TAG %H",
        "-G",
        ">>> (elastic|rigid)_tendon_muscle[.]force",
        LATER + ".." + TIP,
        "--",
        "sympy/physics",
    ).splitlines()
    assert [r.decode() for r in intro if r.startswith(b"TAG ")] == ["TAG " + DOCS]
    results = []
    for rev in (LATER, DOCS, TIP):
        topic = "_biomechanics" if rev != TIP else "biomechanics"
        content = package_only(repo, rev)
        for undo in (False, True):
            for trial in range(2):
                with checkout(content, topic, undo) as (root, path, line):
                    result = restricted(venv, root, SCRIPT, topic, timeout=145)
                    if result.returncode:
                        raise ValueError(result.stderr[-900:])
                    observed = json.loads(result.stdout)
                    print(rev[:10], undo, trial, str(observed)[:330], flush=True)
                    fail = observed["failures"]
                    targets = observed["targets"]
                    assert not observed["exceptions"] and set(fail) <= set(targets)
                    assert len(targets) == (0 if rev == LATER else 2)
                    results.append(
                        dict(
                            rev=rev,
                            distance=revs.index(LATER) - revs.index(rev),
                            trial=trial,
                            remove_minus=int(undo),
                            sha=digest(path.read_bytes()),
                            line=line,
                            attempts=observed["attempts"],
                            targets="|".join(sorted(targets)),
                            failures=len(fail),
                            failed="|".join(sorted(fail)),
                        )
                    )
    table(DEST / "convention-docs.csv", results)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--envs", type=Path, required=True)
    run(p.parse_args().envs.resolve())
