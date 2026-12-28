"""Associate each next-token record with the planned input, exact order and candidate notes."""

import argparse
import csv
import io
import json
from collections import Counter
from datetime import datetime, timezone

if __package__:
    from .citation_frame import histories, sha
    from .slate_design import ARMS, CAP, VISIBLE, signature
    from .slate_orders import WEIGHTS, digest, schedules
    from .slate_rank import conditional
    from .slate_support import ratings
    from .threads import check
    from .verify import records
else:
    from citation_frame import histories, sha
    from slate_design import ARMS, CAP, VISIBLE, signature
    from slate_orders import WEIGHTS, digest, schedules
    from slate_rank import conditional
    from slate_support import ratings
    from threads import check
    from verify import records


STOP = datetime(2026, 12, 24, 17, 45, tzinfo=timezone.utc).timestamp()
LABEL = "Qwen4-35B-A3B-4bit"


def table(name, entries, write):
    out = io.StringIO()
    cols = list(dict.fromkeys(k for d in entries for k in d))
    w = csv.DictWriter(out, fieldnames=cols, lineterminator="\n")
    w.writeheader()
    w.writerows(entries)
    check(name + ".csv", out.getvalue(), write)


def checks(record):
    for name in ("receipt", "response"):
        digest(record[name])
    assert record["started"] > 0


def writer_log(plans, ix, views):
    w = records("slate-writes")
    assert [v["head"] for v in w] == list(plans)
    for i, v in enumerate(w, 1):
        head = v["head"]
        p = ix[head]
        assert v["plan"] == signature(plans[head])
        checks(v)
        digest(v["note"])
        m = v["metrics"]
        assert m["prompt"] == m["prefill"] == p["tokens"] and m["input_hash"] == p["input"]
        assert m["reason_tokens"] == 0 and 0 < m["generated"] <= CAP
        assert m["finish"] == "stop" or (m["finish"] == "token_cap" and m["generated"] == CAP)
        assert (0 <= m["time_to_first"] <= m["seconds"]) and m["peak_gb"] > 0
        assert 0 <= v["visible"] <= VISIBLE and 0 <= v["words"] <= v["chars"]
        assert type(v["cut"]) is bool
        if not v["chars"]:
            assert v["visible"] == 0 and v["note"] == sha("") and not v["cut"]
            assert v["forms"]["source"] == v["forms"]["both"]
        assert set(v["forms"]) == {"header", *ARMS}
        for k, d in v["forms"].items():
            digest(d["digest"])
            assert 0 < d["tokens"] <= 850
            if (head, k) in views:
                assert d["digest"] == views[head, k]["text"]
        yield dict(
            id=head,
            arm="author",
            copy="",
            seq=i,
            model=LABEL,
            input=m["prompt"],
            output=m["generated"],
            finish=m["finish"],
            seconds=m["seconds"],
            visible=v["visible"],
            clipped=int(v["cut"]),
            words=v["words"],
            receipt=v["receipt"],
            response=v["response"],
        )


def reader_log(queue, ix, sheets, note):
    seen = set()
    events = {r["project"]: r["events"] for r in histories()}
    seen_queries = {}
    for j in queue:
        case = j["id"]
        s = sheets[case]
        assert s["project"] == j["project"]
        choices = s["candidates"]
        assert set(j["order"]) == {c["head"] for c in choices}
        e = events[j["project"]]
        for a in [*choices, s["query"]]:
            assert e[a["pos"]][:2] == [a["head"], a["date"]]
        assert s["disordered"] == sum(v["date"] >= s["query"]["date"] for v in choices)
        assert choices[s["original"] - 1]["head"] == s["older"]
        for key in j["order"]:
            if key not in seen:
                seen.add(key)
                yield ("writer", key, note[key])
        for code in j["trials"] + (["repeat"] if j["repeat"] else []):
            yield ("reader", code, (j, s, e, seen_queries))
    assert set(note) == seen


