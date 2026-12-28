"""Explain a change in the result of the Click source intervention."""

import argparse
import csv
import json
import tempfile
from pathlib import Path

from native_lab.world import command, isolated
from replay_lab.controls import preflight, restricted

from .click_case import BASE, PATH, extract, toggle
from .design import ROOT
from .routes import hook, prepare, verify_blob
from .score import get, lines
from .workspace import CLI

QUERIES = """
import sys,json,resource
from pathlib import Path
resource.setrlimit(resource.RLIMIT_CPU, (7,7))
sys.path.insert(0,str(Path.cwd()/'src'))
import click
assert Path(click.__file__).resolve().is_relative_to(Path.cwd()/'src')
from click import Group,Command,Context,Option,Choice
from click.shell_completion import ShellComplete
tests=[
    (["one","two","--tag"],"f",["folder"]),
    (["one","two"],"--t",["--tag"]),
    (["one","two","three","--tag"],"r",["road"])
]
def one(args,word,expected,instrument):
    opened=[]
    closed=[]
    class Tracked(Context):
        def __init__(self,*a,**kw):
            super().__init__(*a,**kw)
            opened.append(self.info_name)
            self.call_on_close(lambda: closed.append(self.info_name))
    def option():
        return Option(["--tag"],type=Choice(["folder","road"]))
    commands=[Command("one"),Command("two",params=[option()])]
    if "three" in args:
        commands.append(Command("three",params=[option()]))
    root=Group("root",chain=True,commands=commands)
    if instrument:
        for obj in [root]+commands:
            obj.context_class=Tracked
    comp=ShellComplete(root,{},root.name,"_T_COMPLETE")
    error=None
    try:
        got=[s.value for s in comp.get_completions(args.copy(),word)]
    except Exception as e:
        error=type(e).__name__
        got=None
    return dict(answer=got,opened=opened,closed=closed,error=error,correct=got==expected)
print(json.dumps([dict(args=args,word=word,expected=want,plain=one(args,word,want,False),
    logged=one(args,word,want,True)) for args,word,want in tests]))
"""


def play(files, venv):
    with tempfile.TemporaryDirectory(prefix="audit-chain-") as work:
        root = Path(work).resolve()
        for name, body in files.items():
            dest = root / name
            dest.parent.mkdir(exist_ok=True, parents=True)
            dest.write_bytes(body)
        response = restricted(venv, root, QUERIES, timeout=35)
        assert response.returncode == 0
        return json.loads(response.stdout)


def tests(rows, mirror, venv):
    assert preflight(venv) == "3.12.14"
    out = []
    for i in (243, 244, 245):
        rev = rows[i]["rev"]
        files = extract(mirror, rev)
        for state in ("original", "swap"):
            if state == "swap":
                files[PATH] = toggle(files[PATH].decode())[2].encode()
            for repeat in range(2):
                for ix, item in enumerate(play(files, venv)):
                    out.append(dict(step=i, rev=rev, mode=state, trial=repeat, index=ix, **item))
                    if not repeat:
                        print(i, state, ix, item["logged"])
    assert len(out) == 36
    lines(ROOT / "paper/click-context.jsonl", out)


def delivery(rows, mirror, *, confirmed=False):
    used = get(ROOT / "paper/click-message.json")
    note = used["text"]["specific"]
    new = "While completing chained commands, consume the parsed child's remaining arguments once per command. Check the second option and its values as well as creation and cleanup of each context. See Click change 2935."
    links = [f"{PATH}:{s['start']}-{s['end']}" for s in used["links"]]
    out = []
    surfaces = []
    with tempfile.TemporaryDirectory(prefix="click-warning-") as td:
        folder = Path(td).resolve()
        repo, g = prepare(folder, mirror, [PATH], BASE)
        env = isolated(folder / "store")
        uid = json.loads(command(repo, env, CLI, "link", *links, "--reason", note, "--json"))["id"]
        if confirmed:
            # The rehearsal is isolated. At BASE the old source and behavioral
            # probes verify the two context mistakes in the archived explanation.
            shown = command(repo, env, CLI, "show", uid)
            assert note in shown
            lookup = json.loads(command(repo, env, CLI, "lookup", links[1], "--json"))
            first = next(v for s in lookup["sites"] for v in s["raises"] if v["id"] == uid)
            assert first["reason"] == note and first["tier"] == "proposed"
            command(repo, env, CLI, "confirm", uid, "--expect", first["token"], "--json")
        for i in [0, 38, 39, 243, 244, 245]:
            rec = rows[i]
            n = int(rec["line"])
            g("checkout", "-qB", "main", rec["rev"])
            verify_blob(repo, mirror, rec["rev"], PATH, n)
            region = f"{n - 10},{n + 11}p"
            answer = command(repo, env, "sed", "-n", region, PATH)
            for updated in [False, True] if i == 245 else [False]:
                loc = f"{PATH}:{n}-{n + 1}"
                lookup = json.loads(command(repo, env, CLI, "lookup", loc, "--json"))
                hit = next(v for s in lookup["sites"] for v in s["raises"] if v["id"] == uid)
                if updated:
                    command(
                        repo,
                        env,
                        CLI,
                        "update",
                        uid,
                        "--expect",
                        hit["token"],
                        "--reason",
                        new,
                        "--json",
                    )
                info = {}
                flags = hook(
                    repo,
                    env,
                    f"status-{i}-{int(updated)}",
                    f"sed -n {region} {PATH}",
                    answer,
                    new if updated else note,
                    detail=info,
                )
                plain = command(repo, env, CLI, "lookup", loc)
                channels = dict(info, explicit=plain)
                surfaces.append(
                    dict(
                        step=i,
                        confirmed=confirmed,
                        updated=updated,
                        automatic=info["read"].replace(uid, "<record>"),
                        startup_drift="drift" in info["opening"].lower(),
                        explicit_drift="drift" in plain.lower(),
                    )
                )
                out.append(
                    dict(
                        step=i,
                        rev=rec["rev"],
                        updated=updated,
                        rc=flags["rc"],
                        contains_old=[k for k, v in channels.items() if note in v],
                        contains_new=[k for k, v in channels.items() if new in v],
                        drift=[k for k, v in channels.items() if "drift" in v.lower()],
                        literal=flags["delivered"],
                        new_reason=new if updated else None,
                    )
                )
                if i in (38, 39, 245):
                    print(i, updated, [(k, v[:112]) for k, v in channels.items()])
    suffix = "confirmed" if confirmed else "proposed"
    lines(ROOT / f"paper/click-{suffix}-read.jsonl", surfaces)
    lines(ROOT / ("paper/click-confirmed.jsonl" if confirmed else "paper/click-upkeep.jsonl"), out)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("action", choices=["tests", "delivery", "confirmed"])
    p.add_argument("--venv", type=Path)
    p.add_argument("--mirror", default=ROOT / ".cache/public/click.git", type=Path)
    a = p.parse_args()
    with (ROOT / "paper/click-links.csv").open() as f:
        evidence = list(csv.DictReader(f))
    if a.action in ("delivery", "confirmed"):
        delivery(evidence, a.mirror.resolve(), confirmed=a.action == "confirmed")
    else:
        tests(evidence, a.mirror.resolve(), a.venv.resolve())
