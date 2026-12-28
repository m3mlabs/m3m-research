"""Record writer decisions without printing them, before any search of later work."""

import json
import sqlite3
from pathlib import Path

from field_lab.history import digest
from field_lab.run import save
from native_lab.bundle import VERSIONS, encode, require
from native_lab.evidence import records

from .reference import CHOICES
from .setup import ROOT, canonical, diff, request, sample, schedule, store_digest, workspace
from .write import base, common, folder


def selection(s):
    start, end = s["start"], s["end"]
    if not start or not end or s["resolution"] != "resolved":
        raise ValueError("Unresolved selection")
    return s["path"] + ":" + str(start) + (f"-{end}" if start != end else "")


def log(store):
    # Read the released local engine's event log only on copies produced by these trials.
    # The status view alone omits retired and independently confirmed items.
    path = store / "log/store.sqlite3"
    require(not Path(str(path) + "-wal").exists(), "Open log")
    with sqlite3.connect(path.resolve().as_uri() + "?immutable=1&mode=ro", uri=True) as db:
        return [
            dict(id=m[:8], kind=k, tier=t, retired=bool(r), reason=v)
            for m, k, t, r, v in db.execute(
                "select mem,kind,tier,retired,reason from events order by seq"
            )
        ]


def transplant(a, i, store, observed):
    with workspace(a, i, saved=store) as w:
        require(w.initial == observed, "Reopened selections differ")
        return w.info


def reference(a, i):
    target = folder(a.out, i, "checked")
    rec = target / "result.json"
    baseline = base(a.out, i)
    choice = CHOICES[i]
    if rec.exists():
        r = json.loads(rec.read_text())
        require(r["choice"] == choice and r["prior"] == store_digest(baseline), "Reference changed")
        return r
    target.mkdir(parents=True)
    with workspace(a, i, saved=baseline) as w:
        if choice["reason"]:
            w.m3m("link", *choice["spans"], "--reason", choice["reason"])
        after = records(w.facts())
        row = dict(
            case=i,
            arm="checked",
            snapshot=w.info,
            initial=w.initial,
            after=after,
            prior=store_digest(baseline),
            saved=w.save_store(target / "saved"),
            choice=choice,
        )
        check_reference(row)
        save(rec, row)
    return row


def check_reference(r):
    c = CHOICES[r["case"]]
    require(c == r["choice"] and bool(c["reason"]) != bool(c["abstained"]), "Wrong reference condition")
    require(bool(c["spans"]) == bool(c["reason"]), "Ungrounded reference")
    new = diff(r["initial"], r["after"])
    require(
        not diff(r["after"], r["initial"]) and len(new) == int(bool(c["reason"])), "Wrong reference count"
    )
    if new:
        require(new[0]["reason"] == c["reason"], "Reason changed")
        require(
            sorted(map(selection, new[0]["spans"])) == sorted(c["spans"]), "Reason not linked as intended"
        )


def token(r):
    # Public commitment to visible before/after records. Links and text both matter.
    state = {k: r[k] for k in ["case", "arm", "initial", "after", "snapshot", "prior", "saved"]}
    return digest(encode(state))


def compare(r, i, arm, order=None, model=None):
    item = sample()[i]
    require(r["arm"] == arm and r["case"] == i, "Wrong assignment")
    require(all(r["snapshot"][k] == v for k, v in item.items()), "Unexpected historical event")
    require(r["snapshot"]["head"] == item["commit"] and r["snapshot"]["gap"] == 0, "Wrong graph")
    require(len(r["initial"]) == 20 and len({m["id"] for m in r["initial"]}) == 20, "Background")
    if arm == "checked":
        check_reference(r)
        return
    require(r["order"] == order and r["model"] == model and r["unchanged"], "Writer settings")
    require(r["prompt"] == request(item["project"], arm), "Prompt changed")
    require(not r["overage"] and not r["warnings"] and r["answer"], "Inspect run")
    for file in ("engine", "context", "skill"):
        require(r["fingerprint"][file] == VERSIONS[file + "_sha256"], "Wrong memory release")


def validate_rows(rows):
    expected = [(i, arm, k, m) for k, (i, m, arm) in enumerate(schedule(), 1)]
    expected += [(i, "checked", None, None) for i in sample()]
    prior = {}
    for row, (i, arm, order, model) in zip(rows, expected, strict=True):
        compare(row, i, arm, order, model)
        match = (row["prior"], row["snapshot"], row["initial"])
        require(match == prior.setdefault(i, match), "Unequal paired starts")


def examine(a, i, arm, row):
    start = base(a.out, i)
    actual = folder(a.out, i, arm) / "saved"
    require(store_digest(start) == row["prior"] and store_digest(actual) == row["saved"], "Store changed")
    before, after = log(start), log(actual)
    require(len(before) == 20 and after[:20] == before, "Nonmatching base history")
    require(transplant(a, i, actual, row["after"]) == row["snapshot"], "Reopened checkout differs")
    if len(after) == len(before):
        require(canonical(row["initial"]) == canonical(row["after"]), "Unrecorded write")
    return dict(case=i, arm=arm, commitment=token(row), event_digest=digest(encode(after[20:])))


def main():
    p = common()
    p.add_argument("--reference", action="store_true")
    p.add_argument("--seal", type=Path)
    a = p.parse_args()
    if a.reference:
        for i in sample():
            r = reference(a, i)
            examine(a, i, "checked", r)
            print("Reference verified", i, flush=True)
    if a.seal:
        pairs = [(i, arm) for i, _, arm in schedule()] + [(i, "checked") for i in sample()]
        data = [json.loads((folder(a.out, i, arm) / "result.json").read_text()) for i, arm in pairs]
        validate_rows(data)
        manifest = []
        for (i, arm), r in zip(pairs, data, strict=True):
            manifest.append(examine(a, i, arm, r))
            if len(manifest) % 12 == 0:
                print("Stores reopened", len(manifest), flush=True)
        inventory = dict(
            choices=digest(encode(CHOICES)),
            source=digest((ROOT / "forward_lab/reference.py").read_bytes()),
            assignments=manifest,
        )
        a.seal.write_text(json.dumps(inventory, indent=2) + "\n")
        print("Sealed", len(manifest), digest(encode(inventory)))


if __name__ == "__main__":
    main()