def confirm(r, code, task, ix, note):
    j, s, events, seen = task
    k = j["id"]
    checks(r)
    again = code == "repeat"
    trial = j["repeat"] if again else code
    m = r["meta"]
    assert m["id"] == k and m["seq"] == j["seq"] and m["trial"] == trial
    assert r["repeat"] == again and r["elapsed"] >= 0
    assert m["digits"] == list(range(16, 21)) and m["weights"] == WEIGHTS
    assert 0 < m["tokens"] <= 6144 and m["order"] == (
        j["order"] if trial[-1] == "0" else j["order"][::-1]
    )
    options = [note[rev]["forms"][trial[:-1]] for rev in m["order"]]
    assert m["options"] == [v["digest"] for v in options]
    assert m["lengths"] == [v["tokens"] for v in options]
    digest(m["request"])
    digest(m["input"])
    assert r["response"] == signature(r["result"])
    mass, _ = conditional(r["result"])
    d = r["marker"]
    assert d == seen.setdefault(k, d)
    assert ix[k]["pieces"]["query"]["digest"] == d["query"]
    assert d["prefix"] == 0 or 7 <= d["prefix"] <= 40
    pos = s["candidates"][s["original"] - 1]["pos"]
    assert set(d["numbers"]) <= set(events[pos][2])
    return dict(
        id=k,
        arm=trial[:-1],
        copy="repeat" if again else trial[-1],
        seq=j["seq"],
        model=LABEL,
        input=m["tokens"],
        output=0,
        seconds=r["elapsed"],
        mass=round(mass, 9),
        receipt=r["receipt"],
        response=r["response"],
    )


def validate():
    v = ratings()[1]
    queue, ix, w = schedules()
    writers = list(writer_log(w, ix, v))
    notes = {d["head"]: d for d in records("slate-writes")}
    sheets = {s["id"]: s for s in records("slates")}
    records_ = records("slate-reads")
    assert len(writers) == len(notes) == 2409 and len(records_) == 4872
    it = iter(records_)
    checks_ = {}
    logged = []
    times = []
    prior = 0
    current = 0
    new_group = False
    for t, code, d in reader_log(queue, ix, sheets, notes):
        if t == "writer":
            r = d
        else:
            r = next(it)
            z = confirm(r, code, d, ix, notes)
            logged.append(z)
            prior = current
            current = z["seq"]
            assert current - prior in (0, 1)
            if current != prior and not new_group:
                assert r["started"] < STOP
            new_group = False
            checks_[z["id"], code] = r
        assert not times or times[-1] <= r["started"]
        if t == "writer":
            if not times or not new_group:
                assert r["started"] < STOP
            new_group = True
        times.append(r["started"])
    assert len(checks_) == len(logged) == len(records_) and len(times) == 7281
    assert len(set(d["receipt"] for d in logged + writers)) == len(times)
    repetitions = []
    for j in queue:
        if j["repeat"]:
            before = checks_[j["id"], j["repeat"]]
            after = checks_[j["id"], "repeat"]
            assert before["meta"] == after["meta"] and before["marker"] == after["marker"]
            a, b = [conditional(r["result"])[1] for r in (before, after)]
            repetitions.append(
                dict(
                    id=j["id"],
                    same=before["result"] == after["result"],
                    first=a.index(max(a)) == b.index(max(b)),
                    maximum=max(abs(x - y) for x, y in zip(a, b)),
                )
            )
    assert len(repetitions) == 24
    return checks_, writers, logged, repetitions


def emit(write):
    _, authors, readers, repeats = validate()
    table("slate_writer-sessions", authors, write)
    table("slate_reader-sessions", readers, write)
    check("slate-repeats.json", json.dumps(repeats, sort_keys=True, indent=2) + "\n", write)
    print("Writers", len(authors), Counter(r["finish"] for r in authors))
    print("Readers", len(readers), "identical repeats", sum(int(r["same"]) for r in repeats))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--write", action="store_true")
    emit(p.parse_args().write)
