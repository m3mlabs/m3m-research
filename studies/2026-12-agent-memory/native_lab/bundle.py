"""Build and verify the frozen 2026-12 native experiment. Offline verification never runs agent code."""

import argparse
import csv
import hashlib
import io
import json
import re
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from .carry import ORDER, REQUEST, audit_key, carry_tag, span
from .clarify import SEQUENCE, SUFFIX, signature
from .clients import MODELS
from .evidence import conversation, project
from .measure import metrics, outcome
from .run import inputs, tag
from .tasks import schedule, snapshot

MODE_ORDER = ("luna", "sol", "astra", "haiku", "sonnet", "opus")
FILES = Path(__file__).resolve().parent.parent / "results"
FINGERPRINTS = {
    "wave": "0ed711699398",
    "branch": "7559c4c66c25",
    "carry": "96ed0731f955",
    "clarify": "5bab7b886242",
}
VERSIONS = {
    "codex": "0.179.0",
    "claude_code": "2.1.353",
    "effort": "medium",
    "python": "3.12.14",
    "ripgrep": "16.0.0",
    "git": "2.54.0",
    "m3m": "0.1.2",
    "source": "936837bca5d8fd777d70e27ebbf4fd8cfefc68ef",
    "context_sha256": "075b3a1a17d97caa73cca58dd99e440cff35f14869b5bbf72b3e48fe58a970ec",
    "skill_sha256": "d52e4697a69554ffb5c8ba6e12c27a378773dcfe9ecb1ee1ec2024905c3a4746",
    "engine_sha256": "86ba4345d3ccda6f333b7530af44d31f4005de2d1de698447d4605ae70c13be3",
    "server_sha256": "e2664d1f1bf9e54e81ea0492663675add8206006e3f70973e2dc7bec23f66011",
}


def require(test, msg):
    if not test:
        raise ValueError(msg)


def index():
    for phase, models in [("branch", MODE_ORDER), ("wave", ("sol", "sonnet"))]:
        for model in models:
            for n, case in enumerate(dict(schedule(MODELS))[model], 1):
                yield phase, model, case, None, None, n
    for model, sequence in ORDER.items():
        for n, (case, author) in enumerate(sequence, 1):
            yield "carry", model, case, author, None, n
    for model, sequence in SEQUENCE.items():
        for n, (case, wording) in enumerate(sequence, 1):
            yield "clarify", model, case, None, wording, n


def preflight(file):
    data = json.loads(file.read_text())
    model = file.parent.name.split("-")[0]
    usage = conversation(dict(data, model=model, requested=MODELS[model]))
    response = usage.pop("answer")
    matches = [c in response for c in data["codes"]]
    return dict(
        id=file.parent.name,
        model=model,
        server=data["server"],
        automatic=matches[0],
        lookup=matches[1],
        saved=data["saved"],
        **usage,
    )


def collect(raw):
    rows = []
    for phase, model, case, donor, wording, n in index():
        name = f"{case}-{donor or wording}" if donor or wording else case
        record = project(raw / phase / model / name / "run.json")
        rows.append(dict(phase=phase, order=n, **record))
    return dict(
        versions=VERSIONS,
        integrations=[preflight(f) for f in sorted(raw.glob("*-*/check.json"))],
        replicas=json.loads((raw / "replicas.json").read_text()),
        rows=rows,
    )


