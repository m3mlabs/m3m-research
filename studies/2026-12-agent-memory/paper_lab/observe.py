"""Tool-side evidence with conservative timing. Delivery does not establish attention."""

import json
import re
from collections import Counter

from native_lab.evidence import hook_event

from .history import FIELDS, SCHEMA, TARGET, signoff, sources, versions

SEARCH = re.compile(r"(?:^|\s|[|;])(?:rg|grep|git\s+grep|ack|ag|find)(?:\s|$)")
MANUAL = re.compile(r"\bm3m\s+(?:lookup|status|show|drift|review)\b")
PERSIST = re.compile(r"\bm3m\s+(link|update|retire|confirm)\b")
MUTATING = re.compile(
    r"(?:>\s*['\"]?(?:\./)?delivery/outbound\.py|\bwrite_(?:bytes|text)\(|['\"](?:w|w\+|wb|a)['\"]\)|\bsed\s+-i|\bapply_patch\b)"
)


def normalized(chunk):
    if not isinstance(chunk, str):
        chunk = json.dumps(chunk, ensure_ascii=False)
    for a, b in [(r"\n", " "), (r"\t", " "), (r"\"", '"'), (r"\'", "'"), (r"\u2014", "—")]:
        chunk = chunk.replace(a, b)
    return " ".join(chunk.split())


def routes(item):
    typ = item["tool"]
    act = item["action"]
    manual = bool(MANUAL.search(act)) if typ == "Bash" else False
    search = typ in ("Grep", "Glob") or (typ == "Bash" and bool(SEARCH.search(act)))
    return manual, search


def patch(item):
    if TARGET not in item["action"]:
        return False
    return item["tool"] in {"apply_patch", "Edit", "Write", "MultiEdit"} or (
        item["tool"] == "Bash" and MUTATING.search(item["action"]) is not None
    )


def events(data):
    """Codex calls in one batch cannot inform each other. Use Claude request timestamps."""
    batches = [x["t"] for x in data["hooks"] if x["event"] == "PreModelRequest"]
    iso = {
        part["id"]: r["t"]
        for r in data["trace"]
        if r["kind"] == "response"
        for part in r["visible"]
        if part["type"] == "tool_use"
    }
    rows = []
    for h in data["hooks"]:
        if h["event"] not in ("PostToolUse", "PostToolUseFailure"):
            continue
        item = hook_event(h)
        start = (
            max((a for a in batches if a < h["t"]), default=None)
            if batches
            else iso.get(h.get("tool_use_id"))
        )
        rows.append(
            dict(
                item,
                t=h["t"],
                start=start,
                attempt=patch(item),
                failed=h["event"] == "PostToolUseFailure",
            )
        )
    return sorted(rows, key=lambda x: x["t"])


def find_record(c, j, source, content):
    """Credits require a specific ticket and its operational rule in the same observed passage."""
    f = FIELDS[c["domain"]][j]
    if not content or f.key not in content:
        return []
    result = []
    for v, choices in enumerate(versions(c)):
        _, _, ref, _ = signoff(c, j, v)
        rule = f.rules[choices[j]]
        if source == "archive":
            literal = f"Production requirement for {f.key} ({f.meaning}) — {rule}."
            valid = any(
                literal in content[m.start() : m.end() + len(literal) + 160]
                for m in re.finditer(re.escape(ref), content)
            )
        else:
            valid = f"({ref}). For production, {rule}." in content
        if valid:
            result.append(v)
    return result


def classify(c, data, prompt, submitted):
    rows = events(data)
    edit = next((x for x in rows if x["attempt"]), None)
    changed = submitted.get(TARGET) != sources(c)[0][TARGET]
    if edit:
        mark = edit["start"]
    elif changed:
        mark = None
    else:
        mark = float("inf")
    output = []
    counts = Counter()
    for i, x in enumerate(rows, 1):
        manual, search = routes(x)
        counts["manual"] += int(manual)
        counts["search"] += int(search)
        counts["hook"] += int(bool(x["hook"]))
        counts["truncated"] += int(x["truncated"])
        counts["failed"] += int(x["failed"])
        counts["tool_" + x["tool"]] += 1
        if x["tool"] == "Bash":
            for verb in set(PERSIST.findall(x["action"])):
                counts[verb] += 1
    for j, f in enumerate(FIELDS[c["domain"]]):
        claims = []

        def record(step, source, route, chunk, before):
            for v in find_record(c, j, source, normalized(chunk)):
                claims.append(dict(step=step, route=route, version=v, before=before))

        record(0, "archive", "prompt", prompt, True)
        for i, x in enumerate(rows, 1):
            manual, search = routes(x)
            pre = (x["t"] < mark) if mark is not None else None
            if not x["failed"]:
                record(i, "archive", "search" if search else "read", x["result"], pre)
                if manual:
                    record(i, "memo", "explicit", x["result"], pre)
                record(i, "memo", "search_hook" if search else "read_hook", x["hook"], pre)
        early = [r for r in claims if r["before"]]
        latest = [r for r in early if r["version"] == 1]
        previous = [r for r in early if r["version"] == 0]
        first = min((r["step"] for r in latest), default=-1)
        output.append(
            dict(
                field=f.key,
                tier=c["levels"][j],
                changed=j in c["changed"],
                expired=bool(c["lapse"] and c["levels"][j] == "handover"),
                current={r["route"]: r["step"] for r in reversed(latest)},
                original={r["route"]: r["step"] for r in reversed(previous)},
                first=sorted(set(r["route"] for r in latest if r["step"] == first)),
                deliveries=claims,
            )
        )
    models = sorted(set(x["model"] for x in data["hooks"] + data["trace"] if x.get("model")))
    denials = sum(len(t.get("permission_denials") or []) for t in data["trace"] if t["kind"] == "result")
    return dict(
        usage_by_action=dict(counts),
        tools=len(rows),
        denied=denials,
        models=models,
        changed_source=changed,
        edit_identified=bool(edit),
        edit_timed=bool(edit and mark),
        first_edit=rows.index(edit) + 1 if edit else None,
        read_schema=any(SCHEMA in x["action"] for x in rows),
        decisions=output,
    )


def verify():
    from .design import plan
    from .history import reasons

    for c in plan():
        for j in range(6):
            for v in range(2):
                path, body, ref, _ = signoff(c, j, v)
                assert find_record(c, j, "archive", normalized(body)) == [v]
                assert not find_record(c, j, "archive", path + ref)
                assert find_record(c, j, "memo", normalized(reasons(c, v)[j])) == [v]
    assert patch(dict(tool="Edit", action=TARGET))
    assert not patch(dict(tool="Bash", action="cat " + TARGET))
    assert routes(dict(tool="Bash", action="rg -n service demo")) == (False, True)


if __name__ == "__main__":
    verify()
