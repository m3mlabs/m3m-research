"""Reconstruct every distinct solver submission, including the complete files."""

import argparse
import re
from pathlib import Path

from field_lab.history import git
from native_lab.evidence import hook_event

from .collect import write
from .effects import DEST, data, lines_of
from .field_probes import SOURCE, obtain
from .handoff import previous
from .local import packets
from .packets import tag
from .real import population, runtime
from .represent import historical_files
from .residual import inputs, normalized, one
from .score import get, integrity, lines
from .selector_evidence import ALL
from .stopped import ID, MODULE
from .survival import check_env
from .ticket_evidence import EDIT
from .ticket_prepare import REQUEST, THREAD
from .ticket_sites import fetch


def patterns(text):
    # A line break before the closing parenthesis in the cited unified diff
    # inserts a second + gutter marker. Decoding whitespace alone misses it.
    spaced = re.sub(r"[\x60\s]", "", re.sub(r"(?m)^\+\s*(?=\))", "", text))
    return dict(
        filename="numbers.py" in text,
        first="S(0)==S.falseisFalse" in spaced,
        second="S(0)==FalseisTrue" in spaced,
        python="(True,False)" in spaced,
        sympy="(S.true,S.false)" in spaced,
        python_words="TrueorFalse" in spaced,
    )


def exposure(root, item, row):
    arm = row["arm"]
    path = previous(root / "tickets" / ID / arm)
    record = integrity(path)
    assert record["hashes"]["session.json"] == row["session"]
    result = get(path / "session.json")
    tools = [
        (turn["t"], b["name"], b["input"])
        for turn in result["trace"]
        if turn["kind"] == "response"
        for b in turn["visible"]
        if b["type"] == "tool_use"
    ]
    mark = min(t for t, tool, _ in tools if tool in EDIT)
    returns = []
    later = []
    # Exploratory. On seeing the SymPy pair in an ordinary return, locate
    # that pattern and the nearby class check in the opening solver.
    precedent = "sympy/solvers/solvers.py"
    prior = git(item["mirror"], "show", item["meta"]["base"] + ":" + precedent)
    code = prior.decode().splitlines()
    assert code[264].strip() == "if f.rhs in (S.true, S.false):"
    assert code[274].strip() == "if isinstance(f, BooleanAtom):"
    assert code[275].strip() == "return bool(f)"
    for h in sorted(result["hooks"], key=lambda v: v["t"]):
        if h["event"] not in ("SessionStart", "PostToolUse", "PostToolUseFailure"):
            continue
        item_event = hook_event(dict(h, tool_name=h.get("tool_name", "SessionStart")))
        if h["t"] < mark and precedent in item_event["action"]:
            body = item_event["result"]
            later.append(
                dict(
                    step=len(returns),
                    tool=item_event["tool"],
                    file=precedent,
                    sought="checksol" in item_event["action"],
                    lines=[pos for pos in (265, 275, 276) if code[pos - 1].strip() in body],
                    digest=tag(body),
                )
            )
        checks = {}
        for name in ("action", "result", "hook"):
            values = patterns(item_event[name] or "")
            checks[name] = [key for key, value in values.items() if value]
        returns.append(
            dict(
                tool=item_event["tool"],
                early=h["t"] < mark,
                truncated=item_event["truncated"],
                failed=h["event"] == "PostToolUseFailure",
                **checks,
            )
        )
    directs = []
    for t, name, action in tools:
        if name == "Read" and action["file_path"].split("/")[-1] == "numbers.py":
            directs.append(
                dict(early=t < mark, offset=action.get("offset"), limit=action.get("limit"))
            )
    source = git(item["mirror"], "show", item["meta"]["base"] + ":sympy/core/numbers.py").decode()
    comment = "\n".join(source.splitlines()[1865:1867])
    assert patterns(comment)["first"] and patterns(comment)["second"]
    ready = root / "tickets-ready" / ID / "repo"
    info = next(r for r in lines_of("tickets") if r["id"] == ID)
    material = {
        "issue": (ready / REQUEST).read_bytes().decode(),
        "discussion": (ready / THREAD).read_bytes().decode(),
        "note": get(root / "real" / "triage" / (ID + ".author.json"))["note"],
    }
    assert all(tag(v) == info[k] for k, v in material.items())
    return later, dict(
        arm=arm,
        session=row["session"],
        direct=directs,
        returns=returns,
        comment=tag(comment),
        text={k: patterns(v) for k, v in material.items()},
    )


def build(parent, item):
    bodies, _ = inputs(parent, item)
    packet = packets(parent / "real")[0][ID]
    observed = {"opening": bodies["opening"], "integrated": historical_files(item)[2][MODULE]}
    assert normalized(observed["integrated"]) == normalized(bodies["python_keep"])
    notes = []
    followup = []
    SOURCE["replication"] = "replication"
    for panel in ALL:
        for r in data(panel + "-repairs"):
            if r["id"] != ID:
                continue
            if panel == "ticket":
                later, initial = exposure(parent, item, r)
                notes.append(initial)
                followup.append(dict(arm=r["arm"], places=later))
            sig = r["patch"]
            if not sig:
                continue
            parts = (
                fetch(parent, item, r)
                if panel == "ticket"
                else obtain(r, panel, parent, packet, item)
            )
            assert set(parts) == {MODULE}
            body = parts[MODULE]
            assert observed.setdefault(sig, body) == body
    assert len(notes) == 3
    originals = next(v for v in lines_of("test-evidence") if v["id"] == ID)
    assert sorted(observed.keys() - {"opening", "integrated"}) == sorted(
        {e["patch"] for e in originals["submissions"]}
    )
    syntax = {normalized(body): name for name, body in bodies.items()}
    assert len(syntax) == 5
    print("Edits", len(observed) - 2, "directs", [x["direct"] for x in notes], flush=True)
    return observed, notes, syntax, followup


def run(parent, inspect):
    item = population()[ID]
    observed, notes, syntax, followup = build(parent, item)
    if inspect:
        print(notes[0]["text"])
        return
    check_env(parent)
    lines(DEST / "solver-returns.jsonl", notes)
    lines(DEST / "solver-precedent.jsonl", followup)
    inputs_used = runtime(item, parent)
    home = parent / "residual"
    rows = []
    for rep, seq in enumerate((sorted(observed), sorted(observed, reverse=True))):
        for key in seq:
            body = observed[key]
            code = normalized(body)
            values = dict(
                key=key, rep=rep, body=tag(body), syntax=tag(code), match=syntax.get(code)
            )
            path = home / f"submission-{key}-{rep}.json"
            if not path.exists():
                result = one(inputs_used, item, body, "small")
                write(path, dict(**values, output=result))
            r = get(path)
            assert all(r[k] == v for k, v in values.items())
            rows.append(r)
            print(rep, key[:12], values["match"], flush=True)
    lines(DEST / "solver-edits.jsonl", rows)


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--root", required=True, type=Path)
    a.add_argument("--inspect", action="store_true")
    if not __debug__:
        raise RuntimeError("Integrity checks required")
    args = a.parse_args()
    run(args.root.resolve(), args.inspect)
