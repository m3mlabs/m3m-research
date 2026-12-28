"""Auditable reader packets. Never run any proposal as part of archive verification."""

import argparse
import difflib
import json
from pathlib import Path
from random import Random

from field_lab.archive import PRIVATE
from field_lab.history import digest, git
from native_lab.bundle import encode, read, require, write
from native_lab.clients import MODELS
from native_lab.evidence import scrub

from .archive import OUT, load, redact, reduced
from .continuation import reduce_attempt
from .mapping import read as matches
from .read import blocks, index, origins, prompt, source_row, target, tasks

BUNDLE = "forward-readers.zip"
CLIENTS = ("sol", "sonnet")
COLLECTOR = "9447c75"
RECONNECT = "Reconnecting... 1/5 (Selected model is at capacity. Please try a different model.)"


def before(repo, rev, name):
    if not git(repo, "ls-tree", "-z", rev, "--", name):
        return None
    return git(repo, "show", f"{rev}:{name}").decode().replace("\r\n", "\n")


def lines(text):
    return [] if text is None else text.splitlines(True)


def change(old, new):
    left, right = lines(old), lines(new)
    segments = difflib.SequenceMatcher(None, left, right, autojunk=False).get_opcodes()
    edits = [[a, b, "".join(right[c:d])] for op, a, b, c, d in segments if op != "equal"]
    return dict(initial=digest(encode(old)), final=digest(encode(new)), delete=new is None, edits=edits)


def restore(old, edits):
    require(edits["initial"] == digest(encode(old)), "Incorrect preimage")
    body = lines(old)
    end = len(body)
    for a, b, added in reversed(edits["edits"]):
        require(0 <= a <= b <= end, "Invalid hunk")
        body[a:b] = lines(added)
        end = a
    if edits["delete"]:
        require(not body, "Incomplete deletion")
    new = None if edits["delete"] else "".join(body)
    require(edits["final"] == digest(encode(new)), "Incorrect postimage")
    return new


def patch(old, new):
    return "".join(difflib.unified_diff(lines(old), lines(new), fromfile="before", tofile="after", n=3))


def pack_changes(repo, rev, edits):
    changes, delta = {}, {}
    for path, new in sorted(edits.items()):
        old = before(repo, rev, path)
        changes[path] = change(old, new)
        delta[path] = patch(old, new)
        require(restore(old, changes[path]) == new, "Submission lost content")
    return dict(changes=changes, delta=delta)


def materialize(source, row):
    repo = source / (row["snapshot"]["project"] + ".git")
    rev = row["snapshot"]["head"]
    contents = {}
    for name, edit in row["changes"].items():
        old = before(repo, rev, name)
        new = restore(old, edit)
        require(redact(patch(old, new)) == row["delta"][name], "Changed display diff")
        contents[name] = new
    return contents


def version(trace):
    builds = {r["claude_code_version"] for r in trace if r["kind"] == "init"}
    require(len(builds) <= 1, "Mixed versions in one run")
    return next(iter(builds), None)


def mask(r):
    return digest(encode([r[k] for k in ("case", "model", "arm", "repeat", "answer", "changes")]))[:12]


def export(path, source):
    r = json.loads((path / "result.json").read_text())
    attempt = json.loads((path / "client.json").read_text())
    from .reader_followup import reviewed

    reducer = reviewed if r.get("first_reply_after") else reduce_attempt
    s = reducer(dict(attempt, model=r["model"], requested=r["requested"]))
    require(all(r[k] == v for k, v in scrub(s).items()), "Trace mismatch")
    if s["warnings"]:
        trace = attempt["trace"]
        require(
            trace[2].get("message") == RECONNECT
            and all("hook-trust" in x.get("message", "") for x in trace[:2])
            and trace[3]["kind"] == "agent_message",
            "Recheck retry order",
        )
    r["reported_build"] = version(attempt["trace"])
    repo = source / (r["snapshot"]["project"] + ".git")
    proposal = pack_changes(repo, r["snapshot"]["head"], r.pop("changes"))
    r.update(proposal)
    row = reduced(r)
    require(row["changes"] == proposal["changes"], "Redaction in submitted content")
    row["id"] = mask(row)
    return row


