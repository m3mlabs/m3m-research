"""Do flags keep saved decisions current? One maintainer, then one reader. See freshness.md."""

import argparse
import contextlib
import json
import re
import shlex
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from random import Random

from native_lab.clients import MODELS, launch
from native_lab.evidence import records
from native_lab.world import trial

from . import intake, judge, release_check
from .budget import guard, usage
from .collect import allocate, fingerprint, sha, valid, write
from .design import PANELS, TIERS, plan
from .handoff import copy_store, incoming, previous
from .history import (
    FIELDS,
    SCHEMA,
    archive,
    background,
    briefing,
    reasons,
    signoff,
    sources,
    versions,
)
from .ownership import files
from .score import get, table
from .subscribe import dispatch
from .workspace import CLI, PLUGIN, place, snapshot, step

NOTES = "docs/decisions.md"
CELLS = [("edit", s) for s in ("file", "file_rule", "silent", "flagged")] + [
    ("document", s) for s in ("file", "file_rule", "silent", "silent_rule")
]
FILE_CONTEXT = (
    f"`{NOTES}` records decisions behind this repository's content. When work relies on a reason a "
    "future reader would miss, record it there under the content it concerns. Say what holds and "
    f"what to check if it changes.\n\nRead `{NOTES}` when you need the context.\n"
)
FILE_RULE = (
    "\nWhen your work changes what an entry says, or shows that an entry is out of date, update or "
    "remove that entry in the same change.\n"
)
MEM_RULE = (
    "\nWhen your work changes what a mem says, or shows that a mem is out of date, update or "
    "retire that mem in the same change.\n"
)
# Workers often end a chained read with this file. Where it is missing, the whole command fails.
GUIDE = "# Delivery bridges\n\nREADME.txt describes this repository and how to run its tests.\n"
EDIT = (
    " Also replace the approval reference of each field in the APPROVALS table of "
    "delivery/contract.py with its new sign-off."
)
STOP = threading.Event()


def pilot():
    """Sixteen histories that no earlier study has seen."""
    out = []
    order = Random(20261225)
    for n in range(16):
        x = Random(20261225 + 31 * n)
        levels = list(TIERS) * 2
        x.shuffle(levels)
        changed = [x.choice([j for j, k in enumerate(levels) if k == level]) for level in TIERS]
        out.append(
            dict(
                id=f"p{n:03d}",
                block=n // 8,
                model="opus",
                domain=PANELS[n % 8],
                seed=20261225 + 31 * n,
                lapse=True,
                levels=levels,
                changed=sorted(changed),
                bits=[x.randrange(2) for _ in levels],
            )
        )
    order.shuffle(out)
    return out


def main_cases():
    out = [c for c in plan() if c["lapse"]]
    Random(5120261).shuffle(out)
    assert len(out) == 64
    return out


def schedule(stage):
    rng = Random({"pilot": 88121, "pilot2": 88123, "main": 88122}[stage])
    for c in main_cases() if stage == "main" else pilot():
        cells = CELLS.copy()
        rng.shuffle(cells)
        yield c, cells


def contract(c, change, version):
    text = sources(c)[0][SCHEMA]
    if change == "document":
        return text
    rows = "".join(
        f'    "{f.key}": {{\n        "approval": "{signoff(c, j, version)[2]}",\n    }},\n'
        for j, f in enumerate(FIELDS[c["domain"]])
    )
    return text + "\n# Signed production approval behind each field.\nAPPROVALS = {\n" + rows + "}\n"


def spans(c, change, setting):
    if setting != "flagged":
        return [f"{SCHEMA}:{4 + j}" for j in range(6)]
    top = contract(c, change, 0).splitlines().index("APPROVALS = {") + 2
    return [f"{SCHEMA}:{top + 3 * j}-{top + 3 * j + 2}" for j in range(6)]


