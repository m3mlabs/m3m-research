"""Link delivery paths and scored notes to a whole assignment without inferring attention."""

import csv
import io
import re
from collections import Counter, defaultdict

from field_lab.assess import GIT, QUERY, SEARCH, WRITE, normalize
from native_lab.bundle import require

from .archive import code
from .setup import diff

LEVELS = ("full", "partial", "miss")
DIMS = ("truth", "information", "grounding", "recheck", "fit")
LABELS = ("id", *DIMS, "basis")


def csv_text(rows):
    f = io.StringIO()
    writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return f.getvalue()


def labels(path, rows, returns):
    with path.open(newline="") as f:
        reader = csv.DictReader(f)
        require(tuple(reader.fieldnames) == LABELS, "Unexpected judgment schema")
        records = list(reader)
    evidence = {
        code(r, m): r["case"]
        for r in rows
        if r["arm"] != "checked"
        for m in diff(r["initial"], r["after"])
    }
    out = {}
    for e in records:
        key = e["id"]
        require(key in evidence and key not in out and e["basis"], "Missing or duplicate grade")
        for name in DIMS:
            options = ("untested",) if name == "fit" and evidence[key] not in returns else LEVELS
            require(e[name] in options, f"Invalid {name} for {key}")
        out[key] = e
    require(set(out) == set(evidence), "Unjudged notes")
    return out


def tools(row):
    for pos, t in enumerate(row["tools"], 1):
        action = t["action"]
        shell = action if t["tool"] == "Bash" else ""
        yield dict(
            position=pos,
            batch=t["batch"],
            name=t["tool"],
            search=t["tool"] == "Grep" or bool(SEARCH.search(shell)),
            history=bool(GIT.search(shell)),
            query=bool(QUERY.search(shell)),
            write=bool(WRITE.search(shell)),
            skill=t["tool"] == "Skill" or "SKILL.md" in action,
            hook=bool(t["hook"]),
            truncated=t["truncated"],
            error=bool(t["error"]),
        )


def tool_counts(row):
    actions = list(tools(row))
    return dict(
        tools=len(actions),
        denials=len(row["denials"]),
        **{
            name: sum(e[name] for e in actions)
            for name in ("search", "history", "query", "write", "skill", "hook", "truncated", "error")
        },
    )


def writer_summary(row, ratings=None):
    identity = {k: row[k] for k in ("case", "arm", "model", "order")}
    new = diff(row["initial"], row["after"])
    removed = diff(row["after"], row["initial"])
    statements = [code(row, n) for n in new]
    events = Counter(e["kind"] for e in row["events"])
    stats = dict(
        **identity,
        project=row["snapshot"]["project"],
        production=row["snapshot"]["production"],
        **tool_counts(row),
        actions=sum(events.values()),
        linked=events["link"],
        retired=events["retire"],
        updates=events["update"],
        confirmations=events["confirm"],
        outgoing=len(removed),
        statements=len(new),
        selections=sum(len(m["spans"]) for m in new),
        paths=len({s["path"] for m in new for s in m["spans"]}),
        input=row["input"],
        cache_read=row["cache_read"],
        output=row["output"],
        labels=" ".join(statements),
    )
    if ratings is not None:
        for key in DIMS:
            stats[key] = sum(ratings[x][key] == "full" for x in statements)
    return stats


def contrasts(stats, key="statements"):
    split = defaultdict(dict)
    for r in stats:
        require(r["arm"] not in split[r["case"]], "Duplicate case and arm")
        split[r["case"]][r["arm"]] = r
    count = Counter()
    for pair in split.values():
        require(set(pair) == {"usual", "asked"}, "Unpaired writers")
        require(pair["usual"]["model"] == pair["asked"]["model"], "Client changed")
        usual, asked = (pair[a][key] > 0 for a in ("usual", "asked"))
        count[
            {(0, 0): "neither", (1, 1): "both", (1, 0): "usual_only", (0, 1): "asked_only"}[usual, asked]
        ] += 1
    return dict(
        cases=len(split),
        usual=count["both"] + count["usual_only"],
        asked=count["both"] + count["asked_only"],
        **{k: count[k] for k in ("both", "neither", "usual_only", "asked_only")},
    )


def first_source(row, paths):
    """Match only submitted production paths. Later verify unusual shell edits manually."""
    for n, t in enumerate(row["tools"], 1):
        if t["error"]:
            continue
        name, text = t["tool"], t["action"]
        if not any(path in text for path in paths):
            continue
        if name in ("Edit", "Write", "apply_patch", "MultiEdit") or (
            name == "Bash"
            and re.search(
                r"write_(?:text|bytes)\(|>\s*(?:\./)?src/|sed\s+-i|['\"]w['\"]|apply_patch", text
            )
        ):
            return n
    return None


def returns_for(row, note, edit=None):
    """Use only the native channels, never the model's own echo or the later store dump."""
    reason = normalize(note["reason"])
    require(bool(reason), "Empty target")
    seen_open = any(reason in normalize(s) for s in row["opening"])
    via_hook, via_query = [], []
    search = False
    fragments = []
    for e, t in zip(tools(row), row["tools"], strict=True):
        pos = e["position"]
        automatic = normalize(t["hook"])
        explicit = normalize(t["result"]) if e["query"] else ""
        if reason in automatic:
            via_hook.append(pos)
            if e["search"] and len(via_hook) == 1:
                search = True
        if reason in explicit:
            via_query.append(pos)
        if len(reason) > 64 and any(reason[:64] in s and reason not in s for s in (automatic, explicit)):
            fragments.append(pos)
    seen = via_hook + via_query + ([0] if seen_open else [])
    first = min(seen, default=None)

    def batch(k):
        return row["tools"][k - 1]["batch"] if k else None

    if seen_open:
        path = "opening"
    elif via_query and via_hook:
        h, q = via_hook[0], via_query[0]
        if h == q or (batch(h) and batch(h) == batch(q)):
            path = "together"
        else:
            path = "hook first" if h < q else "explicit first"
    else:
        path = "hook only" if via_hook else ("explicit only" if via_query else "unobserved")
    if first is None:
        timing = "unobserved"
    elif not edit:
        timing = "no edit"
    elif batch(first) and batch(first) == batch(edit):
        timing = "same batch"
    else:
        timing = "before" if first < edit else "at edit or later"
    return dict(
        id=note["id"],
        hook=via_hook,
        explicit=via_query,
        opening=seen_open,
        first=first,
        via=path,
        on_search=search,
        edit=edit,
        timing=timing,
        fragments=fragments,
    )
