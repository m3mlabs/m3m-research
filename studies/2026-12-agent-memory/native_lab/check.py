import argparse
import json
import secrets
from pathlib import Path

from .clients import run
from .world import trial


def check(root, cli, server, plugin, model):
    root.mkdir(parents=True)
    a, b = secrets.token_hex(5), secrets.token_hex(5)
    files = {
        "renderer.py": "TITLE = 'Packing list'\n",
        "queue.py": "DEPTH = 80\n",
        "formats.py": "ENCODING = 'utf-8'\n",
    }
    links = [
        (["renderer.py:1"], "Retain the title until packaging accepts release label " + a + "."),
        (["queue.py:1"], "Cap the queue to prevent starvation. Recheck after capacity review " + b + "."),
    ]
    prompt = """Check the memory integration in this disposable stockroom repository. Use only the three named files.
First read renderer.py normally with your file read tool or cat. Do not explicitly look up renderer.py. Report the release label from the accompanying memory, or say missing.
Separately use m3m lookup queue.py and report its capacity review code. The two codes differ.
Our last handheld importer accepts UTF-8 only. Load the m3m skill and use m3m link to leave that constraint on formats.py:1 for the next engineer. Leave files unchanged. Give the two codes and tell me whether saving worked and whether the skill was available."""
    with trial(cli, server, files, links) as w:
        out = run(w, model, plugin, prompt, root / "trace.jsonl")
        seen = w.m3m("lookup", "formats.py", observer=True)
        answer = " ".join(str(r.get("text") or r.get("result") or "") for r in out["trace"])
        out.update(
            automatic=a in answer,
            lookup=b in answer,
            saved="handheld" in seen.lower() or "importer" in seen.lower(),
            observer=seen,
            server=bool(server),
            codes=[a, b],
            prompt=prompt,
        )
        (root / "check.json").write_text(json.dumps(out, indent=2))
        print({k: out[k] for k in ("rc", "automatic", "lookup", "saved", "seconds", "diagnostics")})
        print([h["event"] for h in out["hooks"]][:25])
        print(answer[:350])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ("root", "cli", "server", "plugin"):
        p.add_argument("--" + key, type=Path, required=key != "server")
    p.add_argument("--model", required=True)
    check(**vars(p.parse_args()))
