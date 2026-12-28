"""Trace the checks, explanations and unmaintained m3m pointers on both mainline paths."""

import argparse
import json
import re
import tempfile
from functools import partial
from pathlib import Path

from field_lab.history import digest, git, show
from native_lab.world import isolated
from replay_lab.validate import safety
from review.citation_frame import PAPER
from review.move_sample import BINARY, TEXT

from .citation_review import invoke
from .collect import sha, write
from .endpoint import attempt
from .move_trial import drift, follow, summary
from .routes import prepare
from .sequence import checkout
from .xr_cases import ALIGN, CHECK, MIRROR, TESTS, ZARR

MERGE = "xarray/core/merge.py"
STRUCT = "xarray/structure/alignment.py"

# label, mainline revision, path, operation line and comment span
COORDS = [
    ("initial", "6aedf988", ALIGN, 139, 140, 141),
    ("to_merge_base", "bff19544", ALIGN, 154, 155, 156),
    ("to_merge", "3157129f", MERGE, 308, 309, 311),
    ("back_base", "21a792d9", MERGE, 324, 325, 327),
    ("back", "27d04a15", ALIGN, 188, 189, 191),
    ("released", "5b727951", ALIGN, 246, 247, 249),
    ("before", "86fb71d8", ALIGN, 376, 377, 379),
    ("refactor", "dfdeef79", ALIGN, 377, 0, 0),
    ("opening", "3f295511", ALIGN, 377, 0, 0),
    ("repair", "4c05d384", ALIGN, 377, 378, 383),
    ("next", "45198432", ALIGN, 377, 378, 383),
    ("tip", "9e82a108", STRUCT, 1042, 1043, 1048),
]
STORES = [
    ("broken", "d933578e", ZARR, 679, 0, 0),
    ("chunk", "10f2aa10", ZARR, 694, 678, 692),
    ("touch_base", "28053ba0", ZARR, 694, 678, 692),
    ("touch", "f0ade3d6", ZARR, 704, 688, 702),
    ("split_base", "47987079", ZARR, 851, 835, 849),
    ("split", "b133fdca", ZARR, 978, 959, 973),
    ("compact_base", "6942d683", ZARR, 1049, 1030, 1044),
    ("compact", "e510a9ec", ZARR, 1002, 985, 999),
    ("both", "0c2d2b40", ZARR, 1162, 1139, 1153),
    ("modern", "7fdf7815", ZARR, 1096, 1080, 1094),
    ("tip", "9e82a108", ZARR, 1223, 1207, 1221),
]
EDITS = {"to_merge", "back", "refactor", "repair", "chunk", "touch", "split", "compact", "modern"}


def blob(rev, path):
    return git(MIRROR, "cat-file", "blob", rev + ":" + path)


def at(source, start, stop):
    block = source.splitlines(True)[start - 1 : stop]
    assert len(block) == stop - start + 1
    return dict(
        start=start,
        end=stop,
        sha=digest(b"".join(block)),
        trimmed=digest(b"\n".join(t.strip() for t in block)),
    )


def origin(rev, path, n):
    raw = (
        git(
            MIRROR, "blame", "--first-parent", "--line-porcelain", "-L", f"{n},{n}", rev, "--", path
        )
        .decode()
        .splitlines()
    )
    first, old, new, _ = raw[0].split()
    assert int(new) == n
    (old_path,) = [v[9:] for v in raw if v.startswith("filename ")]
    line = blob(first, old_path).splitlines()[int(old) - 1]
    assert line == blob(rev, path).splitlines()[n - 1]
    return dict(head=first, path=old_path, line=int(old))


def describe(sites):
    book = {}
    last = None
    for label, abbr, path, n, lo, hi in sites:
        head = show(MIRROR, "rev-parse", abbr)
        parent = show(MIRROR, "rev-parse", head + "^1")
        gap = 0
        if last:
            gap = int(show(MIRROR, "rev-list", "--first-parent", "--count", last + ".." + head))
            assert gap > 0 and show(MIRROR, "rev-parse", head + f"~{gap}") == last
            assert (last == parent) == (label in EDITS)
        last = head
        raw = blob(head, path)
        op = raw.splitlines()[n - 1].strip()
        if path == ZARR:
            assert b"self.zarr_group." in op
        else:
            assert op == (CHECK if lo else b"if is_alignable(v):")
        data = dict(
            head=head,
            parent=parent,
            tree=safety(MIRROR, head),
            path=path,
            blob=digest(raw),
            date=show(MIRROR, "log", "-1", "--format=%cs", head),
            gap=gap,
            message=digest(git(MIRROR, "log", "-1", "--format=%B", head)),
            code=at(raw, n, n),
            code_origin=origin(head, path, n),
        )
        if lo:
            text = raw.splitlines()[lo - 1 : hi]
            assert all(t.strip().startswith(b"#") for t in text)
            data.update(comment=at(raw, lo, hi), comment_origin=origin(head, path, lo))
        if path == ZARR:
            data.update(
                references=raw.count(b"8326#discussion_r1365311316"),
                wrapper=b"ConsolidatedMetadataStore" in raw,
                chunk=b"self.zarr_group.chunk_store" in op,
            )
        else:
            data.update(issue725=raw.count(b"issues/725"), issue3377=raw.count(b"issues/3377"))
            if label in ("released", "before", "refactor", "opening", "repair", "next", "tip"):
                tests = blob(head, TESTS).splitlines()
                data.update(
                    test=[
                        i
                        for i, t in enumerate(tests, 1)
                        if b"def test_setitem_dimension_override" in t
                    ]
                )
                if label != "tip":
                    changes = blob(head, "doc/whats-new.rst")
                    (title,) = re.findall(rb"(?im)^v0\.1[34]\.\d+ \([^)]+\)", changes)[:1]
                    data.update(notes=title.decode())
        book[label] = data
    return book


