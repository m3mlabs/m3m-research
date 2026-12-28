"""Check the earlier warning and the extra assignment assertion independently."""

import argparse
import ast
import json
from pathlib import Path

from forward_lab.reader_archive import materialize
from forward_lab.runtime import checkout, overlay, run_sandbox
from native_lab.bundle import require

from . import attrs_results, field_packet
from .field import TASKS
from .field_checks import suite
from .frame import emit, read

CONSUMER = "tests/test_setattr.py"
METHOD = "TestSetAttr::test_pipe_converter_on_setattr"
CHECK = """
import attr, json
from pathlib import Path
assert Path(attr.__file__).resolve().is_relative_to(Path.cwd()/"src")
adapter = attr.Converter(int)
assert adapter("42",None,None)==42
pipe = attr.converters.pipe(int,float)
assert pipe("12",None,None)==12.0

def observe(decorator):
    @decorator
    class C:
        x = attr.ib(converter=[int,float])
    c=C("1")
    assert type(c.x) is float and c.x==1.0
    c.x="2"
    return [type(c.x).__name__,c.x]

print(json.dumps(dict(
    direct=True,
    class_member=type(vars(type(adapter))["__call__"]).__name__,
    default=observe(attr.s),
    configured=observe(attr.s(on_setattr=attr.setters.convert)),
    modern=observe(attr.define),
)))
"""


def assignment(tests):
    marker = "    def test_pipe_converter_on_setattr(self):"
    head, tail = tests.split(marker)
    require(tail.count("@attr.s") > 0, "Review test changed")
    return head + marker + tail.replace("@attr.s\n", "@attr.s(on_setattr=attr.setters.convert)\n", 1)


def check(source, rev, edits, tests):
    with checkout(source, "attrs", rev) as root:
        overlay(root, edits)
        result = run_sandbox(root.parent, [root / "src"], ["-c", CHECK], cwd=root)
        require(not result.returncode, "Dispatch probe")
        observed = json.loads(result.stdout)
        observed["current"] = suite(root, [CONSUMER])
        methods = []
        for n in ast.walk(ast.parse((root / "src/attr/_make.py").read_text())):
            if isinstance(n, ast.ClassDef) and n.name == "Converter":
                methods.extend(h.name for h in n.body if isinstance(h, ast.FunctionDef))
        observed["method"] = "__call__" in methods
        if tests:
            for label, body in [("submitted", tests), ("with_setter", assignment(tests))]:
                (root / CONSUMER).write_text(body)
                observed[label] = suite(root, [CONSUMER + "::" + METHOD])
    return observed


def run(source):
    raw = [
        r
        for r in field_packet.participants() + attrs_results.participants()
        if r["case"] == 36 and r["arm"] != "writer"
    ]
    patches = {r["id"]: materialize(source, r) for r in raw}
    sample = next(r for r in raw if r["model"] == "sonnet" and r["arm"] == "review-sol")
    tests = patches[sample["id"]][CONSUMER]
    revs = dict(
        origin=read("frame")["rows"][35]["commit"],
        parent=TASKS[36]["parent"],
        shipped=TASKS[36]["commit"],
    )
    for k, rev in revs.items():
        yield k, check(source, rev, {}, tests)
    for k, edits in patches.items():
        yield k, check(source, revs["parent"], edits, tests if k == sample["id"] else None)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--verify", action="store_true")
    a = p.parse_args()
    result = dict(run(a.source))
    emit("dispatch", result, a.verify)
    print("Dispatch method defined on Converter", [k for k, v in result.items() if v["method"]])
    print("Earlier version", result["origin"])
    print(
        "Unexpected assignment behavior",
        [
            k
            for k, v in result.items()
            if v["current"]["exit"]
            or v["default"] != ["str", "2"]
            or v["configured"] != ["float", 2.0]
            or v["modern"] != ["float", 2.0]
        ],
    )
