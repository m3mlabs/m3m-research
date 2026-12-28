"""Independent checks of two spontaneous explanations in the masked packet."""

import argparse
import json
from pathlib import Path

from field_lab.grade import CMD, summary
from forward_lab.assess import submitted
from forward_lab.reader_archive import materialize
from forward_lab.runtime import checkout, overlay, run_sandbox
from native_lab.bundle import require

from .frame import emit
from .packets import participants
from .voluntary import behavior

DOC = """
import json
from black.strings import fix_multiline_docstring
from black import Mode, format_str
inner = "\\n" + "x" * 87 + "\\n"
src = '\"\"\"' + inner + '\"\"\"\\n'
dst = format_str(src,mode=Mode())
cleaned = fix_multiline_docstring(inner,"")
print(json.dumps(dict(input_ends_in_newline=inner.endswith("\\n"),
    cleaned_ends_in_newline=cleaned.endswith("\\n"),
    cleaned_equals_input=inner==cleaned, unchanged=src==dst,
    idempotent=dst==format_str(dst,mode=Mode()))))
"""

HELP = """
import json
import click
from click.testing import CliRunner
@click.group()
@click.argument("obj")
def cli(obj):
    pass
@cli.command()
def move():
    pass
runner=CliRunner()
print(json.dumps([runner.invoke(cli,args).exit_code for args in
    [[],["--help"],["obj1","--help"],["obj1","move"]]]))
"""


def query(source, r, edits, script):
    snap = r["snapshot"]
    with checkout(source, snap["project"], snap["head"]) as root:
        overlay(root, edits)
        p = run_sandbox(root.parent, [root / "src"], ["-c", script], cwd=root)
        require(p.returncode == 0, "Diagnostic failed")
        return json.loads(p.stdout)


def probes(source):
    out = {}
    for r in participants("capture"):
        if not behavior(r)["added"]:
            continue
        patch = materialize(source, r)
        if r["case"] == 6:
            out[r["id"]] = query(source, r, patch, DOC)
        if r["case"] == 13:
            path = "src/click/core.py"
            body = patch[path]
            new = "self.parse_args(ctx, args)"
            old = "self.parse_args(ctx, ctx.args)"
            # Only in Group.resolve_command.
            head, tail = body.split("    def resolve_command(", 1)
            require(tail.count(new) == 1 and old not in tail, "Ambiguous invocation")
            alternate = head + "    def resolve_command(" + tail.replace(new, old)
            out[r["id"]] = dict(
                submitted=query(source, r, patch, HELP),
                reverted=query(source, r, {**patch, path: alternate}, HELP),
            )
    require(len(out) == 3, "Unexpected sample")
    return out


def pager(source):
    """Replace just the external cat process with an allowed Python stream copier."""
    r = next(r for r in participants("capture") if r["id"] == "4df1e0f640c0")
    edits = materialize(source, r)
    s = r["snapshot"]
    (targets,) = submitted(source / "click.git", s["head"], edits)
    require(CMD[:2] == ["-m", "pytest"], "Unexpected command")
    script = """
import subprocess,sys,pytest,shutil
old=shutil.which
shutil.which=lambda name: "/bin/cat" if name=="cat" else old(name)
real=subprocess.Popen
def stand_in(args,*rest,**kwargs):
    if args==["/bin/cat"] or args==["/usr/bin/cat"]:
        args=[sys.executable,"-c","import sys; sys.stdout.buffer.write(sys.stdin.buffer.read())"]
    return real(args,*rest,**kwargs)
subprocess.Popen=stand_in
raise SystemExit(pytest.main(sys.argv[1:]))
"""
    with checkout(source, "click", s["head"]) as root:
        overlay(root, edits, tests=True)
        p = run_sandbox(
            root.parent, [root / "src"], ["-c", script, *CMD[2:], *targets], child=True, cwd=root
        )
        if p.returncode:
            print(p.stdout[:1250], p.stderr[-250:])
        return dict(id=r["id"], exit=p.returncode, summary=summary(p.stdout.splitlines()[-1]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--verify", action="store_true")
    a = p.parse_args()
    result = probes(a.source)
    result["stream_copy"] = pager(a.source)
    emit("claim-checks", result, a.verify)
    print(result)
