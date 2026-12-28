"""Reinterpret an explicit Site label in otherwise valid saved output, using no new calls."""

import argparse
import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from replay_lab.sources import RAW, repositories
from review import syntax
from review.prediction import assess_writers, plan

from .collect import sha, write
from .predict_replay import CLI, SOURCE, run
from .prospect_audit import blocks, passages, pretty
from .prospective import P, instructions, parse, read, record, tag, verify_result
from .score import get, lines
from .share_notes import approve


def extended(v, count):
    text, finish = v["visible"], v["metrics"]["finish"]
    name = "other"
    if m := re.match(r"(SAVE|SKIP)\b", text.strip(), flags=re.I):
        name = m[1].lower()
    proof = dict(id=v["id"], finish=finish, response=tag(text), prefix=name, accepted=False)
    m = re.fullmatch(r"SAVE,?\s+Site\s+([1-9][.:,]?\s+.+)", " ".join(text.split()), re.I)
    if not m:
        return proof, ""
    decision, pos, reason = parse("SAVE " + m[1], finish, count)
    if decision != "save":
        return proof, ""
    proof.update(
        accepted=True, choice=pos, words=len(reason.split()), chars=len(reason), message=tag(reason)
    )
    return proof, reason


def test():
    def sample(raw, valid=True, finish="stop"):
        proof, text = extended(dict(id="k", visible=raw, metrics=dict(finish=finish)), 3)
        assert proof["accepted"] == valid
        if valid:
            assert proof["choice"] == 1 and text == "Keep this whole reason."

    sample("SAVE, Site 2: Keep this whole reason.")
    sample("SAVE\nSite 2\n Keep this whole reason.")
    sample("Save Site 2. Keep this whole reason.")
    sample("SAVE Site 2: Keep this whole reason.", False, "token_cap")
    for x in (
        "SAVE 2",
        "SAVE Site 0",
        "SAVE Site 4",
        "SKIP",
        "SAVE Site 11",
        "SAVE SITE2",
        "Site 2",
    ):
        sample(x + " Keep this whole reason.", False)
    sample("SAVE Site 2: " + "word " * 66, False)
    sample("SAVE Site 2: too short", False)


def changes(folder):
    q = plan()[0]
    original = assess_writers(q)
    proofs, texts, recovered = [], [], {}
    for k, row in original.items():
        if row["status"] not in ("format", "capped"):
            continue
        item = get(folder / "output" / (k + ".json"))
        assert verify_result(q[k], item)[0] == row["status"]
        proof, text = extended(item, len(q[k]["menu"]))
        assert proof["response"] == row["response"]
        if text:
            proof["location"] = q[k]["menu"][proof["choice"]]
            recovered[k] = (proof["location"], text)
            blocked = approve(text, read(folder, q[k]))
            texts.append(
                dict(
                    id=k,
                    hash=tag(text),
                    record_hash=tag(record(q[k], text)),
                    text="" if blocked else text,
                    omitted=blocked,
                )
            )
        proofs.append(proof)
    assert len(proofs) == 181 and len(texts) == len(recovered) == 20
    lines(P / "syntax-responses.jsonl", proofs)
    lines(P / "syntax-text.jsonl", texts)
    return recovered


def replay(root, selected):
    q, _, d, scores, basis, pairs = syntax.recode()
    assert set(basis) == set(selected)
    syntax.grade("basis", False)
    syntax.grade("match", False)
    assert sha(CLI) == "86ba4345d3ccda6f333b7530af44d31f4005de2d1de698447d4605ae70c13be3"
    projects = {q[k]["project"] for k in basis}
    reference = [
        z for z in map(json.loads, SOURCE.read_text().splitlines()) if z["project"] in projects
    ]
    assert len(reference) == len(projects)
    mirrors = {n: p.resolve() for n, p, _ in repositories(RAW)}
    choices = {k: instructions(root, r) for k, r in q.items()}
    assert all(choices[k] == (None, "") for k in selected)
    choices.update(selected)
    assert all(tag(v[1]) == scores[k]["message"] for k, v in choices.items() if v[1])
    dest = root / "syntax"
    dest.mkdir(exist_ok=True)

    def one(x):
        name = x["project"]
        loc = dest / (name.replace("/", "__") + ".json")
        fingerprint = tag(json.dumps([choices[r["id"]] for r in x["writers"]]))
        if not loc.exists():
            value = run(x, mirrors[name], q, choices)
            write(loc, dict(data=value, inputs=fingerprint))
        result = get(loc)
        assert result["inputs"] == fingerprint and name == result["data"]["project"]
        print("Replayed", name, flush=True)
        return result["data"]

    with ThreadPoolExecutor(max_workers=2) as pool:
        out = list(pool.map(one, sorted(reference, key=lambda x: -len(x["readers"]))))
    lines(P / "syntax-replay.jsonl", sorted(out, key=lambda x: x["project"]))


def review(a, selected):
    q, _, d, scores, basis, pairs = syntax.recode()
    assert set(selected) == set(basis)
    if a.stage == "match":
        syntax.grade("basis", False)
    order = basis if a.stage == "basis" else pairs

    def show(i):
        k = order[i - 1] if a.stage == "basis" else order[i - 1][1]
        r = q[k]
        site, note = selected[k]
        parts = blocks(r, a.root)
        card = dict(n=i, note=note, parts=parts, evidence=passages(parts))
        if a.stage == "basis":
            card.update(site="S" + str(r["menu"].index(site) + 1))
        else:
            fact = d[order[i - 1]]
            card.update(relation=fact["assessment"], fact=fact["interpretation"])
        return card

    if a.finish:
        refs = []
        for row in syntax.marked(a.stage, d, scores, order):
            n = row["number"]
            source = show(n)["evidence"]
            for ref in row["refs"].split():
                refs.append(dict(number=n, ref=ref, sha256=tag(source[ref])))
        lines(P / ("syntax-" + a.stage + ".jsonl"), refs)
    else:
        assert 1 <= a.start <= (a.end or a.start) <= len(order)
        for i in range(a.start, (a.end or a.start) + 1):
            pretty(show(i), a.fields, a.width)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("stage", choices=["check", "basis", "match", "replay"])
    p.add_argument("--root", type=Path, default=Path("../predict"))
    p.add_argument("--start", type=int, default=1)
    p.add_argument("--end", type=int)
    p.add_argument("--fields", default="short")
    p.add_argument("--width", type=int, default=0)
    p.add_argument("--finish", action="store_true")
    a = p.parse_args()
    test()
    data = changes(a.root)
    if a.stage == "check":
        print(len(syntax.recode()[4]), "new candidates")
    elif a.stage == "replay":
        replay(a.root, data)
    else:
        review(a, data)
