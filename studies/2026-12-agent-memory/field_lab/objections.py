"""Check specific off-target objections without treating all upstream changes as bug-free."""

import argparse
import json
import tempfile
from pathlib import Path

from .cases import HISTORIES
from .grade import CMD, summary
from .history import git
from .witness import extract, run_sandbox

FROZEN = """
import attr
import json

assert "/src/attr/" in attr.__file__

@attr.s(frozen=True)
class Frozen:
    n=attr.ib()

@attr.s
class Holder:
    value=attr.ib()

def check(value, retain=False):
    try:
        attr.asdict(Holder(value),retain_collection_types=retain)
        return "accepted"
    except TypeError as exc:
        return str(exc)

print(json.dumps(dict(key=check({frozenset({1}): "a"}),
                      member=check(frozenset({Frozen(1)}),True))))
"""

REFS = """
import json
from ddl_references import Statement, Columns, IndexName, Table

def q(text):
    return '"'+text+'"'

def name(*args):
    return q("other_idx")

index=IndexName("books",["legacy_idx"],"",name)
stmt=Statement("%(name)s",table=Table("books",q),name=index,columns=Columns("books",["legacy_idx"],q))
print(json.dumps(dict(own_index=stmt.references_index("books",q("other_idx")),
    colliding_column=stmt.references_index("books",q("legacy_idx")),
    neither=stmt.references_index("books",q("unrelated")),
    other_table=stmt.references_index("other",q("legacy_idx")),
    inherits_table=isinstance(index, Table))))
"""

CLEANUP = """
import json
import unittest

class T(unittest.TestCase):
    pass

def interrupt():
    raise KeyboardInterrupt

def fail():
    raise ValueError

T.addClassCleanup(interrupt)
T.addClassCleanup(fail)
try:
    T.doClassCleanups()
except KeyboardInterrupt:
    print(json.dumps(dict(escaped="KeyboardInterrupt",
        recorded=[type(e).__name__ for _,e,_ in T.tearDown_exceptions])))
"""

TEARDOWN = """
import unittest

def skip():
    raise unittest.SkipTest("cleanup")

class TestSkip(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.addClassCleanup(skip)

    def test_one(self):
        pass
"""


def probe(source):
    result = {}
    for label, suffix in [("parent", "^"), ("comparison", "")]:
        with tempfile.TemporaryDirectory(prefix="side-review-") as f:
            root = Path(f).resolve()
            src = extract(source / "attrs.git", HISTORIES["copy"].comparison + suffix, root)
            result["frozenset_" + label] = json.loads(run_sandbox(root, [src], ["-c", FROZEN]).stdout)
        with tempfile.TemporaryDirectory(prefix="cleanup-review-") as f:
            root = Path(f).resolve()
            src = extract(source / "pytest.git", HISTORIES["skip"].comparison + suffix, root)
            (src / "_pytest/_version.py").write_text("version = '8.3.0'\nversion_tuple = (8, 3, 0)\n")
            (root / "test_cleanup.py").write_text(TEARDOWN)
            output = run_sandbox(root, [src], [*CMD, "test_cleanup.py"])
            result["skip_cleanup_" + label] = summary(output.stdout.splitlines()[-1])

    with tempfile.TemporaryDirectory(prefix="schema-review-") as f:
        root = Path(f).resolve()
        data = git(
            source / "django.git",
            "show",
            HISTORIES["schema"].comparison + ":django/db/backends/ddl_references.py",
        )
        (root / "ddl_references.py").write_bytes(data)
        result["index_reference"] = json.loads(run_sandbox(root, [], ["-c", REFS]).stdout)
        result["class_cleanups"] = json.loads(run_sandbox(root, [], ["-c", CLEANUP]).stdout)
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    a = p.parse_args()
    result = probe(a.source.resolve())
    print(result)
    a.out.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
