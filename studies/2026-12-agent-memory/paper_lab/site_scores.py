"""Frozen W prompts. Only score literal tokens and cyclic position controls on-device."""

import argparse
import collections
import copy
import math
import subprocess
import time
from pathlib import Path

from memory_lab.backend import MAX_PREFILL, LocalQwen, verify

from .collect import write
from .packets import tag, tokenizer
from .prospective import P, read, request, schedule
from .score import get, lines, stable
from .ticket_prepare import mask

HEAD = "\n\nLocations in the merged production change"
START = ["SAVE", "SKIP"]
SUFFIX = {"plain": "SAVE ", "site": "SAVE Site "}
DIGITS = [str(i) for i in range(1, 9)]


def rotate(body, task, shift):
    sites = task["menu"]
    assert 0 <= shift < len(sites)
    stem, tail = body.rsplit(HEAD, 1)
    parts = []
    for i, j in reversed(list(enumerate(sites))):
        anchor = task["spans"][j]
        tail, rest = tail.rsplit(f"\n\nSite {i + 1}  {anchor}\n", 1)
        parts.append(anchor + "\n" + rest)
    assert not tail
    parts.reverse()
    result = stem + HEAD
    for i, part in enumerate(parts[shift:] + parts[:shift], 1):
        result += f"\n\nSite {i}  {part}"
    assert shift or result == body
    return result


def render(tok, body):
    return tok.apply_chat_template(
        request(body), tools=[], tokenize=False, add_generation_prompt=True, reasoning_effort="off"
    )


def tokens(tok, s):
    return tok.encode(s, add_special_tokens=False)


def symbols(tok):
    choice = [tokens(tok, s) for s in START + DIGITS]
    assert all(len(x) == 1 for x in choice)
    words = [z[0] for z in choice]
    assert len(set(words)) == 10
    endings = {name: tokens(tok, s) for name, s in SUFFIX.items()}
    for name, s in SUFFIX.items():
        assert endings[name][0] == words[0]
        for digit, ident in zip(DIGITS, words[2:], strict=True):
            assert tokens(tok, s + digit) == endings[name] + [ident]
    return dict(first=words[:2], digits=words[2:], suffix=endings)


def inputs(parent, tok):
    alphabet = symbols(tok)
    for task in schedule():
        if not task["menu"]:
            continue
        original = read(parent / "predict", task, tok)
        body = mask(original)
        for shift in range(len(task["menu"])):
            text = render(tok, rotate(body, task, shift))
            ids = tokens(tok, text)
            assert 0 < len(ids) <= MAX_PREFILL - 3
            # Both spellings start with SAVE and the full template ends on a token boundary.
            assert tokens(tok, text + "SAVE") == ids + alphabet["first"][:1]
            rec = dict(
                id=task["id"],
                shift=shift,
                size=len(task["menu"]),
                base=task["input"],
                masked=original != body,
                digest=tag(text),
                tokens=len(ids),
            )
            assert shift or (rec["masked"] == (rec["base"] != rec["digest"]))
            yield rec, ids


def probe_plan(parent, tok):
    counts = collections.Counter()
    signatures = []
    for row, ids in inputs(parent, tok):
        counts.update(
            shifts=1,
            tokens=len(ids),
            original=int(not row["shift"]),
            masked=int(not row["shift"] and row["masked"]),
        )
        signatures.append(row)
    assert counts["shifts"] == 3248 and counts["original"] == 867
    assert len({r["digest"] for r in signatures}) == 3248
    lines(P / "site-inputs.jsonl", signatures)
    print(counts, symbols(tok), flush=True)


def next_logits(q, state, ids):
    mx = q.mx
    x = mx.array([ids], dtype=mx.int32)
    y = q.model.language_model(x, cache=state, logits_to_keep=1).logits
    assert y.shape[:2] == (1, 1)
    return y[0, -1].astype(mx.float32)


def probabilities(q, logits, subset):
    mx = q.mx
    indices = mx.array(subset)
    values = logits[indices]
    probs = mx.softmax(logits)[indices]
    mx.eval(values, probs)
    result = dict(logits=values.tolist(), p=probs.tolist())
    assert all(math.isfinite(v) for v in result["logits"])
    assert 0 < sum(result["p"]) <= 1.00001
    return result


