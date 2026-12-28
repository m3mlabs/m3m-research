"""Check each new handoff on the branch, after local integration, and after promotion."""

from pathlib import Path

from field_lab.grade import safe
from forward_lab.freeze import selection
from forward_lab.reader_archive import materialize
from forward_lab.setup import store_digest, workspace
from forward_lab.write import base, common
from native_lab.bundle import require
from native_lab.evidence import records

from .frame import emit
from .packets import participants
from .trials import BRANCH
from .voluntary import behavior


def apply(w, patch):
    w.git("switch", "-q", "-c", BRANCH)
    for name, body in patch.items():
        require(name.startswith(("src/", "tests/", "docs/")) or name == "CHANGES.rst", "Unexpected path")
        path = safe(name, w.repo)
        if body is None:
            path.unlink()
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body)


def visible(w, note):
    def test(span):
        hit = w.m3m("lookup", selection(span))
        return note["id"] in hit

    status = records(w.facts())
    return dict(visible=any(r["id"] == note["id"] for r in status), hits=[test(s) for s in note["spans"]])


def trial(a, r):
    patch = materialize(a.source, r)
    store = a.out / r["model"] / f"{r['order']:02d}" / "saved"
    require(store_digest(store) == r["saved"], "Mismatched saved store")
    (mid,) = behavior(r)["added"]
    note = next(n for n in r["after"] if n["id"] == mid)
    head = r["snapshot"]["head"]
    with workspace(a, r["case"], head, store) as w:
        apply(w, patch)
        branch = visible(w, note)
        w.git("add", "--", *patch)
        w.git("commit", "--quiet", "-m", "test: apply masked implementation")
        committed = visible(w, note)
        w.git("switch", "-q", "main")
        w.git("merge", "--quiet", "--ff-only", BRANCH)
        require(w.git("rev-parse", "HEAD") == w.git("rev-parse", BRANCH), "Merge did not include patch")
        merged = visible(w, note)
        w.m3m("land", BRANCH)
        landed = visible(w, note)
        w.git("switch", "-q", "-c", "work/next")
        future = visible(w, note)
    result = dict(branch=branch, committed=committed, merged=merged, landed=landed, next_branch=future)
    if r["id"] == "64146c790121":
        with workspace(a, 13, head, base(a.stores, 13)) as w:
            apply(w, patch)
            extra = [
                "src/click/core.py:1853",
                "src/click/core.py:1779-1781",
                "tests/test_commands.py:144",
            ]
            reply = w.m3m("link", *extra, "--reason", note["reason"])
            added = next(
                n for n in records(w.facts()) if n["id"] in reply and n["reason"] == note["reason"]
            )
            result["alternative"] = dict(links=extra, state=visible(w, added))
            failed = [t for t in r["tools"] if "appears on 2 lines" in (t["error"] or "")]
            require(len(failed) == 2, "Expected duplicate source lines")
    return result


def main():
    p = common()
    p.add_argument("--stores", type=Path, required=True)
    p.add_argument("--verify", action="store_true")
    a = p.parse_args()
    result = {}
    for r in participants("capture"):
        if behavior(r)["added"]:
            row = trial(a, r)
            result[r["id"]] = row
            print(r["id"], [k for k, v in row.items() if v.get("visible") and all(v["hits"])], flush=True)
    emit("landing", result, a.verify)


if __name__ == "__main__":
    main()
