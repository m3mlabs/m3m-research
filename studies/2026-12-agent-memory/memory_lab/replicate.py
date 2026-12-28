"""Repeat fixed jobs with MLX-LM or with identical anchors and a generic reason."""

from __future__ import annotations

import argparse
import random
from collections import Counter
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

from .backend import LocalQwen, verify
from .budget import BLOCKS, comparison, jobs
from .episodes import BY_NAME, CASES, snapshot
from .grade import grade
from .measure import paired, reader_metrics
from .probe import REFERENCE_COMMIT, prompts
from .run import SEEDS, digest, filename, read, reader_inputs, record, save, scenario_seed
from .workspace import ROOT

POINTER = (
    "The marked passages describe part of the current implementation and its expected behavior. "
    "Review the selected content in its original context when making changes. Verify the affected "
    "behavior again after the change and check for unintended consequences."
)


class TextBridge:
    """Use the same full-prompt loop and seeded sampler with the other text network."""

    def __init__(self, network):
        self.network = network

    def get_input_embeddings(self, ids, pixels, mask=None, **kwargs):
        assert pixels is None and mask is None
        # The text network embeds IDs itself, including the n-gram branch.
        return SimpleNamespace(inputs_embeds=None, to_dict=lambda: {})

    def language_model(self, ids, *, cache, logits_to_keep, inputs_embeds=None, **kwargs):
        assert inputs_embeds is None and logits_to_keep == 1
        hidden = self.network.model(ids, cache)
        logits = self.network.lm_head(hidden[:, -1:, :])
        return SimpleNamespace(logits=logits, cross_attention_states=None, encoder_outputs=None)


class Alternate(LocalQwen):
    def __init__(self, folder, effort):
        import mlx.core as mx
        import mlx_lm
        from mlx_lm.utils import load_model
        from mlx_vlm.generate import generate_step
        from transformers import AutoTokenizer

        if REFERENCE_COMMIT not in mlx_lm.__version__:
            raise ValueError("Use the pinned MLX-LM source path from the runtime probe")
        self.mx = mx
        self.step = generate_step
        self.effort = effort
        mx.set_cache_limit(768 * 1024 * 1024)
        self.tokenizer = AutoTokenizer.from_pretrained(
            str(folder), local_files_only=True, trust_remote_code=False
        )
        self.stop = set(read(folder / "generation_config.json")["eos_token_id"])
        network, _ = load_model(folder, trust_remote_code=False)
        network.eval()
        self.model = TextBridge(network)
        print("MLX-LM", mlx_lm.__version__, "GB", round(mx.get_active_memory() / 1e9, 2), flush=True)

    def new_cache(self):
        return self.model.network.make_cache()

    def check(self, probe_dir):
        """Check the adapter's logprobs against the separate, direct MLX-LM probe."""
        import numpy as np

        from .agent import tools_for

        results = {}
        with np.load(probe_dir / "lm.npz", allow_pickle=False) as direct:
            for name, messages in prompts():
                if name not in {"quota-read", "provision-start", "legacy-read"}:
                    continue
                prob = []
                _, meta = self.complete(None, messages, tools_for("reader"), 171, 1, probe=prob)
                assert meta["prefill"] and len(prob) == 1
                distance = float(np.abs(np.array(prob[0]) - direct[name][0]).sum() / 2)
                print(name, "adapter TV", distance, flush=True)
                if not distance < 0.001:
                    raise ValueError("Adapted generation disagrees with its direct path")
                results[name] = distance
        assert len(results) == 3
        return results


def compare_backend(original, out):
    pairs = comparison(original, out)
    for v in pairs.values():
        v["alternate"] = v.pop("countdown")
    return pairs


def pointer_row(folder, ep, index):
    row = read(folder / filename(ep.name, "pointer", index))
    assert (row["case"], row["arm"], row["index"]) == (ep.name, "pointer", index)
    assert row["seed"] == scenario_seed(index, ep, "reader")
    if ep.name == "onsite":
        twin = read(folder / filename("hosted", "pointer", index))
        assert row == dict(
            twin, case="onsite", grade=row["grade"], reused=filename("hosted", "pointer", index)
        )
    else:
        assert "reused" not in row
    assert row["grade"] == grade(ep, {**snapshot(ep, True), **row["edits"]})
    assert row["inline"] == ""
    metrics = reader_metrics(replace(ep, reason=POINTER), dict(row, arm="reference"), {})
    return row, metrics


