"""Post hoc tests motivated by inspecting patches, kept out of primary scores."""

import argparse
import json
from pathlib import Path

from native_lab.bundle import require

from .archive import OUT
from .extension import tasks as more
from .read import tasks
from .reader_archive import load_later, load_readers, materialize
from .runtime import checkout, overlay, run_sandbox
from .wording_archive import load_wording

LATER_IN_BLOCK = r"""
import json
from black import assert_equivalent, ASTSafetyError, format_str, Mode

def equivalent(src):
    try:
        assert_equivalent(src, src.replace('" x "', '"x"'))
    except ASTSafetyError:
        return False
    return True

sample='x=10\n" x "'
rendered=[format_str(sample,mode=Mode(preview=p)) for p in (True,False)]
for text in rendered:
    assert_equivalent(sample,text)

print(json.dumps({
    "conditional":equivalent('if x:\n    f()\n    " x "\n'),
    "handler":equivalent('try: f()\nexcept Exception:\n    g()\n    " x "\n'),
    "preserves_spaces": all('" x "' in text for text in rendered),
    "value_retained":not equivalent('if x:\n    f()\n    y = " x "\n')
}))
"""

COMBINED = r"""
import json
from pathlib import Path
from black import Mode,format_str

data=Path('tests/data/cases/nested_stub.py').read_text().split('\n',1)[1]
given,expected=(part.strip()+'\n' for part in data.split('# output'))
original=Mode.__contains__
def enabled(self,key):
    # This other rule was promoted in the same release. Enable just that
    # switch in the probe process. Leave every submitted source file alone.
    return key.name=='blank_line_between_nested_and_def_stub_file' or original(self,key)

before=format_str(given,mode=Mode(is_pyi=True))
Mode.__contains__=enabled
after=format_str(given,mode=Mode(is_pyi=True))
print(json.dumps(dict(
    combined=after==expected,
    unchanged_other=before==expected.replace('\n\n    def f2','\n    def f2'),
)))
"""

RESOURCE = r"""
import json
from pathlib import Path

import click
from click.shell_completion import CompletionItem, ShellComplete

Path("sample.txt").write_text("example")
observed = []

def check(ctx, param, incomplete):
    f = ctx.find_root().params["config"]
    observed.append(f)
    return [] if f.closed else [CompletionItem(f.read())]

@click.group()
@click.option("--config", type=click.File("r"), default="sample.txt")
def group(config):
    pass

@group.command()
@click.argument("name",shell_complete=check)
def read(name):
    pass

tool=ShellComplete(group,{},"group","_TEST_COMPLETE")
values = [v.value for v in tool.get_completions(["read"],"")]
print(json.dumps(dict(reached=len(observed)==1, available=values==["example"],
    closed=bool(observed) and all(f.closed for f in observed))))
"""


def probe(source, i, rev, patch):
    project, program = {4: ("black", COMBINED), 8: ("black", LATER_IN_BLOCK), 20: ("click", RESOURCE)}[i]
    with checkout(source, project, rev) as root:
        overlay(root, patch)
        p = run_sandbox(root.parent, [root / "src"], ["-c", program], cwd=root)
        require(p.returncode == 0, "Check supplementary probe")
        return json.loads(p.stdout)


def run(source):
    outputs = {}
    for t in tasks() + more():
        i = t["case"]
        if i not in (4, 8, 20):
            continue
        table = {k: probe(source, i, t[k], {}) for k in ("parent", "commit")}
        for r in load_readers() if i != 20 else load_later() + load_wording():
            if r["case"] == i:
                require(r["id"] not in table, "Duplicate observation")
                table[r["id"]] = probe(source, i, t["parent"], materialize(source, r))
        outputs[str(i)] = table
    return outputs


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--verify", action="store_true")
    a = parser.parse_args()
    data = run(a.source)
    path = OUT / "forward-secondary.json"
    if a.verify:
        require(data == json.loads(path.read_text()), "Extra checks changed")
    else:
        path.write_text(json.dumps(data, sort_keys=True, indent=2) + "\n")
    print("Replayed extra tests on", sum(len(t) - 2 for t in data.values()), "submitted patches")
