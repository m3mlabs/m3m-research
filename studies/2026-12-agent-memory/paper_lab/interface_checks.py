"""Re-test historical examples with two consistent or inconsistent public spellings."""

import argparse
import io
import json
import subprocess
import tarfile
import tempfile
from collections import Counter
from pathlib import Path

from field_lab.history import git
from replay_lab.controls import judge, restricted

from .adjudicate import CHECK
from .effects import DEST, lines_of
from .interfaces import sections, substitute
from .real import population, runtime
from .score import get, lines
from .survival import check_env, labels


def candidate(item, args, names, together):
    venv, tree, module, files = args
    outputs = []
    with tempfile.TemporaryDirectory() as d:
        root = Path(d).resolve()
        with tarfile.open(fileobj=io.BytesIO(tree)) as stream:
            stream.extractall(root, filter="data")
        for key in ("test_patch", "patch"):
            patch = item["spec"][key]
            git(root, "apply", "--no-index", "--whitespace=nowarn", "-", data=patch.encode())
            if key == "patch" or together:
                count = Counter()
                for rel, _ in sections(patch):
                    path = root / rel
                    assert path.is_file() and path.resolve() == path and path.is_relative_to(root)
                    new, changed = substitute(path.read_text(), names)
                    path.write_text(new)
                    count.update(changed)
                assert set(count) == set(names)
                outputs.append(dict(patch=key, replacements=dict(count)))
        try:
            result = restricted(venv.resolve(), root, CHECK, module, *files, timeout=200)
        except subprocess.TimeoutExpired:
            return outputs, dict(error="timeout")
        if b"sandbox-exec:" in result.stderr:
            raise ValueError("Sandbox unavailable")
        if result.returncode or b"\n__OUTCOME__" not in result.stdout:
            return outputs, dict(error="runtime", status=result.returncode)
        record = json.loads(result.stdout.rsplit(b"\n__OUTCOME__", 1)[1])
        if record["exit"] not in (0, 1):
            return outputs, dict(error="collection", status=record["exit"])
        return outputs, record


def main(folder, real):
    items = population()
    check_env(folder)
    audit = []
    for row in lines_of("interface-history"):
        if not row["absent"]:
            continue
        k = row["id"]
        case = items[k]
        args = runtime(case, folder)
        spec = case["spec"]
        proof = get(real / "proof" / (k + ".json"))
        assert judge(spec, proof["before"], proof["after"])["status"] == "reproduced"
        trials = []
        changed = set(spec["FAIL_TO_PASS"])
        passing = set(spec["PASS_TO_PASS"])
        ok = True
        for j in (0, 1):
            for same in (False, True):
                replacement, obs = candidate(case, args, row["absent"], same)
                verdict = judge(spec, proof["before"], obs)
                if same:
                    ok &= verdict["status"] == "reproduced"
                else:
                    changed.intersection_update(labels(obs, "failed"))
                    ok &= passing <= labels(obs, "passed")
                print(k, j, same, verdict["status"], len(changed), flush=True)
                trials.append(
                    dict(
                        repeat=j,
                        renamed_tests=same,
                        counts=replacement,
                        record=obs,
                        verdict=verdict,
                    )
                )
        audit.append(
            dict(
                id=k,
                terms=row["absent"],
                trials=trials,
                repeated_failures=sorted(changed),
                positive=bool(changed and ok),
            )
        )
    lines(DEST / "interface-test.jsonl", audit)
    print("Sensitive", sum(r["positive"] for r in audit), "of", len(audit))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--envs", type=Path, required=True)
    p.add_argument("--real", type=Path, required=True)
    a = p.parse_args()
    main(a.envs.resolve(), a.real.resolve())
