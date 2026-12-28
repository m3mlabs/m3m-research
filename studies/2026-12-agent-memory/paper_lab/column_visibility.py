"""Read-only SQLGlot source exports, shared and local parser controls. No database."""

import argparse
import io
import json
import tarfile
import tempfile
from pathlib import Path

from field_lab.history import digest, git
from replay_lab.controls import restricted
from replay_lab.validate import EMBEDDED, normalized
from review.citation_frame import PAPER

from .score import lines

REPO = Path(".cache/replay-v1/mirrors/tobymao__sqlglot.git").resolve()
OLD = "2ae7c621366dc802e5afae265981e32c2068a9f2"
NEW = "6678ee028d0de97d6cce222302da29477bd3d72b"
TEST = "c1f929fa6cf775bf778a0b832f6df8860bfe62b7"
DIALECT = "sqlglot/parsers/mysql.py"
BASE = "sqlglot/parser.py"
MYSQL = "tests/dialects/test_mysql.py"
TEST_FILES = (
    "tests/__init__.py",
    "tests/dialects/__init__.py",
    "tests/dialects/test_dialect.py",
    MYSQL,
)
CHANGE = b'        "INVISIBLE": lambda self: self.expression(exp.InvisibleColumnConstraint()),\n'
HEADER = b"    CONSTRAINT_PARSERS: t.ClassVar = {\n"

PROGRAM = r"""
import sys, json, resource, unittest, logging
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU,(20,20))
resource.setrlimit(resource.RLIMIT_FSIZE,(2*1024**2,2*1024**2))
path=Path.cwd()
import importlib.util
assert importlib.util.find_spec("sqlglot") is None
sys.path.insert(0,str(path))
import sqlglot
from tests.dialects.test_mysql import TestMySQL
assert Path(sqlglot.__file__).resolve()==path/"sqlglot/__init__.py"
assert not any(path.rglob("*.so"))
cases={
 "hide":"ALTER TABLE t ALTER COLUMN c SET INVISIBLE",
 "show":"ALTER TABLE t ALTER COLUMN c SET VISIBLE",
 "create":"CREATE TABLE foo (a INT INVISIBLE)",
 "add":"ALTER TABLE t ADD COLUMN c INT INVISIBLE",
 "control":"CREATE TABLE foo (a INT UNSIGNED ZEROFILL)"}
resp={"python":sys.version.split()[0],"tests":{},"outputs":{}}
for name in ['test_ddl','test_invisible_column']:
    if not hasattr(TestMySQL,name):continue
    result=unittest.TestResult()
    TestMySQL(name).run(result)
    assert result.testsRun==1 and not result.unexpectedSuccesses
    resp['tests'][name]={'errors':[txt.strip().split('\n')[-1] for t,txt in result.errors],
        'failures':[txt.strip().split('\n')[-1] for t,txt in result.failures],
        'skips':[why for t,why in result.skipped]}
logging.disable(logging.CRITICAL)
for dialect in ['mysql','','oracle','postgres','sqlite','tsql']:
    parser=sqlglot.Dialect.get_or_raise(dialect or None).parser()
    found={}
    for name,query in cases.items():
        r={}
        try:
            expr=sqlglot.parse_one(query,read=dialect or None)
            names=[type(v).__name__ for v in expr.walk()]
            r['node']=names[0]
            r['typed']=bool(('InvisibleColumnConstraint' if name in ('add','create') else
                       'ZeroFillColumnConstraint' if name=='control' else 'AlterColumn') in names)
            if name in ('hide','show') and r['typed']:
                target=expr.find(sqlglot.exp.AlterColumn)
                r['typed']=target.args.get("visible")==query.split()[-1]
            r['emitted']=expr.sql(dialect=dialect or None)
            r['exact']=r['emitted']==query
        except Exception as e:
            r['error']=type(e).__name__
        found[name]=r
    resp['outputs'][dialect or 'default']=dict(registered='INVISIBLE' in parser.CONSTRAINT_PARSERS,results=found)
print('__COLUMN__'+json.dumps(resp,sort_keys=True))
"""


def rev(x):
    return git(REPO, "rev-parse", "--verify", x + "^{commit}").strip().decode()


