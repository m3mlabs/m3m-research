"""Cross-check the package's fitted rankings by solving augmented least squares."""

import csv
import hashlib
import json
from datetime import datetime
from pathlib import Path

import numpy as np

from review.learning_sites import build

ROOT = Path(__file__).resolve().parents[1]


def check():
    menu = {r.ident: r for r in build()[0]}
    calendar = [
        json.loads(r) for r in (ROOT / "results/replay-stream.jsonl").read_text().splitlines()
    ]
    integrated = {
        r["id"]: int(datetime.fromisoformat(r["at"]).timestamp())
        for r in calendar
        if r["role"] == "writer" and r["tree"] == "checked"
    }
    controls = []
    with (ROOT / "paper/site-reach.csv").open(newline="") as f:
        for r in csv.DictReader(f):
            labels = np.zeros(int(r["size"]), dtype=bool)
            for hit in r["hits"].split():
                labels[int(hit)] = True
            if not labels.any() or labels.all():
                continue
            k = r["earlier"]
            x = np.array(menu[k].features)
            mean = (x[labels].mean(0) - x[~labels].mean(0)) / 2
            t = integrated[r["id"]]
            assert menu[k].at < t
            controls.append(
                (
                    t,
                    k,
                    r["id"],
                    r["project"].split("/")[0].lower(),
                    mean,
                    r["decision"] == "preserve",
                    r["search"] == "0",
                )
            )
    controls.sort(key=lambda r: r[:3])
    assert len(controls) == 683
    time = np.array([s[0] for s in controls])
    owners = np.array([s[3] for s in controls])
    values = np.array([s[4] for s in controls])
    keeps = np.array([s[5] for s in controls])
    extra = np.array([s[6] for s in controls])
    codes = [f"{t} {k} {j}\n".encode() for t, k, j, *_ in controls]
    count = 0
    for line in (ROOT / "paper/site-training.jsonl").read_text().splitlines():
        r = json.loads(line)
        w = menu[r["id"]]
        take = time < integrated[w.ident]
        if r["scope"] == "other":
            take &= owners != w.owner
        kind = r["fit"]
        if kind != "all":
            take &= keeps
        if kind == "additional":
            take &= extra
        assert sum(take.tolist()) == r["n"]
        signature = hashlib.sha256(b"".join(codes[i] for i in np.flatnonzero(take))).hexdigest()
        assert signature == r["training"]
        d = 6 if kind == "paths" else 8
        design = np.vstack([values[take, :d], np.eye(d) * 2])
        response = np.r_[np.ones(take.sum()), np.zeros(d)]
        beta = np.linalg.lstsq(design, response, rcond=None)[0]
        score = np.array(w.features)[:, :d] @ beta
        assert np.max(np.abs(beta - r["weights"])) < 5.1e-9
        assert np.max(np.abs(score - r["values"])) < 5.1e-9
        assert np.round(score, 8).argmax() == r["chosen"]
        count += 1
    assert count == 8 * 867
    print("Augmented least squares matched all", count, "training sets, fits and selections")


if __name__ == "__main__":
    check()