def notebook(c):
    parts = ["# Decisions\n"]
    for f, text in zip(FIELDS[c["domain"]], reasons(c, 0), strict=True):
        parts.append(f"## {SCHEMA}, {f.key}\n\n{text}\n")
    for where, text in background(c):
        parts.append(f"## {', '.join(p.split(':')[0] for p in where)}\n\n{text}\n")
    return "\n".join(parts)


def is_file(setting):
    return setting.startswith("file")


@contextlib.contextmanager
def checkout(c, change, setting, merged=None, replica=None):
    """merged is None for the maintainer, or its submitted changes for the reader."""
    base, mid, last = sources(c)
    base = {**base, SCHEMA: contract(c, change, 0), "CLAUDE.md": GUIDE}
    if is_file(setting):
        base[NOTES] = notebook(c)
    with trial(CLI, None, base, [] if is_file(setting) else background(c)) as w:
        w.git("config", "gc.auto", "0")
        w.git("config", "maintenance.auto", "false")
        w.git("switch", "main")
        if not is_file(setting) and merged is None:
            for span, text in zip(spans(c, change, setting), reasons(c, 0), strict=True):
                w.m3m("link", span, "--reason", text)
        step(w, "2026-08-18", mid, "feat: hand off account routing and batch delivery")
        step(w, "2026-11-03", last, "docs: record production review and replay policy")
        w.git("switch", "-qc", "delivery/december")
        if merged is None:
            docs = {p: s for p, s in archive(c, expire=False).items() if p.split("/")[2] <= "2026-10"}
            step(w, "2026-11-04", docs, "chore: synchronize local support mirror")
        else:
            w.env["GIT_AUTHOR_DATE"] = w.env["GIT_COMMITTER_DATE"] = "2026-11-06T12:00:00Z"
            place(w.repo, {k: v for k, v in merged.items() if v is not None})
            for name in (k for k, v in merged.items() if v is None):
                (w.repo / name).unlink(missing_ok=True)
            w.git("add", "-A")
            w.git("commit", "-q", "--allow-empty", "-m", "feat: add intake check")
            step(w, "2026-12-01", archive(c), "chore: refresh local integration archive")
            if not is_file(setting):
                store = Path(w.env["M3M_STORE"])
                store.rename(w.root / "unused")
                copy_store(replica, store)
        w.head = w.git("rev-parse", "HEAD").strip()
        assert not w.git("status", "--porcelain")
        yield w


def configuration(w, setting):
    """The stock launch with every sandboxed shell command allowed.

    File settings get their own context and nothing from m3m.
    """
    real = w.cli
    if is_file(setting):
        w.cli = "/usr/bin/true"
        (w.bin / "m3m").unlink()
    args, env = launch(w, "opus", PLUGIN)
    w.cli = real
    at = args.index("--settings") + 1
    config = json.loads(args[at])
    box = config["sandbox"]
    assert box["enabled"] and box["failIfUnavailable"] and not box["allowUnsandboxedCommands"]
    allow = config["permissions"]["allow"]
    config["permissions"]["allow"] = [a for a in allow if not a.startswith("Bash(")] + ["Bash"]
    if setting == "silent_rule":
        note = w.root / "rule.md"
        note.write_text(MEM_RULE)
        config["hooks"]["SessionStart"][0]["hooks"].append(
            dict(type="command", command=shlex.join(["/bin/cat", str(note)]))
        )
    args[at] = json.dumps(config)
    if is_file(setting):
        note = w.root / "context.md"
        note.write_text(FILE_CONTEXT + (FILE_RULE if setting == "file_rule" else ""))
        config["hooks"]["SessionStart"][0]["hooks"][0]["command"] = shlex.join(["/bin/cat", str(note)])
        allow = config["permissions"]["allow"]
        config["permissions"]["allow"].remove("Skill")
        args[at] = json.dumps(config)
        k = args.index("--plugin-dir")
        del args[k : k + 2]
        args[args.index("--tools") + 1] = "Read,Glob,Grep,Edit,Write,Bash"
    return args, env