def compare_pointer(original, out):
    results = {}
    for ep in CASES:
        if ep.control:
            continue
        rows, metrics, first = [], [], []
        for i in range(len(SEEDS)):
            p, m = pointer_row(out, ep, i)
            empty, ref = [read(original / filename(ep.name, arm, i)) for arm in ("empty", "reference")]
            assert p["initial_head"] == ref["initial_head"] == empty["initial_head"]
            assert p["seed"] == ref["seed"] == empty["seed"]
            assert p["turns"][0]["input_hash"] == ref["turns"][0]["input_hash"]

            def opening(r):
                return [(a["name"], a["args"]) for a in r["actions"] if a["turn"] == 0]

            first.append(opening(p) == opening(ref))
            rows.append((empty, p, ref))
            metrics.append(m)
        base, generic, full = [[r["grade"]["pass"] for r in group] for group in zip(*rows)]
        results[ep.name] = dict(
            n=len(rows),
            empty=sum(base),
            pointer=sum(generic),
            reference=sum(full),
            same_first_calls=sum(first),
            delivered=sum(m["delivered"] for m in metrics),
            prior_to_edit=sum(m["before"] and m["edited"] for m in metrics),
            edited=sum(m["edited"] for m in metrics),
            submitted=sum(m["submitted"] for m in metrics),
            stops=dict(Counter(r["stop"] for _, r, _ in rows)),
            pointer_vs_empty=paired(base, generic),
            reference_vs_pointer=paired(generic, full),
            seconds=round(sum(r["seconds"] for _, r, _ in rows), 3),
            prefill=sum(r["prefill_tokens"] for _, r, _ in rows),
            generated=sum(r["output_tokens"] for _, r, _ in rows),
        )
    return results


def pointer_study(model, out, binary):
    for i, seed in enumerate(SEEDS):
        cases = [ep for ep in CASES if ep.name != "onsite" and not ep.control]
        random.Random(seed).shuffle(cases)
        for ep in cases:
            mem = dict(spans=list(ep.anchors), reason=POINTER)
            record(out, model, binary, ep, "pointer", i, [mem])
        # The pointer discloses nothing about which installation it is.
        record(
            out, model, binary, BY_NAME["onsite"], "pointer", i, reuse=filename("hosted", "pointer", i)
        )


def run(args):
    prior = read(args.original / "manifest.json")
    assert prior["checkpoint"] == verify(args.model) and prior["binary"] == digest([args.binary])
    sources = [
        ROOT / "memory_lab" / (name + ".py")
        for name in ("run", "agent", "backend", "episodes", "workspace", "grade", "policies")
    ]
    assert prior["harness"] == digest(sources + list((ROOT / "templates").glob("*.txt")))
    files = [ROOT / "memory_lab" / (name + ".py") for name in ("replicate", "probe", "budget")]
    manifest = dict(
        original=prior,
        study=args.study,
        harness=digest(files),
        alternate=REFERENCE_COMMIT if args.study == "backend" else None,
        blocks=list(BLOCKS) if args.study == "backend" else list(range(len(SEEDS))),
    )
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / "manifest.json"
    if path.exists() and read(path) != manifest:
        raise ValueError("Mismatched replication")
    save(path, manifest)
    if args.study == "backend":
        model = Alternate(args.model, prior["effort"])
        save(args.out / "preflight.json", model.check(args.probe))
        for i in BLOCKS:
            for ep, arm in jobs(i):
                records, inline = reader_inputs(ep, arm, {})
                record(args.out, model, args.binary, ep, arm, i, records, inline)
    else:
        model = LocalQwen(args.model, prior["effort"])
        lengths = {
            ep.name: len(model.tokenizer.encode(ep.reason, add_special_tokens=False))
            for ep in CASES
            if not ep.control
        }
        lengths["pointer"] = len(model.tokenizer.encode(POINTER, add_special_tokens=False))
        save(args.out / "lengths.json", lengths)
        pointer_study(model, args.out, args.binary)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("study", choices=("backend", "pointer"))
    p.add_argument("--original", type=Path, default=ROOT / "results/pilot")
    p.add_argument("--probe", type=Path, default=ROOT / "results/runtime")
    p.add_argument("--model", type=Path, default=ROOT / "models/Qwen4-35B-A3B-4bit")
    p.add_argument("--binary", type=Path, default=ROOT / "m3m")
    p.add_argument("--out", type=Path)
    p.add_argument("--measure", action="store_true")
    args = p.parse_args()
    args.out = args.out or ROOT / "results" / args.study
    if not args.measure:
        run(args)
    compare = compare_backend if args.study == "backend" else compare_pointer
    result = compare(args.original, args.out)
    save(args.out / "comparison.json", result)
    print("Verified", args.study, len(result), "groups")


if __name__ == "__main__":
    main()