def score(q, ids, size, alphabet, independent=False):
    # Share the unmodified prefix between the two continuations. Past the prefix
    # the two continuations see independent recurrent state and attention caches.
    state = q.new_cache()
    initial = next_logits(q, state, ids)
    output = {"start": probabilities(q, initial, alphabet["first"])}
    q.mx.eval([c.state for c in state])
    for key, suffix in alphabet["suffix"].items():
        if independent:
            branch = q.new_cache()
            probabilities(q, next_logits(q, branch, ids), alphabet["first"])
        else:
            branch = copy.deepcopy(state) if key == "plain" else state
        for token in suffix:
            logits = next_logits(q, branch, [token])
        output[key] = probabilities(q, logits, alphabet["digits"][:size])
    return output


def test(q):
    tok = q.tokenizer
    alphabet = symbols(tok)
    example = "\n".join(f"New unit {j} returns sample records." for j in range(151))
    sequence = tokens(tok, render(tok, example))
    observed = score(q, sequence, 8, alphabet)
    same = score(q, sequence, 8, alphabet, independent=True)
    assert observed == same, "Do not use a shared prompt if the continuations differ"
    print("Synthetic state isolation passed", len(sequence), flush=True)
    return dict(symbols=alphabet, synthetic=observed, same=observed == same)


def on_mains():
    return b"AC Power" in subprocess.check_output(["pmset", "-g", "batt"]).splitlines()[0]


def evaluate(args, parent):
    model_path = args.model
    weights = verify(model_path)
    assert weights == get(parent / "real/preflight.json")["weights"]
    if not on_mains():
        raise RuntimeError("Use AC power for this local experiment")
    q = LocalQwen(model_path, effort="off")
    ref = test(q)
    if args.mode == "test":
        return
    location = parent / "placement" / "scores"
    location.mkdir(parents=True, exist_ok=True)
    import json

    plan = [json.loads(x) for x in (P / "site-inputs.jsonl").read_text().splitlines()]
    assert len(plan) == 3248
    sample = {
        r["id"]
        for r in sorted(
            (s for s in plan if not s["shift"]), key=lambda v: tag("verify-placement|" + v["id"])
        )[:24]
    }
    results = []
    begin = time.monotonic()
    count = 0
    for ix, (rec, ids) in enumerate(inputs(parent, q.tokenizer)):
        assert rec == plan[ix]
        path = location / (rec["id"] + "." + str(rec["shift"]) + ".json")
        again = not rec["shift"] and rec["id"] in sample
        if not path.exists():
            if not on_mains():
                raise RuntimeError("Local inference suspended on battery")
            answer = score(q, ids, rec["size"], ref["symbols"])
            repeat = score(q, ids, rec["size"], ref["symbols"], independent=True) if again else None
            if again:
                assert answer == repeat, "Fresh recomputation differs"
            write(path, dict(**rec, **answer, repeat=repeat))
            count += 1
        receipt = get(path)
        assert all(receipt[k] == v for k, v in rec.items())
        assert again == bool(receipt["repeat"])
        if again:
            assert all(receipt[k] == v for k, v in receipt["repeat"].items())
        results.append(receipt)
        if count and (count == 1 or count % 40 == 0):
            print(
                "Evaluated",
                len(results),
                "of",
                len(plan),
                round((time.monotonic() - begin) / count, 3),
                "seconds per input",
                round(q.mx.get_peak_memory() / 1e9, 3),
                "GB peak",
                flush=True,
            )
    assert len(results) == len(plan) and sum(bool(x["repeat"]) for x in results) == 24
    stable(
        P / "site-calibration.json",
        json.dumps(dict(**ref, weights=weights), sort_keys=True, indent=2) + "\n",
    )
    lines(P / "site-scores.jsonl", results)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=("plan", "test", "score"))
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--parent", type=Path, required=True)
    a = p.parse_args()
    if a.mode == "plan":
        probe_plan(a.parent, tokenizer(a.model))
    else:
        evaluate(a, a.parent)