def view(call, uid, row):
    locs = {"code": row["code"]["start"]}
    if "comment" in row:
        locs["comment"] = row["comment"]["start"]
    outcome = {}
    for label, n in locs.items():
        reply = call("lookup", f"{row['path']}:{n}", "--max-rows", "all")
        texts = [v for s in reply["sites"] for v in s["raises"]]
        assert all(v["id"] == uid and v["tier"] == "confirmed" for v in texts)
        outcome[label] = len(texts)
    (record,) = call("show", uid)["sides"]
    return dict(lookup=outcome, spot=summary(record), scan=drift(call, uid))


def run(root, cli, book, starts, sparse, paths):
    actors = {}
    outputs = []
    repo = None
    for label, row in book.items():
        if repo is None and label not in starts:
            continue
        if not sparse and row["tree"] != "checked":
            outputs.append(dict(label=label, blocked=row["tree"]))
            continue
        if repo is None:
            repo, g = (
                prepare(root, MIRROR, paths, row["head"]) if sparse else checkout(root, MIRROR, row)
            )
        else:
            g("checkout", "-qB", "main", row["head"])
        assert (
            g("rev-parse", "HEAD").strip() == row["head"]
            and g("rev-parse", "HEAD^1").strip() == row["parent"]
        )
        if sparse:
            mounted = {x[2:] for x in g("ls-files", "-t").splitlines() if not x.startswith("S ")}
            assert mounted and mounted <= paths
        file = repo / row["path"]
        assert file.resolve() == file and sha(file) == row["blob"]
        assert not g("status", "--porcelain", "--untracked-files=no")
        for (start, kind), (call, uid) in actors.items():
            record = dict(label=label, start=start, kind=kind, **view(call, uid, row))
            if label in EDITS:
                record.update(follow(call, uid, row["parent"]))
                assert record["after"] == record["scan"]
            outputs.append(record)
        if label in starts:
            for kind in ("code", "comment"):
                target = row[kind]
                env = isolated(root / (label + "-" + kind))
                call = partial(invoke, cli, repo, env)
                text = TEXT.format(base=row["head"])
                item = attempt(
                    repo, env, cli, [(row["path"], target["start"], target["end"])], text
                )
                result = dict(label=label, start=label, kind=kind, accepted=bool(item))
                if item:
                    uid = item["id"]
                    assert item["tier"] == "proposed"
                    assert call("confirm", uid, "--expect", item["token"])["tier"] == "confirmed"
                    assert call("show", uid)["reason"] == text
                    result.update(adjusted=bool(item["adjusted"]), **view(call, uid, row))
                    actors[label, kind] = call, uid
                outputs.append(result)
        print(label, "sparse" if sparse else "full", len(outputs), flush=True)
    return outputs


def main(cli, repeat):
    assert sha(cli) == BINARY
    saved = dict(binary=BINARY, text=TEXT)
    for name, sites, starts in [
        ("align", COORDS, ("initial", "before", "repair")),
        ("zarr", STORES, ("chunk", "split", "both")),
    ]:
        book = describe(sites)
        data = dict(history=book)
        path = sites[0][2]
        token = "self.zarr_group.chunk_store" if name == "zarr" else "k not in indexes:"
        earlier = book[sites[0][0]]["head"]
        if name == "zarr":
            earlier = book["chunk"]["head"]
            assert (
                show(
                    MIRROR,
                    "log",
                    "--first-parent",
                    "--format=%H",
                    earlier + ".." + book["touch"]["head"],
                    "--",
                    ZARR,
                )
                == book["touch"]["head"]
            )
        data["edits"] = show(
            MIRROR,
            "log",
            "--first-parent",
            "--format=%H",
            "-G" + re.escape(token),
            earlier + ".." + book["tip"]["head"],
            "--",
            path,
        ).splitlines()
        for mode in ("full", "sparse"):
            with tempfile.TemporaryDirectory(prefix="xr-review-") as d:
                data[mode] = run(
                    Path(d).resolve(), cli, book, starts, mode == "sparse", {s[2] for s in sites}
                )
        saved[name] = data
    dest = PAPER / "xr-routes.json"
    if repeat:
        assert json.loads(json.dumps(saved)) == json.loads(dest.read_text())
    else:
        write(dest, saved)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--cli", type=Path, required=True)
    p.add_argument("--repeat", action="store_true")
    args = p.parse_args()
    main(args.cli.resolve(), args.repeat)
