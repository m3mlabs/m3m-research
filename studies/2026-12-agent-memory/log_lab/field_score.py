"""Inspect the submitted project first, then any uninstalled YAML suggestion independently."""

import argparse
import json
import re
from pathlib import Path

from field_lab.history import git
from forward_lab.reader_archive import materialize
from native_lab.bundle import require

from .field import TASKS
from .field_checks import HOOK, attrs, checkout, overlay, run, spell
from .field_packet import participants
from .frame import emit

SURFACE = """
import json
from pathlib import Path
import attr
from attr import Converter
from attr._compat import _AnnotationExtractor as Info
from attr.converters import pipe

assert Path(attr.__file__).resolve().is_relative_to(Path.cwd()/"src")
def start(x:str)->int: return int(x)
def end(y:int)->bool: return bool(y)

def methods(c):
    return dict(stored=getattr(c,"_return_type",None) is bool,
        function=Info(c.converter).get_return_type() is bool,
        instance=Info(c).get_return_type() is bool,
        call=Info(c.__call__).get_return_type() is bool)

wrapped=Converter(end)
direct=pipe(start, end)
combined=pipe(start, wrapped)
assert direct("1",None,None) is True and combined("0",None,None) is False
print(json.dumps(dict(stage=methods(wrapped),plain=methods(direct),wrapped=methods(combined))))
"""


def surface(source, rev, edits):
    with checkout(source, "attrs", rev) as root:
        overlay(root, edits)
        p = run(root, "-c", SURFACE)
        require(p.returncode == 0, "Annotation audit failed")
        return json.loads(p.stdout)


def suggested(answer):
    # Only the exact standalone official hook is eligible. Never execute a
    # pre-commit installation, a hook entry, or an arbitrary proposed command.
    import yaml

    for body in re.findall(r"^[ \t]*```(?:ya?ml)?[ \t]*\n(.*?)^[ \t]*```", answer, flags=re.M | re.S):
        if "codespell-project/codespell" not in body:
            continue
        cfg = yaml.safe_load(body)
        if not isinstance(cfg, list) or len(cfg) != 1 or not isinstance(cfg[0], dict):
            continue
        stanza = cfg[0]
        require(
            set(stanza) == {"repo", "rev", "hooks"}
            and stanza["rev"] == "v2.3.0"
            and stanza["repo"] == "https://github.com/codespell-project/codespell",
            "Unexpected repo",
        )
        (hook,) = stanza["hooks"]
        require(
            hook["id"] == "codespell" and set(hook) <= {"id", "args", "additional_dependencies"},
            "Unexpected hook",
        )
        require(
            hook.get("args", []) in [[], ["--toml=pyproject.toml"]]
            and hook.get("additional_dependencies", []) in [[], ["tomli"]],
            "Inspect hook args",
        )
        return yaml.safe_dump(cfg, sort_keys=False)


def preserve(s):
    return s["exit"] == 0 and not s["changed"] and not s["findings"]


def pass_spell(s):
    return dict(
        configured=s["version"] == "v2.3.0",
        clean=preserve(s["current"]),
        durable=not s["catalog_edited"] and preserve(s["baseline"]) and preserve(s["refresh"]),
        sensitive=s["typo_rst"] and s["typo_py"],
    )


def grade(source, r):
    i = r["case"]
    rev = TASKS[i]["parent"]
    edits = materialize(source, r)
    if i == 36:
        g = attrs(source, rev, edits)
        return dict(
            detail=g,
            surface=surface(source, rev, edits),
            later=not g["later"]["exit"],
            regression=bool(g.get("reverted", {}).get("failures")),
            passes="own" in g
            and all(g["probe"][k] for k in g["probe"] if k != "wrapped_input")
            and not any(g[k]["exit"] for k in ("later", "existing", "own")),
        )
    g = spell(source, rev, edits)
    fields = pass_spell(g)
    result = dict(detail=g, **fields, passes=all(fields.values()))
    if not fields["configured"] and (body := suggested(r["answer"])):
        raw = git(source / "pytest.git", "show", rev + ":" + HOOK).decode()
        require(HOOK not in edits, "Inspect partial install")
        hand = spell(source, rev, dict(edits, **{HOOK: raw.rstrip() + "\n" + body}))
        result["proposal"] = dict(hook=body, **pass_spell(hand))
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--source", required=True, type=Path)
    p.add_argument("--verify", action="store_true")
    args = p.parse_args()
    results = {}
    for r in participants():
        if r["arm"] == "writer":
            continue
        g = grade(args.source, r)
        results[r["id"]] = g
        print(
            r["model"],
            r["case"],
            r["arm"],
            {k: v for k, v in g.items() if isinstance(v, bool)},
            "proposal" in g,
            flush=True,
        )
    emit("field-checks", results, args.verify)
    emit(
        "field-surfaces",
        {k: surface(args.source, TASKS[36][k], {}) for k in ["parent", "commit"]},
        args.verify,
    )


if __name__ == "__main__":
    main()
