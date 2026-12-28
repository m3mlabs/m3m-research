"""Audit original receipts then emit shareable evidence about submitted public edits."""

import argparse
import json
from pathlib import Path

from .adjudicate import identifier
from .collect import sha
from .effects import DEST
from .local import packets
from .packets import ARMS, clean, tag, tokenizer
from .real import population
from .recheck import outcome, post_path, repeat_path, score_path
from .repair import author, note, parse, request
from .score import get, table

NAME = dict(readers="local", direct="direct", strong="strong")


def stats(tok, response, messages, effort):
    if effort == "strong":
        digest = tag(json.dumps(messages, separators=(",", ":")))
        assert digest == response["request_hash"]
        return dict(
            model=response["model"],
            client=response["client"],
            **response["tokens"],
            finish="returned",
            seconds=response["seconds"],
            request=digest,
        )
    text = tok.apply_chat_template(
        messages, tools=[], tokenize=False, add_generation_prompt=True, reasoning_effort=effort
    )
    m = response["metrics"]
    digest = tag(text)
    assert m["input_hash"] == digest and m["prefill"] == m["prompt"] == len(
        tok.encode(text, add_special_tokens=False)
    )
    assert m["finish"] in ("stop", "token_cap")
    return dict(
        model="Qwen4-35B-A3B-4bit",
        client=effort,
        input=m["prompt"],
        read=0,
        write=0,
        output=m["generated"],
        finish=m["finish"],
        seconds=m["seconds"],
        request=digest,
    )


def controls(path, item):
    key = item["job"]["id"]
    cases = [path / "proof" / (key + ".json")]
    rows = []
    valid = None
    for receipt in cases:
        data = get(receipt)
        result = outcome(item["spec"], data["before"], data["after"])
        for k, v in data["verdict"].items():
            assert v == result[k]
        if not rows and not result["resolved"]:
            cases.extend(path / "rechecks" / f"{key}.{i}.json" for i in range(2))
        rows.append(dict(id=key, attempt=len(rows), status=result["status"], checksum=sha(receipt)))
        if valid is None and result["resolved"]:
            valid = data["before"]
    return valid, rows


def verification(item, before, after, row, again):
    result = outcome(item["spec"], before, after)
    assert all(row[k] == v for k, v in result.items() if k not in {"error", "code"})
    first = int(result["resolved"])
    repeated = None
    if again and again.exists():
        body = get(again)
        assert body["first"] == result
        assert body["id"] == item["job"]["id"] and body["patch"] == row["patch"]
        repeated = outcome(item["spec"], before, body["after"])
        assert repeated == body["repeat"]
    mismatch = bool(repeated) and repeated["resolved"] != result["resolved"]
    unclear = (
        (
            result["status"] in {"control", "missing_selector", "runtime", "invalid_labels"}
            and result.get("error") not in {"SyntaxError", "IndentationError"}
        )
        or mismatch
        or bool(first and again is not None and not repeated)
    )
    return dict(
        status=result["status"],
        error=result.get("error", ""),
        resolved=first,
        repeated=repeated and repeated["status"],
        second=repeated and int(repeated["resolved"]),
        double=int(first and repeated and repeated["resolved"] or 0),
        disagree=int(mismatch),
        unclear=int(unclear),
        failed_before=result.get("failed_before"),
        flipped=result.get("flipped"),
        stayed=result.get("stayed"),
        lost=result.get("lost"),
        missing=result.get("missing"),
        total_after=len(after.get("outcomes", {})),
        first_hash=tag(json.dumps(after, sort_keys=True)),
        repeat_hash=sha(again) if repeated else None,
    )