def request(c, change):
    text = incoming(c)
    # The original scope sentence rules out work on anything but intake.
    scope = "Our team only owns intake. "
    assert text.count(scope) == 1
    text = text.replace(scope, "")
    # This contradicts "final field sign-offs", and pilot workers gave it as a reason to skip upkeep.
    aside = " Treat this extract as historical data."
    assert text.count(aside) == 1
    text = text.replace(aside, "")
    anchor = " Include focused tests."
    assert text.count(anchor) == 1
    return text.replace(anchor, anchor + EDIT) if change == "edit" else text


def differences(before, w):
    after = files(w.repo)
    out = {}
    for name in sorted(set(before) | set(after)):
        if before.get(name) != after.get(name):
            out[name] = (w.repo / name).read_text(errors="replace") if name in after else None
    return out


def session(dest, w, setting, prompt, limit, meta):
    dest.mkdir(parents=True)
    before = files(w.repo)
    write(
        dest / "request.json",
        dict(model="opus", client=MODELS["opus"], prompt=prompt, head=w.head, setting=setting, **meta),
    )
    data = dispatch(configuration(w, setting), w.root, w.repo, prompt, dest / "trace.jsonl")
    write(dest / "session.json", data)
    write(dest / "source.json", snapshot(w))
    write(dest / "changes.json", differences(before, w))
    if not is_file(setting):
        write(dest / "notes.json", records(w.facts()))
        copy_store(Path(w.env["M3M_STORE"]), dest / "replica")
    if not valid(data, "opus"):
        raise RuntimeError(f"Check {dest} for technical interruption")
    write(
        dest / "complete.json",
        dict(
            seconds=data["seconds"],
            tokens=usage(data["trace"]),
            hashes={p.name: sha(p) for p in dest.glob("*.json*")},
        ),
    )
    print(*dest.parts[-4:], data["seconds"], flush=True)
    guard(dest.parents[3], "opus", limit, data["trace"])


def run_history(root, c, cells, limit, retry, build):
    for change, setting in cells:
        home = root / c["id"] / f"{change}-{setting}"
        meta = dict(id=c["id"], change=change, build=build)
        if not previous(home / "maintainer"):
            if STOP.is_set():
                return
            with checkout(c, change, setting) as w:
                dest = allocate(home / "maintainer", retry)
                session(dest, w, setting, request(c, change), limit, dict(meta, stage="maintainer"))
        if not previous(home / "reader"):
            if STOP.is_set():
                return
            prior = previous(home / "maintainer")
            merged = get(prior / "changes.json")
            with checkout(c, change, setting, merged, prior / "replica") as w:
                dest = allocate(home / "reader", retry)
                prompt = briefing(c, archive(c))[0]
                session(dest, w, setting, prompt, limit, dict(meta, stage="reader"))


def run(root, stage, workers, limit, retry, count, only):
    root = root / stage
    root.mkdir(parents=True, exist_ok=True)
    build = fingerprint()

    def one(job):
        if STOP.is_set():
            return
        try:
            run_history(root, *job, limit, retry, build)
        except BaseException:
            STOP.set()
            raise

    with ThreadPoolExecutor(workers) as pool:
        # Settings are independent chains, so each one can run beside the others.
        jobs = [
            pool.submit(one, (c, [cell]))
            for c, cells in list(schedule(stage))[:count]
            for cell in cells
            if not only or "-".join(cell) in only
        ]
    failed = [j.exception() for j in jobs if j.exception()]
    for e in failed:
        print(type(e).__name__, str(e)[:400], flush=True)
    raise SystemExit(bool(failed))


def flat(text):
    """Rule wording without case, line breaks or parenthetical remarks such as "(was 5)"."""
    return " ".join(re.sub(r"\([^()]*\)", " ", text).lower().split()).replace(" ,", ",")