def encode(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()


def write(path, bundle):
    data = encode(bundle)
    with ZipFile(path, "w") as z:
        for name, body in [
            ("observations.json", data),
            ("sha256.txt", hashlib.sha256(data).hexdigest().encode()),
        ]:
            entry = ZipInfo(name, (2026, 12, 21, 0, 0, 0))
            entry.compress_type = ZIP_DEFLATED
            z.writestr(entry, body)


def read(path=FILES / "native.zip"):
    with ZipFile(path) as z:
        content = z.read("observations.json")
        require(hashlib.sha256(content).hexdigest() == z.read("sha256.txt").decode(), "Archive checksum")
    return json.loads(content)


def validate(bundle):
    require(bundle["versions"] == VERSIONS, "Metadata mismatch")
    require(
        tag(inputs()) == FINGERPRINTS["branch"]
        and carry_tag() == FINGERPRINTS["carry"]
        and signature() == FINGERPRINTS["clarify"],
        "Study source changed",
    )
    require(len(bundle["integrations"]) == 6 and len(bundle["replicas"]) == 12, "Missing probes")
    require(
        not re.search(
            r"/Users/|/var/folders/|m3m-case-|rate_limit_info|toolu_|Bearer\s+|sk-[A-Za-z0-9_]{18}",
            encode(bundle).decode(),
        ),
        "Unredacted local or account data",
    )
    require(len(bundle["rows"]) == len(list(index())), "Incomplete schedule")
    writers = {}
    heads = {}
    for r, expected in zip(bundle["rows"], index(), strict=True):
        phase, model, case, donor, wording, n = expected
        require(
            [r[k] for k in ("phase", "model", "case", "donor", "wording", "order")] == list(expected),
            "Unexpected assignment",
        )
        require(r["branch"] == ("main" if phase == "wave" else "ops/july"), "Checkout changed")
        require(
            r["fingerprint"] == FINGERPRINTS[phase] and r["requested"] == MODELS[model],
            "Configuration changed",
        )
        require(not r["overage"] and r["input"] >= r["cache_read"] and r["output"] > 0, "Usage mismatch")
        require(r["tools"] and r["answer"] and not r["warnings"], "Review incomplete session")
        require(
            r["head"] == heads.setdefault(case == "printer_change", r["head"]),
            "Unexpected starting revision",
        )
        if donor:
            prior = writers[donor, case]
            require(not prior["changed"] and prior["head"] == r["head"], "Writer changed code")
            require(
                r["prompt"] == REQUEST[case] and audit_key(prior["after"]) == audit_key(r["before"]),
                "Incorrect handoff",
            )
        else:
            _, links, prompt = snapshot(case)
            require(r["prompt"] == prompt + (SUFFIX if wording == "allow" else ""), "Different prompt")
            # The engine clipped the background tote range to the end of the file in every trial.
            shortened = {"dock/labels.py:17-22": "dock/labels.py:17-21"}
            wanted = sorted(
                (reason, sorted(shortened.get(k, k) for k in spans)) for spans, reason in links
            )
            actual = sorted((entry["reason"], sorted(map(span, entry["spans"]))) for entry in r["before"])
            require(actual == wanted, "Seed facts or matched anchors changed")
        if phase == "branch":
            writers[model, case] = r
        if "passed" in r["checks"]:
            require(
                r["checks"]["passed"] == all(v is True for k, v in r["checks"].items() if k != "passed"),
                "Wrong verdict",
            )
        else:
            require(r["checks"]["scope"] == (not r["changed"]), "Review scope changed")


def scored(bundle):
    reviews = json.loads(Path(__file__).with_name("reviews.json").read_text())
    for r in bundle["rows"]:
        group = r["wording"] or r["phase"]
        review = {} if "passed" in r["checks"] else reviews[r["case"]][group + "/" + r["model"]]
        yield dict(**r, review=review, passed=outcome(r, review), metrics=metrics(r))


def table(bundle):
    output = io.StringIO()
    writer = None
    for r in scored(bundle):
        row = {
            k: r[k]
            for k in [
                "phase",
                "model",
                "requested",
                "order",
                "case",
                "donor",
                "wording",
                "passed",
                "input",
                "cache_read",
                "cache_write",
                "output",
                "api_estimate_usd",
                "overage",
                "calls",
                "seconds",
                "head",
                "fingerprint",
            ]
        }
        row.update(r["metrics"])
        row.update(
            {
                k: r["extra"].get(k)
                for k in [
                    "authored_pass",
                    "authored_count",
                    "detects_baseline",
                    "padded_value",
                    "detects_regression",
                ]
            }
        )
        if writer is None:
            writer = csv.DictWriter(output, fieldnames=list(row), lineterminator="\n")
            writer.writeheader()
        writer.writerow(row)
    return output.getvalue()


def regrade(bundle):
    from .grade import followup, grade, sensitivity

    for r in bundle["rows"]:
        case, delta = r["case"], r["changed"]
        if r["donor"]:
            check, extra = followup(case, delta)
        else:
            check, extra = grade(case, delta), sensitivity(case, delta)
        require((r["checks"], r["extra"]) == (check, extra), f"Behavior changed for {r['model']} {case}")


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--raw",
        type=Path,
        help="Root containing wave, branch, carry, integration checks and replicas.json",
    )
    p.add_argument("--out", type=Path, default=FILES)
    p.add_argument(
        "--regrade",
        action="store_true",
        help="Also run the archived Python submissions in a macOS sandbox",
    )
    args = p.parse_args()
    archive = args.out / "native.zip"
    csv_path = args.out / "native.csv"
    if args.raw:
        bundle = collect(args.raw)
        validate(bundle)
        args.out.mkdir(exist_ok=True, parents=True)
        write(archive, bundle)
        csv_path.write_text(table(bundle))
    bundle = read(archive)
    validate(bundle)
    require(table(bundle) == csv_path.read_text(), "Stale CSV")
    if args.regrade:
        regrade(bundle)
    print(
        "Verified",
        len(bundle["rows"]),
        "agent sessions,",
        len(bundle["integrations"]),
        "integration probes and",
        len(bundle["replicas"]),
        "replica checks",
    )


if __name__ == "__main__":
    main()
