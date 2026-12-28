"""Publish the tiny response tables behind the native grades for offline review."""

import dataclasses
import json

from paper_lab.design import ROOT, plan
from paper_lab.intake import probes as intake
from paper_lab.policies import FIELDS, probes
from paper_lab.score import stable


def main():
    lookup = {domain: [dataclasses.asdict(f) for f in fields] for domain, fields in FIELDS.items()}
    samples = {}
    validation = {}
    for c in plan():
        domain = c["domain"]
        key, schema = c["id"], lookup[domain]
        samples[key], truth = probes(c)
        for obs, answers in zip(samples[key], truth, strict=True):
            for s, pair in zip(schema, answers, strict=True):
                i = s["inputs"].index(obs[s["source"]])
                assert pair == [values[i] for values in s["results"]]
        sequence = list(intake(c))
        assert validation.setdefault(domain, sequence) == sequence
    obj = dict(fields=lookup, records=samples, validators=validation)
    stable(
        ROOT / "paper/behavior-key.json",
        json.dumps(obj, sort_keys=True, separators=(",", ":")) + "\n",
    )
    print(len(lookup), "domains", len(samples), "assignment samples")


if __name__ == "__main__":
    main()
