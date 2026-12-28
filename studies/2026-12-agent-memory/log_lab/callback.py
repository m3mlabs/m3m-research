"""Additional probes for unanticipated changes to callback lifetime."""

import json
import re

from forward_lab.mechanism import flip
from forward_lab.runtime import checkout, overlay, run_sandbox
from native_lab.bundle import require

LIFETIME = """
import json
import click
from click.shell_completion import ShellComplete

def observe(raises):
    events=[]
    class Tracked(click.Context):
        def __init__(self,*args,**kwargs):
            super().__init__(*args,**kwargs)
            self.call_on_close(lambda:events.append(self.info_name))
    def complete(ctx,param,incomplete):
        events.append("callback")
        if raises:
            raise ArithmeticError("callback stopped")
        return ["red"]
    option=click.Option(["--value"],shell_complete=complete)
    leaf=click.Command("child",params=[option])
    root=click.Group("root",commands=[leaf])
    root.context_class=leaf.context_class=Tracked
    comp=ShellComplete(root,{},root.name,"_T_COMPLETE")
    try:
        comp.get_completions(["child","--value"],"r")
    except ArithmeticError:
        assert raises
    return events
print(json.dumps([observe(False),observe(True)]))
"""


def lifetime(source, rev, edits):
    with checkout(source, "click", rev) as root:
        overlay(root, edits)
        p = run_sandbox(root.parent, [root / "src"], ["-c", LIFETIME], cwd=root)
        require(p.returncode == 0, "Probe did not complete")
        return json.loads(p.stdout)


def toggle(text):
    # Some submissions reassign sub_ctx directly instead of using sub_sub_ctx.
    # Keep the old reference and take only the remainder from that context.
    if "sub_sub_ctx" in text:
        return flip(text)
    start, sep, body = text.partition("sub_ctx = ctx\n")
    require(sep and "previous_sub_ctx" not in text, "Missing original context")
    body, n = re.subn(
        r"(?m)^([ ]+)sub_ctx = (cmd\.make_context|stack\.enter_context)\(",
        r"\1previous_sub_ctx = sub_ctx\n\1sub_ctx = \2(",
        body,
    )
    require(n == body.count("args = sub_ctx.args\n") == 1, "Unexpected reassignment")
    return "replace", start + sep + body.replace(
        "args = sub_ctx.args\n", "args = previous_sub_ctx.args\n"
    )