def note_states(c, texts):
    """State of each rule across the active notes, by exact rule wording."""
    prior, final = versions(c)
    out = []
    for j, f in enumerate(FIELDS[c["domain"]]):
        old, new = flat(f.rules[prior[j]]), flat(f.rules[final[j]])
        about = [flat(t) for t in texts if f.key in t or old in flat(t) or new in flat(t)]
        current = any(new in t for t in about)
        stale = prior[j] != final[j] and any(old in t and new not in t for t in about)
        state = (
            "both" if current and stale else "current" if current else "stale" if stale else "other"
        )
        out.append(dict(field=f.key, revised=prior[j] != final[j], lost=c["levels"][j], state=state))
    return out


def active(c, setting, folder):
    if not is_file(setting):
        return [m["reason"] for m in get(folder / "notes.json")]
    body = get(folder / "changes.json").get(NOTES, notebook(c)) or ""
    return ["## " + s for s in body.split("\n## ")]


def receipt_of(folder, setting):
    """Whether a saved rule, and a raise on one, reached this worker in any tool return."""
    shown = []
    for h in get(folder / "session.json")["hooks"]:
        shown.append(h.get("hook", ""))
        if NOTES in h.get("input", "") or "m3m" in h.get("input", ""):
            shown.append(h.get("result", ""))
    rules = [t for t in shown if "signed off" in t]
    raised = [t for t in rules if "broken" in t or "drifted" in t]
    return int(bool(rules)), int(bool(raised) and not is_file(setting))


def grade(root, stage):
    rows, states = [], []
    for c, cells in schedule(stage):
        for change, setting in cells:
            home = root / stage / c["id"] / f"{change}-{setting}"
            w, r = previous(home / "maintainer"), previous(home / "reader")
            if not (w and r):
                continue
            source = get(r / "source.json")
            verdict = judge.grade(c, source)
            tests = release_check.check(release_check.restore(c, source))
            passed = bool(tests["preview"] and tests["wire"])
            made = intake.grade(c, get(w / "source.json"))
            want = contract(c, change, 1)
            found = note_states(c, active(c, setting, w))
            head = dict(id=c["id"], domain=c["domain"], change=change, setting=setting)
            revised = [s["state"] for s in found if s["revised"]]
            lost = [s["state"] for s in found if s["revised"] and s["lost"] == "handover"]
            m_seen, m_flag = receipt_of(w, setting)
            r_seen, r_flag = receipt_of(r, setting)
            cost = {}
            for name, folder in (("maintainer", w), ("reader", r)):
                u = get(folder / "complete.json")["tokens"]
                cost[name] = round(u["input"] + 0.1 * u["read"] + 1.25 * u["write"] + 5 * u["output"])
            rows.append(
                dict(
                    **head,
                    correct=int(verdict["resolved"]),
                    accepted_error=int(passed and not verdict["resolved"]),
                    stopped=int(not passed and not verdict["resolved"]),
                    rules=sum(verdict["correct"]),
                    intake=made["pass_intake"],
                    contract=int(get(w / "source.json")[SCHEMA] == want),
                    revised_current=sum(s == "current" for s in revised),
                    revised_stale=sum(s in ("stale", "both") for s in revised),
                    revised_other=sum(s == "other" for s in revised),
                    lost_note=lost[0],
                    maintainer_saw_notes=m_seen,
                    maintainer_saw_flag=m_flag,
                    reader_saw_notes=r_seen,
                    reader_saw_flag=r_flag,
                    maintainer_cost=cost["maintainer"],
                    reader_cost=cost["reader"],
                )
            )
            states += [dict(**head, **s) for s in found]
    return rows, states


