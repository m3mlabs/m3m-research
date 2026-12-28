"""Tie every review-time summary and query to the old study, including repeated readings."""

import argparse
from datetime import datetime, timezone

from late_frame import frozen, views
from local_window import lock, matched, original_count
from slate_checks import LABEL, checks, table
from slate_design import CAP, VISIBLE, signature
from slate_orders import WEIGHTS, digest
from slate_rank import conditional
from verify import records


def author_row(p, w, prior):
    assert w["plan"] == signature(p) and w["head"] == p["head"] and w["id"] == p["id"]
    assert w["earlier"] == prior["note"]
    for field in ("note", "shown", "new_hash", "previous_hash"):
        digest(w[field])
    assert (
        0
        <= w["common"]
        <= min(w["new"], w["previous"])
        <= max(w["new"], w["previous"])
        <= w["distinct"]
    )
    assert 0 < w["length"] <= 256 and 0 <= w["visible"] <= VISIBLE and w["words"] >= 0
    if w["note"] == w["earlier"]:
        assert (
            w["new_hash"] == w["previous_hash"] and w["shown"] == prior["forms"]["note"]["digest"]
        )
    assert (w["new_hash"] == w["previous_hash"]) == (w["common"] == w["new"] == w["previous"])
    m = w["metrics"]
    assert m["prompt"] == m["prefill"] == p["tokens"] and m["input_hash"] == p["input"]
    assert 0 < m["generated"] <= CAP and m["reason_tokens"] == 0
    assert m["finish"] == "stop" or (m["finish"] == "token_cap" and m["generated"] == CAP)
    assert 0 <= m["time_to_first"] <= m["seconds"] and m["peak_gb"] > 0
    assert type(w["cut"]) is bool
    return dict(
        id=p["id"],
        seq=p["seq"],
        arm="author",
        copy=p["slot"],
        head=p["head"],
        model=LABEL,
        input=m["prompt"],
        output=m["generated"],
        finish=m["finish"],
        seconds=m["seconds"],
        visible=w["visible"],
        cut=int(w["cut"]),
        same=int(w["note"] == w["earlier"]),
        echo=w["new"],
        prior_echo=w["previous"],
        both=w["common"],
        receipt=w["receipt"],
        response=w["response"],
    )


def read_row(task, code, r, notes):
    again = code == "repeat"
    which = "note0" if again else code
    m = r["meta"]
    assert m["seq"] == task["seq"] and m["id"] == task["id"] and m["trial"] == which
    assert r["repeat"] == again and r["response"] == signature(r["result"])
    assert m["weights"] == WEIGHTS and m["digits"] == list(range(16, 21))
    assert m["order"] == (task["order"] if which == "note0" else task["order"][::-1])
    assert m["lengths"] == [notes[v]["length"] for v in m["order"]]
    assert m["options"] == [notes[v]["shown"] for v in m["order"]]
    digest(m["request"])
    digest(m["input"])
    assert 0 < m["tokens"] <= 6144 and r["elapsed"] >= 0
    return dict(
        id=task["id"],
        arm="read",
        copy="repeat" if again else which[-1],
        seq=task["seq"],
        model=LABEL,
        input=m["tokens"],
        output=0,
        seconds=r["elapsed"],
        mass=round(conditional(r["result"])[0], 9),
        receipt=r["receipt"],
        response=r["response"],
    )


def inspect(events, writers, readers, plan, older):
    w = []
    r = []
    compared = []
    observed = {}
    times = []
    finished = False
    for job in events:
        notes = {}
        for j, head in enumerate(job["order"]):
            if len(w) >= len(writers):
                finished = True
                break
            row = writers[len(w)]
            matched(
                "late_writer",
                len(w) + 1,
                datetime.fromtimestamp(row["started"], timezone.utc),
                j == 0,
                lock(),
            )
            task = plan[len(w)]
            assert task["head"] == head and task["id"] == job["id"]
            w.append(author_row(task, row, older[head]))
            checks(row)
            times.append(row["started"])
            notes[head] = row
        if finished:
            break
        for code in views(job):
            if len(r) >= len(readers):
                finished = True
                break
            row = readers[len(r)]
            checks(row)
            times.append(row["started"])
            r.append(read_row(job, code, row, notes))
            k = job["id"]
            observed[k, code] = row
            if code == "repeat":
                before = observed[k, "note0"]
                assert before["meta"] == row["meta"]
                compared.append(
                    dict(
                        id=k,
                        identical=before["result"] == row["result"],
                        same=before["result"]["p"].index(max(before["result"]["p"]))
                        == row["result"]["p"].index(max(row["result"]["p"])),
                    )
                )
        if finished:
            break
    assert times == sorted(times)
    assert len(w) == len(writers) <= 3030 and len(r) == len(readers) <= 1236
    assert len({x["receipt"] for x in w + r}) == len(times)
    return w, r, observed, compared


def emit(write, original=False):
    events, _, _, plan = frozen()
    prior = {d["head"]: d for d in records("slate-writes")}
    authors, readers = records("late-writes"), records("late-reads")
    if original:
        assert not write
        authors = authors[: original_count("late_writer", len(authors))]
        readers = readers[: original_count("late_reader", len(readers))]
    w, r, observed, compared = inspect(events, authors, readers, plan, prior)
    if w and not original:
        table("late_writer-sessions", w, write)
    if r and not original:
        table("late_reader-sessions", r, write)
    print("Checked review-time summaries", len(w), "reader calls", len(r), "repeats", len(compared))
    return w, r, observed, compared


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--inputs", action="store_true")
    p.add_argument("--write", action="store_true")
    a = p.parse_args()
    if a.inputs:
        print(len(frozen()[-1]), "review-time writer prompts")
    else:
        emit(a.write)