def verify_row(r, assigned, mapping, calendar, repeats=(0, 1)):
    i, arm, model, repeat = r["case"], r["arm"], r["model"], r["repeat"]
    require(model in CLIENTS and repeat in repeats and r["id"] == mask(r), "Bad reader")
    origin = source_row(mapping, i, arm)
    t = assigned[i]
    m = calendar[i]
    require(t["commit"] == m["later"] and t["parent"] == m["firstParent"], "Mismatched calendar")
    require(t["control"] == (m["relation"] == "control"), "Control classification changed")
    require(t["kind"] == "code" or not r["changes"], "Static submission contains edits")
    require(
        r["snapshot"]["head"] == t["parent"] and r["snapshot"]["commit"] == origin["snapshot"]["commit"],
        "Wrong checkout",
    )
    require(r["initial"] == origin["initial" if arm == "omit" else "after"], "Wrong memory")
    require(
        r["requested"] == MODELS[model] and r["prompt"] == prompt(t, model), "Prompt or model changed"
    )
    require(r["input"] >= r["cache_read"] + r["cache_write"] >= 0 and r["output"] > 0, "Usage mismatch")
    # One pre-response capacity retry inside the same native conversation.
    # conversation() also checks for the same requested model and exactly
    # one successful turn. Keep the warning visible in the archived record.
    allowed = [RECONNECT] if (i, arm, model, repeat) == (3, "asked", "sol", 0) else []
    require(
        (not r["warnings"] or r["warnings"] == allowed) and not r["overage"] and r["answer"],
        "Check warnings",
    )
    require(set(r["changes"]) == set(r["delta"]), "Transcript disagreement")
    for path in r["changes"]:
        require(not Path(path).is_absolute() and ".." not in Path(path).parts, "Unsafe name")
    fp = r["fingerprint"]
    for key in ("context", "engine", "skill"):
        require(fp[key] == mapping[i, "asked"]["fingerprint"][key], "Tool version drift")
    if model == "sonnet":
        require(fp["client"] == r["reported_build"] + " (Claude Code)", "Client version drift")


def verify(rows, writers, work, calendar, repeats, history=False, collector=COLLECTOR):
    assigned = index(work)
    require(set(assigned) == {i for i, m in calendar.items() if m["task"]}, "Missing tasks")
    order = []
    for k in (0, 1):
        for model in CLIENTS:
            ls = blocks(work, writers, model, k)
            order.extend(
                (k, model, n, i, arm)
                for n, (i, arm) in enumerate(ls, 1)
                if k == 0 or i in repeats.get(model, [])
            )
    require(len({r["id"] for r in rows}) == len(rows), "Duplicate id")
    require(not PRIVATE.search(encode(rows).decode()), "Local identifier")
    mapping = origins(writers)
    known = {}
    for r, item in zip(rows, order, strict=True):
        require(
            tuple(r[k] for k in ("repeat", "model", "order", "case", "arm")) == item,
            "Wrong assignment or ordering",
        )
        verify_row(r, assigned, mapping, calendar)
        if history:
            from .setup import ROOT

            for name, value in r["fingerprint"].items():
                if name.endswith((".py", ".json", ".md")):
                    if name not in known:
                        known[name] = digest(git(ROOT, "show", collector + ":" + name))
                    require(known[name] == value, "Collector code mismatch")
    return rows


def load_readers(out=OUT, history=False):
    data = read(out / BUNDLE)
    return verify(data["rows"], load(out), tasks(out), matches(out), data["repeats"], history)


LATER = "forward-later-readers.zip"


def extra(out):
    from .extension import tasks as later_tasks

    work = later_tasks(out)
    screen = matches(out)
    calendar = {}
    for t in work:
        i = t["case"]
        require(
            not screen[i]["related"] and 180 * 86400 < t["elapsed"] <= 210 * 86400, "Not an extension"
        )
        calendar[i] = dict(task=i, later=t["commit"], firstParent=t["parent"], relation="later")
    return work, calendar


def load_later(out=OUT, history=False):
    data = read(out / LATER)
    work, calendar = extra(out)
    return verify(data["rows"], load(out), work, calendar, data["repeats"], history, "d564d33")


def packet(rows, work):
    order = {r["case"]: r for r in work}
    out = []
    for r in rows:
        item = order[r["case"]]
        evidence = {"answer": r["answer"]} if item["kind"] == "static" else {"delta": r["delta"]}
        out.append(dict(id=r["id"], case=r["case"], criteria=item["criteria"], **evidence))
    Random(775126).shuffle(out)
    return out


def available(raw, source, writers, work, repeat):
    for model in CLIENTS:
        for i, arm in blocks(work, writers, model, repeat):
            where = target(raw, model, repeat, i, arm)
            if (where / "result.json").is_file():
                yield export(where, source)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--raw", type=Path, required=True)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--results", type=Path, default=OUT)
    p.add_argument("--packet", type=Path)
    p.add_argument("--repeats", type=Path)
    p.add_argument("--later", action="store_true")
    a = p.parse_args()
    out = a.results
    writers = load(out)
    if a.later:
        work, calendar = extra(out)
        bundle, loader = LATER, load_later
        a.raw = a.raw / "extension"
    else:
        work, calendar = tasks(out), matches(out)
        bundle, loader = BUNDLE, load_readers
    repeats = {} if a.repeats is None else json.loads(a.repeats.read_text())
    rows = [
        r for k in range(1 + int(bool(repeats))) for r in available(a.raw, a.source, writers, work, k)
    ]
    if a.packet:
        a.packet.write_text(json.dumps(packet(rows, work), indent=2, ensure_ascii=False) + "\n")
    else:
        verify(rows, writers, work, calendar, repeats)
        write(out / bundle, dict(repeats=repeats, rows=rows))
        require(loader(out) == rows, "Round trip failed")
    print(len(rows), "physical reader records")


if __name__ == "__main__":
    main()
