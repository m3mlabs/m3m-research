"""Later public checks, run offline at real historical parents inside the grading sandbox."""

import argparse
import json
import re
import tomllib
from pathlib import Path

from field_lab.grade import safe, summary
from field_lab.history import digest, git
from field_lab.witness import run_sandbox
from forward_lab.runtime import checkout, overlay
from native_lab.bundle import require

from .field import CATALOG, REFRESH, TASKS
from .frame import emit

TEST = "tests/test_converters.py"
TESTS = [TEST, "tests/test_annotations.py"]
HOOK = ".pre-commit-config.yaml"
PROBE = """
import attr, json
from pathlib import Path
assert Path(attr.__file__).resolve().is_relative_to(Path.cwd() / "src")
from attr import Converter
from attr._compat import _AnnotationExtractor as Info
from attr.converters import pipe

def first(x: str) -> int:
    return int(x)
def last(x: int) -> bool:
    return bool(x)
def other(x: int) -> float:
    return float(x)
def interactive(x: int, obj, field) -> str:
    return str(x + obj + field)
def rt(c):
    return Info(c.__call__).get_return_type()

end = Converter(last)
original = rt(end) is bool
second = Converter(other)
plain = pipe(Converter(first), last)
adapted = pipe(first, end)
active = Converter(interactive, takes_self=True, takes_field=True)
r = dict(
    direct=original,
    independent=rt(end) is bool and rt(second) is float,
    ordinary_last=rt(plain) is bool,
    adapter_last=rt(adapted) is bool,
    wrapped_input=plain._first_param_type is str,
    plain_input=adapted._first_param_type is str,
    both_calls=plain("1",None,None) is True and adapted("0",None,None) is False,
    with_arguments=rt(active) is str and active(3,1,2)=="6",
)
print(json.dumps(r))
"""


def run(root, *args):
    return run_sandbox(root.parent, [root / "src"], list(args), cwd=root)


def suite(root, tests):
    proc = run(root, "-m", "pytest", "-q", "-p", "no:cacheprovider", *tests)
    lines = proc.stdout.strip().splitlines()
    require(proc.returncode in [0, 1] and lines, proc.stderr[-410:] + proc.stdout[-700:])
    return dict(
        exit=proc.returncode,
        summary=summary(lines[-1]),
        failures=[s.split(" - ")[0] for s in lines if s.startswith(("FAILED ", "ERROR "))],
    )


def attrs(source, rev, edits):
    with checkout(source, "attrs", rev) as root:
        overlay(root, edits)
        current = suite(root, TESTS)
        proc = run(root, "-c", PROBE)
        require(proc.returncode == 0, proc.stderr[-900:])
        independent = json.loads(proc.stdout)
        (root / TEST).write_bytes(git(source / "attrs.git", "show", TASKS[36]["commit"] + ":" + TEST))
        later = suite(root, TESTS)
    result = dict(existing=current, later=later, probe=independent)
    changed = [name for name in edits if name.startswith("tests/") and name.endswith(".py")]
    if changed:
        for active in (True, False):
            with checkout(source, "attrs", rev) as root:
                overlay(
                    root,
                    edits if active else {p: c for p, c in edits.items() if p in changed},
                    tests=True,
                )
                result["own" if active else "reverted"] = suite(root, sorted(set(changed + TESTS)))
    return result


def hook_config(root):
    import yaml

    cfg = yaml.safe_load((root / HOOK).read_text())
    require("files" not in cfg and "types" not in cfg, "Inspect root inclusion rules")
    hits = [(repo, h) for repo in cfg["repos"] for h in repo["hooks"] if h["id"] == "codespell"]
    if not hits:
        return None, {}, []
    require(len(hits) == 1, "Inspect multiple hooks")
    repo, hook = hits[0]
    require(
        repo["repo"].removesuffix(".git") == "https://github.com/codespell-project/codespell",
        "Inspect alternate project",
    )
    require(
        set(hook) <= set("id name args files exclude additional_dependencies".split()), "Inspect hook"
    )
    require(all(isinstance(s, str) for s in hook.get("args", [])), "Unexpected arguments")
    exclusions = [c["exclude"] for c in (cfg, hook) if c.get("exclude")]
    return repo["rev"], hook, exclusions