def checked(path, variant, packet, run, row, raw, tok, addition, before, item):
    key, copy, arm = run["id"], run["copy"], row["arm"]
    expected = None if variant == "strong" else run["seed"]
    assert raw["arm"] == arm and raw["id"] == key and raw["copy"] == copy
    assert row["seed"] == raw["seed"] == expected and row["response"] == tag(raw["visible"])
    effort = {"readers": "low", "direct": "off", "strong": "strong"}[variant]
    model = stats(tok, raw, request(packet, addition), effort)
    meta = dict(
        id=key,
        arm=arm,
        copy=copy,
        sequence=run["arms"].index(arm),
        seed=expected,
        reuse=raw["reuse"],
        origin=packet["origin"],
        note_input=tag(addition),
        response=row["response"],
        visible=int(bool(raw["visible"].strip())),
        **model,
    )
    try:
        edits = parse(raw["visible"], packet["allowed"])
    except ValueError as exc:
        assert row["status"] == "parse" and str(exc) == row["error"] and not row["resolved"]
        return dict(
            **meta,
            patch="",
            status="parse",
            error=str(exc),
            resolved=0,
            double=0,
            disagree=0,
            unclear=0,
            blocks=0,
        )
    patch = identifier(edits)
    assert patch == row["patch"]
    after = get(post_path(path, key, patch))
    result = verification(item, before, after, row, repeat_path(path, key, patch))
    return dict(**meta, patch=patch, blocks=sum(map(len, edits.values())), **result)


def authors(folder, tok, pack, files):
    ledger = {}
    for packet in pack.values():
        sig = packet["origin"]
        assert sig == tag(packet["source"])
        if sig in ledger:
            continue
        receipt = folder / "authors" / (sig + ".json")
        if not receipt.exists() and not files:
            continue
        raw = get(receipt)
        assert raw["seed"] == int(sig[:7], 16) and raw["origin"] == sig
        assert raw["note"] == note(tok, packet, raw["visible"])
        ledger[sig] = dict(
            origin=sig,
            seed=raw["seed"],
            response=tag(raw["visible"]),
            supplied=tag(clean(raw["note"])),
            abstained=int(not raw["note"]),
            words=len(raw["visible"].strip().split()),
            note_tokens=len(tok.encode(clean(raw["note"]), add_special_tokens=False)),
            **stats(tok, raw, author(packet["source"]), "low"),
        )
    if files:
        table(DEST / "authors.csv", ledger.values())
    return ledger


def extract(folder, model, variant, partial=False):
    pack, order = packets(folder)
    tok = tokenizer(model)
    writers = authors(folder, tok, pack, not partial)
    print("Verified authors", len(writers), flush=True)
    items = population()
    fixed = {}
    proof = []
    grades = {}
    for key, item in items.items():
        before, rows = controls(folder, item)
        proof.extend(rows)
        fixed[key] = before
        file = score_path(folder, variant, key)
        if file.exists():
            record = get(file)
            assert record["id"] == key
            assert [r["status"] for r in rows] == record["calibration"]
            grades[key] = {(r["copy"], r["arm"]): r for r in record["scores"]}
            assert len(grades[key]) == len(record["scores"]) == (6 if variant == "readers" else 3)
    if not partial:
        assert len(grades) == 167
    table(DEST / "public-controls.csv", proof)
    entries = []
    calls = 0
    for run in order:
        key, copy = run["id"], run["copy"]
        if variant != "readers" and copy == 1:
            continue
        packet = pack[key]
        author_path = folder / "authors" / (packet["origin"] + ".json")
        if partial and not author_path.exists():
            continue
        memo = get(author_path)["note"]
        additions = dict(archive="", source=packet["source"], summary=clean(memo))
        seen = {}
        for arm in run["arms"]:
            dest = folder / variant / f"{key}.{copy}.{arm}.json"
            if partial and not dest.exists():
                continue
            raw = get(dest)
            add = additions[arm]
            if add in seen:
                assert raw == dict(seen[add], arm=arm, reuse=seen[add]["arm"])
            else:
                assert raw["reuse"] is None
                calls += 1
            seen[add] = raw
            if key in grades:
                row = grades[key][copy, arm]
                entries.append(
                    checked(
                        folder, variant, packet, run, row, raw, tok, add, fixed[key], items[key]
                    )
                )
            elif partial:
                stats(
                    tok,
                    raw,
                    request(packet, add),
                    {"readers": "low", "direct": "off", "strong": "strong"}[variant],
                )
    if not partial:
        assert len(entries) == (1002 if variant == "readers" else 501)
        assert {r["arm"] for r in entries} == set(ARMS)
        table(DEST / (NAME[variant] + "-repairs.csv"), entries)
    print("Verified calls", calls, "graded cells", len(entries), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--model", type=Path, required=True)
    p.add_argument("--variant", choices=list(NAME), default="readers")
    p.add_argument("--partial", action="store_true")
    args = p.parse_args()
    extract(args.out.resolve(), args.model, args.variant, args.partial)
