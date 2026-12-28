"""Compare two completion paths independently from user-visible reports."""

import json
from .runtime import checkout, overlay, run_sandbox, suite
from .checks import result

SCRIPT = """
import json
from click import Group,Command,Option,Choice,Context
from click.shell_completion import ShellComplete

def complete(tool,args,word):
    comp=ShellComplete(tool,{},tool.name,"_T_COMPLETE")
    return [s.value for s in comp.get_completions(args,word)]

def option():
    return Option(["--tag"], type=Choice(["folder","road"]))

def nested():
    root=Group("root",commands=[
        Group("lake",commands=[Group("get",commands=[Command("data",params=[option()])])])])
    return complete(root,["lake","get"],"d")==["data"] and complete(
        root,["lake","get","data","--tag"],"r")==["road"]

def chained():
    root=Group("root",chain=True,commands=[Command("one"),Command("two",params=[option()])])
    return complete(root,["one","two","--tag"],"f")==["folder"] and complete(
        root,["one","two"],"--t")==["--tag"]

def cleanup():
    closed=[]
    class Tracked(Context):
        def __init__(self,*a,**kw):
            super().__init__(*a,**kw)
            self.call_on_close(lambda:closed.append(self.info_name))
    leaf=Command("hello",params=[option()])
    root=Group("root",commands=[leaf])
    root.context_class=leaf.context_class=Tracked
    complete(root,["hello"],"--t")
    return sorted(closed)==["hello","root"]

def trial(f):
    try:
        return f()
    except Exception:
        return False

print(json.dumps([trial(f)for f in (nested,chained,cleanup)]))
"""


def completion(source, rev, edits):
    with checkout(source, "click", rev) as root:
        overlay(root, edits)
        p = run_sandbox(root.parent, [root / "src"], ["-c", SCRIPT], cwd=root)
        nested, chain, clean = json.loads(p.stdout)
    tests = suite(source, "click", rev, edits, ["tests/test_shell_completion.py"])
    return [
        result("Nested names and choice values", nested, "Three levels of commands", "task"),
        result("Second command in a chain", chain, "Option and value completions", "boundary"),
        result("Completion still cleans up contexts", clean, "Two registered callbacks", "boundary"),
        result("Original completion suite", tests["exit"] == 0, tests["summary"]),
    ]
