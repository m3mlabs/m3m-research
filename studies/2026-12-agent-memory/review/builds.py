"""Match native session launcher code to the inventory in each request.

The collector records paper_lab and native_lab Python source, the release schedule,
the m3m CLI, and two instruction files. It does not record external dependencies.
Limit the code comparison to those two packages and traverse ordinary imports.
"""

import argparse
import ast
import json
from collections import Counter, defaultdict
from pathlib import Path

if __package__:
    from .conduct import RECEIPTS, STORE, digest, load, read, save
    from .pack import BASE, imports
else:
    from conduct import RECEIPTS, STORE, digest, load, read, save
    from pack import BASE, imports

MAP = {
    "runs": ("contracts", "collect"),
    "handoff": ("handoff", "handoff"),
    "ha": ("additional", "handoff"),
    "field": ("field", "portfolio"),
    "joined": ("joined", "join"),
    "inline": ("inline", "inline"),
    "ownership": ("ownership", "ownership"),
    "continuity": ("continuity", "continuity"),
    "tickets": ("tickets", "ticket_run"),
    "merge": ("merge", "merge"),
    "unmarked": ("unmarked", "unmarked"),
}
ENTRIES = {panel: code for panel, code in MAP.values()}
ENTRIES["writers"] = "handoff"
TABLE = STORE / "native-builds.csv"


def identifier(items):
    return digest(json.dumps(items, sort_keys=True, separators=(",", ":")).encode())


def path_hash(p):
    return digest(p.read_bytes())


def historical_helper(actual):
    # The earlier collector hard-coded 50s for a link operation. An unrelated
    # historical sweep later needed to supply a larger value. Keep both exact files.
    key = "paper_lab/endpoint.py"
    original = BASE / "review/earlier_endpoint.py"
    assert path_hash(original) == "5d562a2bdf1a2d127c95292083daa1ac3c79ea758dcc3cc728d5167cb910d2ed"
    assert actual[key] == "2a7c2257f3c0355c50d45b146ee054586d8690733f6a86c087f8c700409e9c24"
    # Check the exported code for a single keyword-only argument and show
    # that default substitution recovers the exact old syntax tree.
    tree = ast.parse((BASE / key).read_bytes())
    (fn,) = [
        node for node in tree.body if isinstance(node, ast.FunctionDef) and node.name == "attempt"
    ]
    assert [arg.arg for arg in fn.args.kwonlyargs] == ["timeout"]
    (default,) = fn.args.kw_defaults
    assert isinstance(default, ast.Constant) and default.value == 50
    fn.args.kwonlyargs = []
    fn.args.kw_defaults = []
    (arg,) = [
        node for node in ast.walk(fn) if isinstance(node, ast.keyword) and node.arg == "timeout"
    ]
    assert isinstance(arg.value, ast.Name) and arg.value.id == "timeout"
    arg.value = default
    assert ast.dump(tree) == ast.dump(ast.parse(original.read_bytes()))
    for name in actual:
        if not name.endswith(".py") or name == key:
            continue
        parsed = ast.parse((BASE / name).read_bytes())
        if not any(
            isinstance(node, ast.ImportFrom)
            and node.module == "endpoint"
            and any(a.name == "attempt" for a in node.names)
            for node in ast.walk(parsed)
        ):
            continue
        for node in ast.walk(parsed):
            if (
                isinstance(node, ast.Call)
                and isinstance(node.func, ast.Name)
                and node.func.id == "attempt"
            ):
                assert len(node.args) == 5 and not node.keywords
    actual[key] = path_hash(original)


def metadata(req, meta, signed):
    """Only the Opus tap retains a client header. A request is not confirmation."""
    trace = req.with_name("trace.jsonl")
    assert path_hash(trace) == signed["trace.jsonl"]
    if meta["model"] == "astra":
        assert meta["client"] == "gpt-6-astra"
        return dict(
            requested=meta["client"], reported="", version="", instruments="", permission=""
        )
    with trace.open(encoding="utf-8") as stream:
        first = json.loads(next(stream))
    assert meta["model"] == "opus" and first["kind"] == "init"
    return dict(
        requested=meta.get("client", ""),
        reported=first["model"],
        version=first["claude_code_version"],
        instruments=" ".join(sorted(first["tools"])),
        permission=first["permissionMode"],
    )