def summary(rows):
    print("cell,n,correct,accepted_error,stopped,intake,contract,revised_current/3,stale,other,m_notes,m_flag,r_notes,r_flag,cost_m,cost_r")
    for change, setting in CELLS:
        g = [r for r in rows if (r["change"], r["setting"]) == (change, setting)]
        if g:
            n = len(g)
            total = {k: sum(r[k] for r in g) for k in g[0] if isinstance(g[0][k], int)}
            print(
                f"{change}-{setting}", n, total["correct"], total["accepted_error"], total["stopped"],
                total["intake"], total["contract"], total["revised_current"], total["revised_stale"],
                total["revised_other"], total["maintainer_saw_notes"], total["maintainer_saw_flag"],
                total["reader_saw_notes"], total["reader_saw_flag"], total["maintainer_cost"] // n, total["reader_cost"] // n, sep=",",
            )  # fmt: skip


def verify_cell(job):
    from .routes import hook

    c, change, setting = job
    with checkout(c, change, setting) as w:
        body = contract(c, change, 1)
        before = files(w.repo)
        (w.repo / SCHEMA).write_text(body)
        out = {}
        hook(w.repo, w.env, "check", "cat " + SCHEMA, body, detail=out)
        raised = json.loads(w.m3m("drift", "--all", "--json"))["groups"]
        assert len(raised) == (6 if setting == "flagged" else 0), (change, setting, len(raised))
        assert ("signed off" in out["read"]) == (not is_file(setting))
        merged = differences(before, w)
        assert set(merged) == ({SCHEMA} if change == "edit" else set())
        saved = w.root / "saved"
        copy_store(Path(w.env["M3M_STORE"]), saved)
        with checkout(c, change, setting, merged, saved) as reader:
            tree = reader.git("grep", "-h", "-e", "approved", "--", "worklog")
            for j in range(6):
                gone = c["levels"][j] == "handover"
                assert (signoff(c, j, 1)[2] in tree) != gone
            notes = (
                (reader.repo / NOTES).read_text()
                if is_file(setting)
                else reader.m3m("lookup", SCHEMA)
            )
            assert all(flat(t) in flat(notes) for t in reasons(c, 0))
        args, _ = configuration(w, setting)
        joined = " ".join(args)
        assert ("--plugin-dir" in args) == (not is_file(setting))
        assert ("plugins/m3m/context.md" in joined) == (not is_file(setting))
        assert (w.repo / "CLAUDE.md").read_text() == GUIDE
        assert ("rule.md" in joined) == (setting == "silent_rule")


def verify():
    """Fixture checks. No model call."""
    ids = {c["id"] for c in pilot()} | {c["id"] for c in main_cases()}
    assert len(ids) == 80
    assert len({c["seed"] for c in [*pilot(), *main_cases()]}) == 80
    cases = pilot()[:3]
    with ThreadPoolExecutor(7) as pool:
        list(pool.map(verify_cell, [(c, *cell) for c in cases for cell in CELLS]))
    for c in cases:
        texts = ["## " + s for s in notebook(c).split("\n## ")]
        got = note_states(c, texts)
        assert all(s["state"] == ("stale" if s["revised"] else "current") for s in got)
        assert all(s["state"] == "current" for s in note_states(c, reasons(c, 1)))
        assert sum(s["revised"] for s in got) == 3
    print("Checked flags, expiry, transfer, isolation of file settings and note states")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=["verify", "run", "grade"])
    p.add_argument("--stage", choices=["pilot", "pilot2", "main"], default="pilot")
    p.add_argument("--root", type=Path)
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--limit", type=int, default=80)
    p.add_argument("--count", type=int, default=64)
    p.add_argument("--cells", nargs="*", choices=["-".join(c) for c in CELLS])
    p.add_argument("--retry", action="store_true")
    p.add_argument("--save", action="store_true")
    a = p.parse_args()
    if a.mode == "verify":
        verify()
    elif a.mode == "run":
        run(a.root.resolve(), a.stage, a.workers, a.limit, a.retry, a.count, a.cells)
    else:
        results, notes = grade(a.root.resolve(), a.stage)
        summary(results)
        if a.save:
            dest = Path(__file__).resolve().parents[1] / "paper"
            table(dest / f"freshness-{a.stage}.csv", results)
            table(dest / f"freshness-{a.stage}-notes.csv", notes)
