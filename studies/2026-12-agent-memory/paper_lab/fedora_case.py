"""Recognize a limited set of syntax trees. No evaluation, builds or historical imports."""

import ast
import re

from field_lab.history import git
from replay_lab.sources import RAW, repositories
from review.fedora import BRANCH, CHANGES, NAMES, PROJECT, START, P, request, sha, source

from .score import lines

DIRECT = "dnf.endswith('dnf5') and (not (state.config.distribution == Distribution.fedora and fedora_release_at_least(release, '38')))"
GUARDS = (
    "dnf.endswith('dnf5')",
    "dnf_executable(state).endswith('dnf5')",
    "dnf_executable(context).endswith('dnf5')",
    "cls.executable(context.config).endswith('dnf5')",
    "cls.executable(context.config) == 'dnf5'",
)
SETTING = "optional_metadata_types=filelists"


def sole(items):
    (x,) = items
    return x


def file(repo, rev, index):
    raw = git(repo, "cat-file", "blob", rev + ":" + NAMES[index])
    assert len(raw) < 4194304 and b"\0" not in raw
    text = raw.decode("utf-8")
    tree = ast.parse(text)
    nodes = list(ast.walk(tree))
    parent = {child: n for n in nodes for child in ast.iter_child_nodes(n)}
    return text, nodes, parent


def comparison(nodes, expr, mark):
    at_least = expr in ("direct", "minimum")
    func = "fedora_release_at_least" if at_least else "fedora_release_at_most"
    fn = sole(n for n in nodes if isinstance(n, ast.FunctionDef) and n.name == func)
    assert [a.arg for a in fn.args.args] == ["release", "threshold"]
    a, b, c = fn.body
    for name, part, test in [("release", a, at_least), ("threshold", b, not at_least)]:
        assert isinstance(part, ast.If) and ast.unparse(part.test) in (
            f"{name} == 'rawhide'",
            f"{name} in ('rawhide', 'eln')",
        )
        assert ast.unparse(sole(part.body)) == "return " + str(test) and not part.orelse
    op = ">=" if at_least else "<="
    assert ast.unparse(c) == f"return int(release) {op} int(threshold)"
    mark("comparison", c)


def direct_release(nodes, fn, mark):
    parser = sole(
        n for n in nodes if isinstance(n, ast.FunctionDef) and n.name == "parse_fedora_release"
    )
    guard, last = parser.body
    assert ast.unparse(guard.test) == "release.startswith('rawhide-')" and not guard.orelse
    assert ast.unparse(last) == "return release"
    key = sole(
        n
        for n in fn.body
        if isinstance(n, ast.If)
        and n.body
        and ast.unparse(n.body[0]) == "release = parse_fedora_release(state.config.release)"
    )
    assert ast.unparse(key.test) == "state.config.distribution == Distribution.fedora"
    assert ast.unparse(sole(key.orelse)) == "release = state.config.release"
    mark("release", key)
    mark("parser", last)


