"""Contrast historical fixes on the three source-opportunity leads, without agent answers."""

import argparse
import io
import json
import tarfile
import tempfile
from decimal import Decimal, localcontext
from pathlib import Path

from replay_lab.controls import restricted

from .adjudicate import calibration, identifier, test
from .collect import write
from .design import ROOT
from .gate import permit
from .omissions import summarize
from .real import population, runtime
from .represent import historical_files
from .score import get, lines, table
from .survival import check_env

SCHEMA = "s-knibbs__dataclasses-jsonschema-92"
PRECISION = "mpmath__mpmath-847"
PRINTING = "sympy__sympy-27510"
FOCUS = {
    SCHEMA: "dataclasses_jsonschema/__init__.py",
    PRECISION: "mpmath/ctx_mp_python.py",
    PRINTING: "sympy/printing/precedence.py",
}
SETUP = """
from pathlib import Path
import resource, sys, json, importlib
resource.setrlimit(resource.RLIMIT_FSIZE, (16*1024**2,16*1024**2))
resource.setrlimit(resource.RLIMIT_CPU, (40,40))
root = Path.cwd()
sys.path[:0] = [str(root)]
module = importlib.import_module(sys.argv[1])
assert Path(module.__file__).resolve().is_relative_to(root)
out = []
"""
CHECKS = {
    SCHEMA: """
from dataclasses import dataclass
from dataclasses_jsonschema import JsonSchemaMixin
@dataclass
class Plain(JsonSchemaMixin, discriminator="kind"):
    label: str
@dataclass
class Conflict(JsonSchemaMixin, discriminator="kind"):
    _discriminator_name: str
for model in (Plain, Conflict):
    payload = model("user").to_dict()
    out.append(payload)
""",
    PRECISION: """
from mpmath import mp
for prec in (53, 160):
    with mp.workprec(prec):
        out.append([format(mp.mpf(2**79+k) / 2**80, ".30%") for k in range(1,17)])
""",
}
FINISH = """
print("__RESULT__" + json.dumps(out, sort_keys=True))
"""


def variants(job, code):
    yield "accepted", code
    if job == SCHEMA:
        old = "__discriminator_name"
        for label, slot in (
            ("shared", "_discriminator_name"),
            ("unrelated", "_internal_type_tag_slot"),
        ):
            assert code.count(old) >= 10 and slot not in code.replace(old, "")
            yield label, code.replace(old, slot)
    if job == PRECISION:
        old = "_, _, (prec, _) = s._ctxdata"
        assert code.count(old) == 1
        for label, replacement in (("attribute", "prec = s.context.prec"), ("fixed", "prec = 53")):
            yield label, code.replace(old, replacement)
    if job == PRINTING:
        old = 'arg.precedence < PRECEDENCE["Mul"] for arg in item.args'
        assert code.count(old) == 1
        condition = (
            "(type(arg).__name__ in PRECEDENCE_FUNCTIONS or "
            "type(arg).__name__ in PRECEDENCE_VALUES) and "
        )
        yield "registered", code.replace(old, condition + old)


def reference():
    with localcontext() as ctx:
        ctx.prec = 140
        return [format(Decimal(2**79 + k) / Decimal(2**80), ".30%") for k in range(1, 17)]


def probe(args, key, code, *, submission=False):
    if key not in CHECKS:
        return None
    runtime_dir, archive, module, _ = args
    with tempfile.TemporaryDirectory(prefix="historical-fragment-") as d:
        root = Path(d).resolve()
        with tarfile.open(fileobj=io.BytesIO(archive)) as z:
            z.extractall(root, filter="data")
        for name, body in code.items():
            target = root / name
            assert permit(root, "Write", {"file_path": name}) and target.is_relative_to(root)
            assert target == target.resolve() and target.is_file()
            target.write_text(body)
        p = restricted(runtime_dir.resolve(), root, SETUP + CHECKS[key] + FINISH, module)
        if b"sandbox-exec:" in p.stderr:
            raise RuntimeError("Test isolation unavailable")
        if p.returncode or b"__RESULT__" not in p.stdout:
            if submission:
                markers = (
                    "TypeError",
                    "ValueError",
                    "KeyError",
                    "AttributeError",
                    "SyntaxError",
                    "ImportError",
                )
                error = next((key for key in markers if key.encode() in p.stderr), "unavailable")
                return dict(exit=p.returncode, err=error)
            return dict(exit=p.returncode, err=identifier(p.stderr.decode(errors="replace")))
        value = json.loads(p.stdout.rsplit(b"__RESULT__", 1)[1])
        assert len(value) == 2
        if submission:
            return value
        if key == SCHEMA:
            assert all(
                set(x).issubset({"label", "_discriminator_name", "kind", "user"})
                and set(x.values()).issubset({"Plain", "Conflict", "user"})
                for x in value
            )
        if key == PRECISION:
            assert all(
                len(sequence) == 16 and all(len(x) == 34 and x.endswith("%") for x in sequence)
                for sequence in value
            )
        return value


def run(folder, directory, out):
    items = population()
    check_env(folder)
    out.mkdir(exist_ok=True, parents=True)
    records, checks = [], []
    for job, file in FOCUS.items():
        item = items[job]
        _, base, after = historical_files(item)
        args = runtime(item, folder)
        pre, _ = calibration(directory, job, item, args)
        accepted = None
        assert pre
        for label, variant in variants(job, after[file]):
            files = after | {file: variant}
            signature = identifier(files)
            pairs = []
            for index in (1, 2):
                path = out / f"{job}.{label}.{index}.json"
                if not path.exists():
                    result = test(args, item, complete_files=files)
                    extra = probe(args, job, files)
                    write(path, dict(signature=signature, result=result, extra=extra))
                receipt = get(path)
                assert receipt["signature"] == signature
                pairs.append(receipt)
            assert pairs[0] == pairs[1], (job, label)
            result, extra = pairs[0]["result"], pairs[0]["extra"]
            if label == "accepted":
                accepted = result
            status = summarize(item, pre, result)
            record = dict(
                id=job,
                condition=label,
                source=item["meta"]["base"],
                file_set=signature,
                receipt_1=identifier(pairs[0]),
                receipt_2=identifier(pairs[1]),
                **status,
            )
            record["passed"] = sum(v == "passed" for v in result.get("outcomes", {}).values())
            record["failed"] = sum(v == "failed" for v in result.get("outcomes", {}).values())
            record["lost_vs_accepted"] = sum(
                v == "passed" and result.get("outcomes", {}).get(s) != "passed"
                for s, v in accepted["outcomes"].items()
            )
            if job == PRECISION:
                record["prior_lines"] = sum("_ctxdata" in x for x in base[file].splitlines())
            if extra is not None:
                assert not isinstance(extra, dict), extra
                checks.append(dict(id=job, condition=label, probe=extra))
                if job == SCHEMA:
                    record["plain"] = int(extra[0] == {"kind": "Plain", "label": "user"})
                    record["conflict"] = int(
                        extra[1] == {"kind": "Conflict", "_discriminator_name": "user"}
                    )
                else:
                    for bits, values in zip((53, 160), extra):
                        record[f"decimal_{bits}"] = sum(a == b for a, b in zip(values, reference()))
            print(job, label, status["status"], record["failed"], flush=True)
            records.append(record)
    table(ROOT / "paper/detail-checks.csv", records)
    lines(ROOT / "paper/detail-probes.jsonl", checks)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--envs", type=Path, required=True)
    parser.add_argument("--real", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    run(args.envs.resolve(), args.real.resolve(), args.out.resolve())
