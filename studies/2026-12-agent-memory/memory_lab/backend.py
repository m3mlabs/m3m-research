"""Text-only Qwen4 inference from a pinned local MLX checkpoint."""

import json
import os
import time
from hashlib import sha256
from pathlib import Path

from .agent import MAX_CONTEXT

MAX_PREFILL = 6144

os.environ.update(
    HF_HUB_OFFLINE="1", HF_HUB_DISABLE_TELEMETRY="1", TOKENIZERS_PARALLELISM="false", DO_NOT_TRACK="1"
)


def verify(folder, full=False):
    manifest = json.loads((Path(__file__).resolve().parents[1] / "checkpoint.json").read_text())
    if manifest["id"] != "mlx-community/Qwen4-35B-A3B-4bit":
        raise ValueError("Wrong model")
    for file in manifest["siblings"]:
        path = folder / file["rfilename"]
        if path.stat().st_size != file["size"]:
            raise ValueError(f"Incomplete {path.name}")
        if full and "lfs" in file:
            digest = sha256()
            with path.open("rb") as stream:
                for chunk in iter(lambda: stream.read(8 * 1024 * 1024), b""):
                    digest.update(chunk)
            if digest.hexdigest() != file["lfs"]["sha256"]:
                raise ValueError(f"Weight hash mismatch {path.name}")
            print(f"Verified {path.name}", flush=True)
    return manifest["sha"]


class LocalQwen:
    def __init__(self, folder, effort="low"):
        import mlx.core as mx
        from mlx_vlm.generate import generate_step
        from mlx_vlm.utils import load_model
        from transformers import AutoTokenizer

        self.mx = mx
        self.step = generate_step
        self.effort = effort
        self.device = mx.device_info()
        mx.set_cache_limit(768 * 1024 * 1024)
        self.tokenizer = AutoTokenizer.from_pretrained(
            str(folder), local_files_only=True, trust_remote_code=False
        )
        self.stop = set(json.loads((folder / "generation_config.json").read_text())["eos_token_id"])
        self.model = load_model(folder, trust_remote_code=False)
        self.model.eval()
        print("MLX active GB", round(mx.get_active_memory() / 1e9, 2), "device", self.device, flush=True)

    def session(self):
        # The agent interface passes state explicitly. Rebuild the recurrent
        # and KV state from the whole transcript at each tool boundary.
        return None

    def new_cache(self):
        language = self.model.language_model
        language._position_ids = None
        language._rope_deltas = None
        return language.make_cache()

    def complete(self, state, messages, tools, seed, limit, *, probe=None):
        mx = self.mx
        tok = self.tokenizer
        rendered = tok.apply_chat_template(
            messages,
            tools=tools,
            tokenize=False,
            add_generation_prompt=True,
            reasoning_effort=self.effort,
        )
        ids = tok.encode(rendered, add_special_tokens=False)
        digest = sha256(rendered.encode()).hexdigest()
        if len(ids) >= MAX_CONTEXT or len(ids) > MAX_PREFILL:
            return "", dict(
                prompt=len(ids), prefill=0, generated=0, finish="context_cap", input_hash=digest
            )
        arr = mx.array([ids], dtype=mx.int32)
        cache = self.new_cache()
        out = []
        limit = min(limit, MAX_CONTEXT - len(ids))
        started = time.monotonic()
        first = started
        mx.random.seed(seed)
        stream = self.step(
            arr,
            self.model,
            None,
            None,
            max_tokens=limit,
            temperature=1.0,
            top_k=20,
            top_p=0.95,
            prompt_cache=cache,
            prefill_step_size=None,
            seed=seed,
        )
        for token, logprobs in stream:
            if not out:
                first = time.monotonic()
                if probe is not None:
                    probe.append(mx.softmax(logprobs.astype(mx.float32)))
            out.append(token)
            if token in self.stop:
                break
        stream.close()
        elapsed = time.monotonic() - started
        stopped = bool(out) and out[-1] in self.stop
        raw = tok.decode(out[:-1] if stopped else out, skip_special_tokens=False)
        reason_count = 0
        if "</think>" in raw and self.effort != "off":
            reason_count = len(tok.encode(raw.partition("</think>")[0], add_special_tokens=False))
        meta = dict(
            prompt=len(ids),
            prefill=len(ids),
            generated=len(out),
            seconds=round(elapsed, 4),
            time_to_first=round(first - started, 4),
            reason_tokens=reason_count,
            peak_gb=round(mx.get_peak_memory() / 1e9, 3),
            input_hash=digest,
            finish="stop" if stopped else "token_cap",
        )
        return raw, meta

    def compare_prefill(self, messages, tools):
        """Compare first-token probability mass with an independent direct forward pass."""
        mx = self.mx
        distributions = []
        _, meta = self.complete(self.session(), messages, tools, 171, 1, probe=distributions)
        ids = self.tokenizer.apply_chat_template(
            messages,
            tools=tools,
            tokenize=True,
            add_generation_prompt=True,
            reasoning_effort=self.effort,
            return_dict=True,
        )["input_ids"]
        if len(ids) != meta["prefill"] or len(distributions) != 1:
            raise RuntimeError("Full transcript did not reach the model")
        x = mx.array([ids], dtype=mx.int32)
        expected = self.model.language_model(x, cache=self.new_cache(), logits_to_keep=1).logits
        reference = mx.softmax(expected[0, -1, :].astype(mx.float32))
        distance = mx.sum(mx.abs(distributions[0] - reference)).item() / 2
        print(
            "Full prefill",
            len(ids),
            "direct next-token TV",
            round(distance, 6),
            "peak GB",
            meta["peak_gb"],
            flush=True,
        )
        if not distance < 0.001:
            raise RuntimeError("Generation differs from the direct language model")
        return distance