def rule(active):
    caller = 0 if 0 in active else 1
    callee = 2 if 2 in active else caller
    doc, src, cp = active[caller]
    text, nodes, parent = active[callee]
    cites = {}

    def mark(name, node, k=caller):
        raw = active[k][0].splitlines()
        line = node if isinstance(node, int) else node.lineno
        assert 0 < line <= len(raw)
        cites[name] = [k, line, sha(raw[line - 1])]

    literal = sole(
        n
        for n in nodes
        if isinstance(n, ast.Constant) and isinstance(n.value, str) and SETTING in n.value
    )
    target = parent[parent[parent[literal]]]
    assert isinstance(target, ast.If) and not target.orelse
    write = ast.unparse(sole(target.body))
    test = ast.unparse(target.test)
    direct = test == DIRECT
    if not direct:
        assert test in {s + " and filelists" for s in GUARDS}
    if callee == caller:
        assert write == "cmdline += ['--setopt=optional_metadata_types=filelists']"
        fn = parent[target]
        assert fn.name == "invoke_dnf"
        entry = "invoke_dnf"
    else:
        assert write in ["f.write(" + repr(q + SETTING + "\n") + ")" for q in ("", "[main]\n")]
        context = parent[target]
        gate = parent[context]
        assert isinstance(context, ast.With) and isinstance(gate, ast.If)
        assert ast.unparse(gate.test) == "not config.exists()" and context in gate.body
        mark("new_config", gate, callee)
        fn = parent[gate]
        assert fn.name in ("setup_dnf", "setup")
        entry = "Dnf.setup" if fn.name == "setup" else "setup_dnf"
        if fn.name == "setup":
            assert parent[fn].name == "Dnf"
        include = sole(
            n
            for n in src
            if isinstance(n, ast.ImportFrom)
            and n.module == "mkosi.installer.dnf"
            and any(a.name == entry.split(".")[0] and not a.asname for a in n.names)
        )
        mark("import", include)
    mark("guard", target, callee)
    mark("write", literal, callee)
    bug = sole(j for j, s in enumerate(text.splitlines(), 1) if "2180842" in s)
    assert 0 < target.lineno - bug <= 3
    mark("bug", bug, callee)
    call = sole(
        n
        for n in src
        if isinstance(n, ast.Call)
        and ast.unparse(n.func) == entry
        and (entry != "invoke_dnf" or ast.unparse(n.args[1]) == "'install'")
    )
    assert isinstance(cp[call], ast.Expr)
    driver = cp[cp[call]]
    assert driver.name in ("setup", "install_packages")
    assert cp[driver].name in ("Installer", "FedoraInstaller")
    mark("caller", call)
    keys = {v.arg: v for v in call.keywords}
    assert None not in keys and not any(isinstance(v, ast.Starred) for v in call.args)
    default = None
    if direct:
        assert "filelists" not in keys
        expr = "direct"
        direct_release(src, fn, mark)
    else:
        args = [a.arg for a in fn.args.args]
        ix = args.index("filelists")
        assert len(call.args) + int(entry == "Dnf.setup") <= ix
        default_arg = fn.args.defaults[ix - len(args)]
        assert isinstance(default_arg, ast.Constant) and default_arg.value is True
        default = True
        mark("default", default_arg, callee)
        arg = keys.get("filelists")
        if not arg:
            expr = "omitted"
        else:
            mark("argument", arg)
            value = ast.unparse(arg.value)
            if value in ("True", "False"):
                expr = "explicit_" + value.lower()
            elif value == "fedora_release_at_least(state.config.release, '38')":
                expr = "minimum"
            else:
                assert value in (
                    "fedora_release_at_most(state.config.release, '37')",
                    "fedora_release_at_most(context.config.release, '37')",
                )
                expr = "maximum"
    if expr in ("direct", "minimum", "maximum"):
        comparison(src, expr, mark)
    for j, s in enumerate(doc.splitlines(), 1):
        if "filelists=True" in s and "TODO" in s:
            mark("todo", j)
    return dict(
        entry=entry,
        driver=driver.name,
        expr=expr,
        default=default,
        observations=[int(request(expr, default, x)) for x in (37, 38, 39)],
        cites=cites,
        guard=sha(test),
        forms=[sha(s) for s in [ast.unparse(call), write]],
    )


def trace(repo, events, positions):
    active = {}
    result = []
    for i, plan in positions.items():
        if i < START:
            continue
        rev = events[i][0]
        for k in plan["changed"] if active else plan["indices"]:
            if k in plan["indices"]:
                active[k] = file(repo, rev, k)
            else:
                del active[k]
        assert sorted(active) == plan["indices"]
        files = [[k, len(v[0].splitlines()), sha(v[0])] for k, v in sorted(active.items())]
        try:
            result.append(dict(pos=i, rev=rev, files=files, **rule(active)))
        except Exception:
            print("Unrecognized version", i)
            raise
    return result


def message(repo, rev):
    return git(repo, "show", "-s", "--format=%B", "--no-notes", rev).decode()


