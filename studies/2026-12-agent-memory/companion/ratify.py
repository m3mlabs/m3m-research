"""The same displayed text, judged against one policy at a time."""

import json

from review.ratify_frame import PAIRS, frame, packet, validate

FLAGS = ("form", "wrong", "resolved", "delayed", "future_wrong", "unstable", "output")


def show(lines, contents, read):
    cases = frame()
    keys = {d["id"]: d for d in lines("ratify-checks")}
    jobs = {}
    for d in lines("ratify-packets"):
        k = d["id"]
        validate(cases[k], d)
        key = keys[k]
        j = key["amended"]
        n = next(i for i, (a, b) in enumerate(zip(key["original"], key["after"])) if a[j] != b[j])
        example = {label: key[label][n] for label in ("inputs", "original", "after")}
        jobs[k] = dict(
            id=k,
            name=d["account"][0],
            domain=d["domain"],
            amended=j,
            request=packet(d, "missing")[1]["content"].rsplit("\n", 1)[0],
            text=d["proposed"],
            source="\n".join(d["expired"]).strip(),
            test=example,
        )
    assert len(jobs) == 192
    models = {}
    for label in ("qwen", "opus"):
        prefix = "ratify-" + label
        receipt = contents(prefix + "-results")
        answers = read(prefix + "-sessions") if receipt["calls"] else []
        assert len(answers) == receipt["calls"]
        models[label] = receipt
        for r in answers:
            k, a = r["id"], r["arm"]
            assert keys[k]["packets"][a] == r["request_hash"]
            assert a not in jobs[k].setdefault(label, {})
            jobs[k][label][a] = dict(
                status=r["status"], **{field: int(r[field]) for field in FLAGS}
            )
        for a, b in PAIRS:
            paired = [r[label] for r in jobs.values() if {a, b} <= r.get(label, {}).keys()]
            for metric in ("resolved", "delayed"):
                summary = receipt["contrasts"][a][metric]
                assert len(paired) == summary["complete"]
                cells = {}
                for x in paired:
                    code = str(x[b][metric]) + str(x[a][metric])
                    cells[code] = cells.get(code, 0) + 1
                assert cells == summary["cells"]
    obj = dict(jobs=list(jobs.values()), models=models)
    json.dumps(obj, allow_nan=False)
    return obj