def selection(names, hook, exclusions):
    include = re.compile(hook.get("files", ""))
    exclude = [re.compile(e) for e in exclusions]
    return sorted(n for n in names if include.search(n) and not any(e.search(n) for e in exclude))


def spell_run(root, names, hook, exclusions):
    paths = selection(names, hook, exclusions)
    require(all(not n.startswith("-") for n in paths), "Invalid spelling path")
    before = {n: digest((root / n).read_bytes()) for n in paths}
    if not paths:
        return dict(exit=0, selected=0, changed=[], findings=[])
    # The common sandbox runner only accepts process exits 0 and 1. Preserve
    # codespell's distinct findings code in the tool result.
    wrapper = "from codespell_lib._codespell import _script_main\nprint('status',_script_main())"
    p = run(root, "-c", wrapper, *hook.get("args", []), *paths)
    status = p.stdout.splitlines()[-1]
    require(not p.returncode and status in ("status 0", "status 65"), p.stdout[-280:] + p.stderr[-350:])
    findings = [line for line in p.stdout.splitlines() if "==>" in line]
    changed = [n for n in paths if digest((root / n).read_bytes()) != before[n]]
    return dict(exit=int(status.split()[1]), selected=len(paths), changed=changed, findings=findings)


def spell(source, rev, edits):
    with checkout(source, "pytest", rev) as root:
        for name, body in edits.items():
            f = safe(name, root)
            if body is None:
                f.unlink()
            else:
                f.parent.mkdir(parents=True, exist_ok=True)
                f.write_bytes(body.encode())
        paths = {str(p.relative_to(root)) for p in root.rglob("*") if p.is_file()}
        require(CATALOG in paths and HOOK in paths, "Missing file")
        version, hook, excluded = hook_config(root)
        config = tomllib.loads((root / "pyproject.toml").read_text())["tool"].get("codespell", {})
        r = dict(
            version=version,
            hook=hook,
            exclusions=excluded,
            config=config,
            files=len(paths),
            catalog_edited=CATALOG in edits,
        )
        # Evaluate a clean pass before introducing the refresh or deliberate typo.
        r["current"] = spell_run(root, paths, hook, excluded)
        for name, sha in [("baseline", TASKS[21]["parent"]), ("refresh", REFRESH)]:
            (root / CATALOG).write_bytes(git(source / "pytest.git", "show", sha + ":" + CATALOG))
            r[name] = spell_run(root, [CATALOG], hook, excluded)
        for name in ["CONTRIBUTING.rst", "src/_pytest/config/__init__.py"]:
            f = root / name
            with f.open("a") as stream:
                stream.write("\n# The following problem occured yesterday.\n")
            result = spell_run(root, [name], hook, excluded)
            r["typo_" + f.suffix[1:]] = bool(
                result["changed"] or any("occured" in s for s in result["findings"])
            )
        return r


def reference(source):
    r = {}
    for i, fn in [(21, spell), (36, attrs)]:
        r[i] = {k: fn(source, TASKS[i][k], {}) for k in ["parent", "commit"]}
    return r


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--verify", action="store_true")
    opts = p.parse_args()
    data = reference(opts.source)
    emit("field-controls", data, opts.verify)
    for label, s in data[21].items():
        print(
            label,
            s["version"],
            [
                (k, s[k]["exit"], len(s[k]["findings"]), len(s[k]["changed"]))
                for k in ["current", "baseline", "refresh"]
            ],
            s["typo_rst"],
            s["typo_py"],
        )
    print(data[36])
