"""Compare distributions on fixed prompts in two local Qwen4 implementations.

Run each engine in a separate process, sequentially. This allows a second
implementation to use the same weights on a 48 GB Mac without double loading.
"""

from __future__ import annotations

import argparse
import hashlib
import statistics
from pathlib import Path
from types import SimpleNamespace

from .agent import messages_for, tools_for
from .backend import LocalQwen, verify
from .episodes import BASE, BY_NAME, snapshot
from .run import read, save
from .workspace import ROOT

REFERENCE_COMMIT = "e3ddb0ae8692f87b9be319845b59aba692bbd373"


def prompts():
    # Every distinct empty reader prompt. Replay one public file result with a
    # specified tool call. No model output or handoff record supplies a prefix.
    for k, ep in BY_NAME.items():
        if k == "onsite" or k == "upgrade":
            continue
        ws = SimpleNamespace(ep=ep, role="reader", session_start="", files=snapshot(ep, True))
        m = messages_for(ws)
        yield k + "-start", m
        path = ep.focus
        call = dict(id="c0", type="function", function=dict(name="read", arguments={"path": path}))
        data = path + "\n" + "\n".join(f"{j} {s}" for j, s in enumerate(BASE[path].splitlines(), 1))
        yield (
            k + "-read",
            m
            + [
                dict(role="assistant", content="", tool_calls=[call]),
                dict(role="tool", tool_call_id="c0", content=data),
            ],
        )


def capture(engine, folder, weights):
    import mlx.core as mx
    import numpy as np
    from transformers import AutoTokenizer

    mx.set_cache_limit(768 * 1024 * 1024)
    checkpoint = verify(weights)
    if engine == "vlm":
        runner = LocalQwen(weights, "low")
        model = runner.model.language_model
        new_cache = runner.new_cache
        tok = runner.tokenizer

        def next_logits(ids, cache):
            return model(ids, cache=cache, logits_to_keep=1).logits[0, -1, :]

        import mlx_vlm

        version = getattr(mlx_vlm, "__version__", "0.8.5")
    else:
        import mlx_lm
        from mlx_lm.utils import load_model

        tok = AutoTokenizer.from_pretrained(str(weights), local_files_only=True, trust_remote_code=False)
        model, _ = load_model(weights, trust_remote_code=False)
        model.eval()
        new_cache = model.make_cache
        version = mlx_lm.__version__

        def next_logits(ids, cache):
            return model.lm_head(model.model(ids, cache)[:, -1:, :])[0, -1, :]

    def prob(ids, cache):
        logits = next_logits(mx.array([ids], dtype=mx.int32), cache)
        values = mx.softmax(logits.astype(mx.float32))
        mx.eval(values)
        return values

    folder.mkdir(parents=True, exist_ok=True)
    arrays = {}
    hashes = {}
    for name, msg in prompts():
        ids = tok.apply_chat_template(
            msg,
            tools=tools_for("reader"),
            add_generation_prompt=True,
            tokenize=True,
            return_dict=True,
            reasoning_effort="low",
        )["input_ids"]
        hashes[name] = hashlib.sha256(np.array(ids, dtype="<i4").tobytes()).hexdigest()
        full = prob(ids, new_cache())
        cache = new_cache()
        prob(ids[:-8], cache)
        for token in ids[-8:]:
            end = prob([token], cache)
        arrays[name] = np.stack([np.array(full), np.array(end)])
        print(engine, name, len(ids), round(float(mx.abs(full - end).sum().item() / 2), 4), flush=True)
    np.savez_compressed(folder / (engine + ".npz"), **arrays)
    save(folder / (engine + ".json"), dict(hashes=hashes, version=version, checkpoint=checkpoint))


def compare(folder):
    import numpy as np

    a, b = [read(folder / (k + ".json")) for k in ("vlm", "lm")]
    if a["hashes"] != b["hashes"] or a["checkpoint"] != b["checkpoint"]:
        raise ValueError("Mismatch in tokenizer output or weights")
    values = {}
    with (
        np.load(folder / "vlm.npz", allow_pickle=False) as vlm,
        np.load(folder / "lm.npz", allow_pickle=False) as lm,
    ):
        for name in a["hashes"]:
            v, d = vlm[name]
            m, e = lm[name]
            for key, x, y in [
                ("across_full", v, m),
                ("across_incremental", d, e),
                ("vlm_internal", v, d),
                ("lm_internal", m, e),
            ]:
                assert abs(x.sum() - 1) < 1e-4 and abs(y.sum() - 1) < 1e-4
                values.setdefault(key, {})[name] = dict(
                    tv=round(float(np.abs(x - y).sum() / 2), 6), top_agree=bool(x.argmax() == y.argmax())
                )
    summary = {}
    for key, cells in values.items():
        tv = [r["tv"] for r in cells.values()]
        summary[key] = dict(
            n=len(tv),
            median_tv=round(statistics.median(tv), 6),
            max_tv=max(tv),
            top_agree=sum(r["top_agree"] for r in cells.values()),
        )
    print(summary)
    save(
        folder / "agreement.json",
        dict(vlm=a["version"], lm=b["version"], summary=summary, details=values),
    )


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("engine", choices=["vlm", "lm", "compare"])
    p.add_argument("--out", type=Path, default=ROOT / "results/runtime")
    p.add_argument("--model", type=Path, default=ROOT / "models/Qwen4-35B-A3B-4bit")
    args = p.parse_args()
    if args.engine == "compare":
        compare(args.out)
    else:
        capture(args.engine, args.out, args.model)


if __name__ == "__main__":
    main()