def traced(prog):
    # A collector can share a package with secondary analyses under development.
    # Include imports in conditionals and in functions that may never execute.
    stack = [BASE / "paper_lab" / (prog + ".py")]
    seen = set()
    while stack:
        file = stack.pop()
        if file in seen:
            continue
        seen.add(file)
        for child in imports(file):
            if child.relative_to(BASE).parts[0] in ("paper_lab", "native_lab"):
                stack.append(child)
    actual = {p.relative_to(BASE).as_posix(): path_hash(p) for p in seen}
    if prog in {"portfolio", "ownership", "continuity", "ticket_run"}:
        historical_helper(actual)
    anchors = load(STORE / "stimulus.json")["control_sha256"]
    actual["plugin/m3m"] = anchors["plugin/m3m"]
    actual["plugin/SKILL.md"] = path_hash(BASE / "templates/skill.txt")
    actual["plugin/context.md"] = path_hash(BASE / "templates/context.txt")
    actual["paper/schedule.json"] = path_hash(STORE / "schedule.json")
    assert all(v == anchors[k] for k, v in actual.items() if k in anchors)
    return actual


def collect(root):
    expected = {mod: traced(mod) for mod in set(ENTRIES.values())}
    for sub, (name, code) in MAP.items():
        needed = expected[code]
        for seal in sorted((root / sub).glob("*/*/try*/complete.json")):
            req = seal.with_name("request.json")
            signed = load(seal)["hashes"]
            assert path_hash(req) == signed["request.json"]
            meta = load(req)
            which = req.parent.parent.name
            pane = "writers" if name == "handoff" and which in ("capture", "upkeep") else name
            assert meta["id"] == req.parent.parent.parent.name
            captured = meta["build"]
            projected = {key: captured[key] for key in needed}
            assert projected == needed, (
                seal,
                sorted(k for k in needed if projected[k] != needed[k]),
            )
            yield dict(
                panel=pane,
                id=meta["id"],
                arm=which,
                model=meta["model"],
                session=signed["session.json"],
                request=signed["request.json"],
                trace=signed["trace.jsonl"],
                **metadata(req, meta, signed),
                full=identifier(captured),
                entries=len(captured),
                module=code,
                matches=len(needed),
                subset=identifier(projected),
                cli=captured["plugin/m3m"],
            )


def validate(audit, complete):
    expected = {mod: traced(mod) for mod in set(ENTRIES.values())}
    counts = Counter()
    sessions = set()
    harnesses = defaultdict(set)
    for r in audit:
        mod, panel = r["module"], r["panel"]
        assert ENTRIES[panel] == mod
        subset = expected[mod]
        assert r["subset"] == identifier(subset)
        assert int(r["matches"]) == len(subset) <= int(r["entries"])
        assert r["cli"] == subset["plugin/m3m"]
        assert len(r["trace"]) == 64
        fields = ("reported", "version", "instruments", "permission")
        if r["model"] == "astra":
            assert r["requested"] == "gpt-6-astra" and all(not r[f] for f in fields)
        else:
            assert r["model"] == "opus" and r["reported"] == "claude-opus-5-5"
            assert r["requested"] in ("", r["reported"])
            assert all(r[f] for f in fields)
            harnesses[panel, r["id"]].add(tuple(r[f] for f in fields))
        counts[panel] += 1
        sessions.add((panel, r["id"], r["arm"], r["model"], r["session"]))
    assert len(sessions) == len(audit)
    for name in sorted(counts):
        jobs = [v for (p, _), v in harnesses.items() if p == name]
        if jobs:
            print(
                name,
                "Opus assignments",
                len(jobs),
                "sessions per client version",
                dict(Counter(r["version"] for r in audit if r["panel"] == name and r["version"])),
                "mixed headers",
                sum(len(v) > 1 for v in jobs),
            )
    if complete:
        receipts = [
            (r["panel"], r["id"], r["arm"], r["model"], r["session_sha256"])
            for r in read(RECEIPTS)
            if r["panel"] in ENTRIES and r["state"] == "sealed"
        ]
        assert len(receipts) == len(audit) and sessions == set(receipts)
    for panel, n in counts.items():
        full = {r["full"] for r in audit if r["panel"] == panel}
        subset = {r["subset"] for r in audit if r["panel"] == panel}
        assert len(subset) == 1
        print(panel, n, "calls,", len(full), "full inventories, one matching launcher inventory")
    print(len(audit), "native requests")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private", type=Path)
    parser.add_argument("--partial", action="store_true")
    a = parser.parse_args()
    if a.private:
        audit = list(collect(a.private))
        validate(audit, not a.partial)
        if not a.partial:
            save(TABLE, audit)
    else:
        validate(read(TABLE), True)


if __name__ == "__main__":
    main()