def archive(head, root):
    body = git(REPO, "archive", "--format=tar", head, "--", "sqlglot", *TEST_FILES)
    approved = {}
    for line in (
        git(REPO, "ls-tree", "-rz", head, "--", "sqlglot", *TEST_FILES).rstrip(b"\0").split(b"\0")
    ):
        spec, raw = line.split(b"\t", 1)
        mode, kind, oid = spec.split()
        assert mode in (b"100644", b"100755") and kind == b"blob"
        name = raw.decode("utf-8")
        assert name.endswith(".py") or name == "sqlglot/py.typed"
        if name.endswith(".py"):
            approved[name] = oid.decode()
    assert set(TEST_FILES) <= set(approved)
    unique = set()
    with tarfile.open(fileobj=io.BytesIO(body)) as stream:
        for item in stream:
            name = item.name
            if item.isdir():
                continue
            if name == "sqlglot/py.typed":
                continue
            assert item.isfile() and name in approved
            assert all(
                normalized(v) not in (".git", ".", "..", "") and v.encode() not in EMBEDDED
                for v in name.split("/")
            )
            assert normalized(name) not in unique and item.size < 4 * 1024**2
            unique.add(normalized(name))
            out = root / name
            assert out.resolve().is_relative_to(root)
            out.parent.mkdir(exist_ok=True, parents=True)
            data = stream.extractfile(item).read()
            from hashlib import sha1

            assert sha1(
                b"blob " + str(len(data)).encode() + b"\0" + data
            ).hexdigest() == approved.pop(name)
            out.write_bytes(data)
    assert not approved
    return len(unique), digest(body)


def apply(root, change):
    if change == "published":
        return
    if change == "tests":
        assert (root / MYSQL).read_bytes() == git(REPO, "cat-file", "blob", NEW + ":" + MYSQL)
        (root / MYSQL).write_bytes(git(REPO, "cat-file", "blob", TEST + ":" + MYSQL))
        return
    assert change in ("omit", "shared")
    before = (root / DIALECT).read_bytes()
    assert before.count(CHANGE) == 1
    (root / DIALECT).write_bytes(before.replace(CHANGE, b""))
    if change == "shared":
        shared = (root / BASE).read_bytes()
        assert shared.count(HEADER) == 1 and CHANGE not in shared
        (root / BASE).write_bytes(shared.replace(HEADER, HEADER + CHANGE))


def trial(venv, head, how):
    with tempfile.TemporaryDirectory() as scratch:
        root = Path(scratch).resolve()
        n, h = archive(head, root)
        apply(root, how)
        library = {
            f.relative_to(root).as_posix(): digest(f.read_bytes())
            for f in (root / "sqlglot").rglob("*.py")
        }
        stamp = digest(json.dumps(library, sort_keys=True).encode())
        tests = digest((root / MYSQL).read_bytes())
        reader = restricted(venv, root, PROGRAM)
        if reader.returncode or b"__COLUMN__" not in reader.stdout:
            raise ValueError((head, how, reader.returncode, reader.stderr[-1400:]))
        result = json.loads(reader.stdout.split(b"__COLUMN__")[-1])
        return dict(
            head=head, change=how, files=n, archive=h, library=stamp, tests=tests, result=result
        )


def examine():
    prior = rev(NEW + "^")
    assert rev(TEST + "^") == NEW and git(
        REPO, "diff", "--name-only", NEW, TEST
    ).decode().splitlines() == [MYSQL]
    commands = {
        "message": ["--regexp-ignore-case", "--grep=invisible", prior],
        "line": ["-GINVISIBLE", prior, "--", BASE, "sqlglot/generator.py"],
    }
    diff = git(REPO, "diff", "-U0", "--no-ext-diff", "--no-textconv", prior, NEW)
    assert b'"INVISIBLE"' in diff and b"4809" not in diff and OLD[:7].encode() not in diff
    hits = {
        k: git(REPO, "log", "--first-parent", "--format=%H", *cmd).decode().splitlines()
        for k, cmd in commands.items()
    }
    return dict(
        parent=prior,
        diff=digest(diff),
        reference=False,
        hits=hits,
        times={h: int(git(REPO, "show", "-s", "--format=%ct", h)) for h in (OLD, NEW, TEST)},
        steps=int(git(REPO, "rev-list", "--count", "--first-parent", OLD + ".." + NEW)),
        method=digest(PROGRAM.encode()),
    )


def run(venv):
    jobs = [(rev(x), "published") for x in (OLD + "^", OLD, NEW + "^", NEW, TEST)]
    jobs += [(h, k) for h in [NEW, TEST] for k in ("shared", "omit")] + [(NEW, "tests")]
    answers = []
    for _ in range(2):
        for head, how in jobs:
            x = trial(venv, head, how)
            print(head[:9], how, x["result"]["tests"], flush=True)
            answers.append(x)
    assert answers[: len(jobs)] == answers[len(jobs) :]
    lines(PAPER / "column-replays.jsonl", answers)
    lines(PAPER / "column-evidence.jsonl", [examine()])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--venv", type=Path, required=True)
    run(parser.parse_args().venv.resolve())