def branch(repo, events, index):
    rev, prev = events[index][0], events[index - 1][0]
    ids = git(repo, "rev-list", rev, "^" + prev).decode().splitlines()
    author = BRANCH.get(index, rev)
    assert author in ids
    ancestor = git(repo, "rev-parse", author + "^1").decode().strip()
    diff = git(
        repo,
        "diff",
        "--no-renames",
        "-U0",
        "--no-ext-diff",
        "--no-textconv",
        "--no-color",
        ancestor,
        author,
        "--",
        *NAMES,
    ).decode()
    assert diff and "fedora.py" in diff
    changed = [
        [i, s[0], sha(s)]
        for i, s in enumerate(diff.splitlines(), 1)
        if s.startswith(("+", "-"))
        and not s.startswith(("---", "+++"))
        and re.search(r"filelists|release_at|setup_dnf|Dnf\.setup|optional_metadata_types", s)
    ]
    assert changed
    return dict(
        pos=index,
        rev=rev,
        contribution=author,
        before=ancestor,
        commits=len(ids),
        main=sha(message(repo, rev)),
        detail=sha(message(repo, author)),
        diff=sha(diff),
        lines=changed,
    )


def locate(repo, row, prior, key):
    k, i, digest = row["cites"][key]
    line = git(repo, "cat-file", "blob", prior + ":" + NAMES[k]).decode().splitlines()[i - 1]
    assert sha(line) == digest
    pair = {}
    for route, args in [("normal", []), ("first", ["--first-parent"])]:
        record = git(
            repo,
            "--literal-pathspecs",
            "blame",
            "--no-textconv",
            "--line-porcelain",
            *args,
            "-L",
            f"{i},{i}",
            prior,
            "--",
            NAMES[k],
        ).decode()
        owner = record.split()[0]
        assert record.splitlines()[-1] == "\t" + line
        pair[route] = owner
    return dict(role=key, path=k, line=i, hash=digest, **pair)


def rank(repo, events, positions, history, index):
    prev = events[index - 1][0]
    row = next(r for r in reversed(history) if r["pos"] < index)

    def query(*args):
        return (
            git(
                repo,
                "log",
                "--no-ext-diff",
                "--no-textconv",
                "--no-notes",
                "--no-renames",
                "--format=%H",
                *args,
            )
            .decode()
            .splitlines()
        )

    first = query("--first-parent", "--regexp-ignore-case", "--grep=filelists", prev)
    all_messages = query("--regexp-ignore-case", "--grep=filelists", prev)
    changes = query("--first-parent", "-Gfilelists", prev, "--", *NAMES)
    paths = [events[i][0] for i in sorted(positions, reverse=True) if i < index]
    locations = [
        locate(repo, row, prev, key)
        for key in ("caller", "argument", "todo", "comparison", "guard", "write", "bug", "default")
        if key in row["cites"]
    ]
    return dict(
        pos=index,
        prev=prev,
        at=row["pos"],
        first=first,
        all_messages=all_messages,
        changes=changes,
        paths=paths,
        locations=locations,
    )


def check_default(repo, events):
    # Two negative controls on in-memory syntax trees, leaving Git objects untouched.
    active = {k: file(repo, events[1724][0], k) for k in (0, 2)}
    result = rule(active)
    assert result["expr"] == "omitted" and result["observations"] == [1, 1, 1]
    fn = sole(n for n in active[2][1] if isinstance(n, ast.FunctionDef) and n.name == "setup_dnf")
    keyword = fn.args.defaults[-1]
    assert keyword.value is True
    keyword.value = False
    try:
        rule(active)
    except AssertionError:
        pass
    else:
        raise AssertionError("A new default requires a new reading")
    keyword.value = True
    call = sole(
        n for n in active[0][1] if isinstance(n, ast.Call) and ast.unparse(n.func) == "setup_dnf"
    )
    explicit = ast.keyword(arg="filelists", value=ast.Constant(False))
    call.keywords.append(ast.copy_location(explicit, call))
    assert rule(active)["observations"] == [0, 0, 0]


def run():
    repo = {n: r for n, r, _ in repositories(RAW)}[PROJECT]
    events, positions = source()
    check_default(repo, events)
    history = trace(repo, events, positions)
    contributions = [branch(repo, events, i) for i in (START, *CHANGES)]
    ranks = [rank(repo, events, positions, history, i) for i in CHANGES]
    lines(P / "fedora-versions.jsonl", history)
    lines(P / "fedora-branches.jsonl", contributions)
    lines(P / "fedora-search.jsonl", ranks)
    print("Versions", len(history), "contributions", len(contributions), "queries", len(ranks))


if __name__ == "__main__":
    run()
