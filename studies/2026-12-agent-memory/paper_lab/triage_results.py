"""Verification and paired statistics for J. 'source' denotes the complete dated thread."""

from statistics import mean

from .effects import DEST, bundle, costs, data, totals, write_summary
from .local import packets
from .packets import ARMS, tag
from .patch_records import checked, controls, stats
from .real import population
from .recheck import score_path
from .repair_results import unit
from .score import get, table
from .statistics import contrast
from .triage import enroll, inputs, memo, notes


def audit(folder, tok):
    pack, _ = packets(folder)
    queue, threads = enroll(pack, tok)
    items = population()
    authors = []
    readers = []
    for r in queue:
        k = r["id"]
        p = pack[k]
        thread = threads[k]
        raw = get(folder / "triage" / (k + ".author.json"))
        body = memo(tok, raw["visible"])
        assert raw["id"] == k and raw["note"] == body
        authors.append(
            dict(
                id=k,
                project=p["project"],
                origin=tag(thread),
                response=tag(raw["visible"]),
                memo=tag(body),
                count=r["count"],
                lead=r["opened"] - r["first"],
                age=r["opened"] - r["last"],
                source_tokens=r["tokens"],
                memo_tokens=len(tok.encode(body, add_special_tokens=False)),
                abstain=int(not body),
                **stats(tok, raw, notes(p["payload"], thread), "strong"),
            )
        )
        variants = inputs(p, thread, body)
        before, controls_seen = controls(folder, items[k])
        receipt = get(score_path(folder, "triage", k))
        assert receipt["id"] == k and receipt["calibration"] == [x["status"] for x in controls_seen]
        scores = {q["arm"]: q for q in receipt["scores"]}
        assert len(scores) == len(receipt["scores"]) == 3
        seen = {}
        for a in r["arms"]:
            content = variants[a]
            answer = get(folder / "triage" / f"{k}.0.{a}.json")
            sig = tag(content["payload"])
            if sig in seen:
                prior = seen[sig]
                assert answer == dict(prior, arm=a, reuse=prior["arm"])
            else:
                assert answer["reuse"] is None
            seen[sig] = answer
            row = checked(
                folder, "strong", content, r, scores[a], answer, tok, "", before, items[k]
            )
            row["note_input"] = tag(dict(archive="", summary=body, source=thread)[a])
            assert not row["patch"] or row["repeat_hash"]
            readers.append(row)
    assert len(readers) == 342
    table(DEST / "triage-writers.csv", authors)
    table(DEST / "triage-repairs.csv", readers)
    print("Verified", len(authors), "writers", len(readers), "readers")


def estimate(tasks, authors, a, b, alpha):
    effects = []
    spending = []
    for k, rows in tasks.items():
        w = authors[k]
        metrics, extra, payment = unit(rows, a, b)
        left, right = metrics["resolved"]
        a2, b2 = metrics["double"]
        effects.append(
            dict(
                id=k,
                project=w["project"],
                treatment=a,
                comparator=b,
                treatment_score=left,
                comparator_score=right,
                delta=left - right,
                confirmed=a2,
                control=b2,
                week=int(int(w["lead"]) >= 604800),
                multiple=int(int(w["count"]) > 1),
                longer=int(int(w["source_tokens"]) > 460),
                **extra,
            )
        )
        spending.append(payment)
    pairs = [(r["treatment_score"], r["comparator_score"]) for r in effects]
    result = contrast(pairs, alpha, groups=[r["project"] for r in effects])
    assert abs(result["sign_flip"] - result["mcnemar"]) < 1e-8
    splits = {}
    for column in ("week", "longer", "multiple", "project"):
        parts = {}
        for label, records in bundle(effects, lambda r: r[column]).items():
            values = [(x["treatment_score"], x["comparator_score"]) for x in records]
            parts[label] = (
                contrast(values) if len(values) > 1 else dict(n=1, mean=values[0][0] - values[0][1])
            )
        splits[column] = parts
    return dict(
        main=result,
        full_mix=contrast(pairs + [(0, 0)] * 53, alpha)["mean"],
        confirmed=contrast([(r["confirmed"], r["control"]) for r in effects], alpha),
        sensitivity=splits,
        cost=costs(spending),
        bounds={c: mean(x[c] for x in effects) for c in ("unknown_min", "unknown_max")},
    ), effects


def summarize():
    authors = {w["id"]: w for w in data("triage-writers")}
    original = {r["id"]: r for r in data("strong-repairs") if r["arm"] == "archive"}
    tasks = bundle(data("triage-repairs"), lambda r: r["id"])
    assert len(authors) == len(tasks) == 114 and authors.keys() == tasks.keys()
    fresh = {}
    changes = []
    for k, v in tasks.items():
        arms = {r["arm"]: r for r in v}
        assert set(arms) == set(ARMS) and len(v) == len(ARMS)
        fresh[k] = arms["archive"]
        assert fresh[k]["request"] == original[k]["request"]
        if len({q["resolved"] for q in v}) > 1:
            changes.append(k)
    repeated = contrast([(int(fresh[k]["resolved"]), int(original[k]["resolved"])) for k in fresh])
    primary = {}
    all_rows = []
    for t, c, alpha in [
        ("summary", "archive", 0.025),
        ("summary", "source", 0.025),
        ("source", "archive", 0.05),
    ]:
        out, rows = estimate(tasks, authors, t, c, alpha)
        primary[t + "_minus_" + c] = out
        all_rows.extend(rows)
        print(
            t,
            c,
            {k: round(out["main"][k], 4) for k in ("mean", "lower", "upper", "gained", "lost")},
        )
    report = dict(
        comparisons=primary,
        writers=totals(list(authors.values())),
        abstain=sum(int(w["abstain"]) for w in authors.values()),
        readers={
            a: totals([r for rows in tasks.values() for r in rows if r["arm"] == a]) for a in ARMS
        },
        repeated_base=repeated,
        discordant=changes,
    )
    table(DEST / "triage-effects.csv", all_rows)
    write_summary("triage-results", report)


if __name__ == "__main__":
    summarize()
