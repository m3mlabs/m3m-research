"""Cross three unprompted review texts with the native readers on one selected change."""

import os
import shutil
from functools import cache
from pathlib import Path
from unittest.mock import patch

from field_lab.history import digest, git
from forward_lab.setup import store_digest
from forward_lab.write import common
from native_lab.bundle import require

from . import field_run
from .archive import MODELS, rank
from .field import TASKS, corpus, prompt
from .field_packet import BUNDLE, participants
from .frame import ROOT, emit, read
from .trials import fingerprint

CASE = 36
CLARIFY = (
    " The caller checks the return annotation on the resulting object's __call__, "
    "both for a single wrapped converter and for a pipe ending in one."
)


@cache
def authors():
    group = {r["model"]: r for r in participants() if r["case"] == CASE and r["arm"] == "writer"}
    require(set(group) == set(MODELS) and not any(r["events"] for r in group.values()), "Writer set")
    return group


def assignment(model):
    arms = ["review-sonnet", "clarify", "review-opus", "review-sol"]
    k = MODELS.index(model)
    return arms[k:] + arms[:k]


def handoff(i, row, files, index, arm):
    require(i == CASE, "Case mismatch")
    original = prompt(i, row, files, index, "archive")
    if arm == "clarify":
        request = TASKS[i]["request"]
        return request + CLARIFY + original.removeprefix(request)
    require(arm.startswith("review-"), "Unknown comparison")
    text = authors()[arm.removeprefix("review-")]["answer"]
    return original + "\n\nPrior release assessment from the earlier adapter change\n\n" + text


def positions(a, context):
    row, files, index = context
    require(index == read("field-index")[str(CASE)], "Changed task corpus")
    task = TASKS[CASE]
    diff = (
        git(a.source / "attrs.git", "diff", "--name-only", row["commit"], task["parent"])
        .decode()
        .splitlines()
    )
    require(diff == ["CHANGELOG.md", "changelog.d/1330.deprecation.md"], "Implementation changed")
    answers = {k: r["answer"] for k, r in authors().items()}
    docs = {p: v for p, v in files.items() if p.endswith("/review.txt")}
    data = dict(changed=diff)
    for name, pool in [
        ("answers", answers),
        ("with_reviews", docs | answers),
        ("with_worklog", files | answers),
    ]:
        ranking = rank(task["request"], pool)
        data[name] = dict(
            n=len(ranking),
            positions={k: n for n, (k, _) in enumerate(ranking, 1) if k in answers},
            top=ranking[0][0],
        )
    return data


def main():
    p = common()
    p.add_argument("--dated", type=Path, required=True)
    p.add_argument("--field", type=Path, required=True)
    p.add_argument("--python", type=lambda x: Path(x).absolute(), required=True)
    p.add_argument("--model", choices=MODELS)
    p.add_argument("--prepare", action="store_true")
    p.add_argument("--verify", action="store_true")
    a = p.parse_args()
    os.umask(0o077)
    context = corpus(a, CASE)
    info = positions(a, context)
    emit("attrs-ranking", info, not a.prepare)
    seed = a.field / "base" / str(CASE)
    dest = a.out / "base" / str(CASE)
    if a.prepare and not dest.exists():
        shutil.copytree(seed, dest)
    require(store_digest(dest) == store_digest(seed) == authors()["sol"]["prior"], "Store differs")
    if a.prepare or a.verify:
        print(info)
        return
    if not a.model:
        p.error("Choose a client")
    fp = fingerprint(a)
    for name in [
        "log_lab/attrs_logs.py",
        "log_lab/field.py",
        "log_lab/field_run.py",
        "results/logs-field-index.json",
        "notes/logs-attrs.md",
        str(BUNDLE.relative_to(ROOT)),
    ]:
        fp[name] = digest((ROOT / name).read_bytes())
    with patch.object(field_run, "prompt", handoff):
        for order, arm in enumerate(assignment(a.model), 1):
            field_run.collect(a, order, context, arm, fp)


if __name__ == "__main__":
    main()
