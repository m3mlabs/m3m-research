"""Trace the documented choices in the two unmodified June parents."""

from field_lab.history import digest, show
from review.citation_frame import PAPER

from .django_nulls import FILE, FIX, JAN, JUN, REPO, read
from .score import lines


def find(rev):
    def hits(option):
        return show(
            REPO, "log", "--first-parent", "--format=%H", option, rev, "--", FILE
        ).splitlines()

    evidence = []
    for file, start, end, required in [
        ("docs/topics/db/queries.txt", 1052, 1067, [b"isnull", b"JSON", b"None"]),
        ("docs/ref/models/expressions.txt", 1134, 1135, [b"for_save", b"update"]),
        ("django/db/models/fields/json.py", 104, 119, [b"JSON", b"None"]),
        ("tests/composite_pk/test_filter.py", 1, 0, [b"test_filter_case_when("]),
        ("tests/queries/test_bulk_update.py", 1, 0, [b"test_json_field_sql_null("]),
        ("tests/expressions/tests.py", 1, 0, [b"test_update_jsonfield_case_when_key_is_null("]),
    ]:
        data = read(rev, file).splitlines(keepends=True)
        if not end:
            found = [k for k, line in enumerate(data, 1) if required[0] in line]
            assert len(found) <= 1
            if not found:
                evidence.append(dict(file=file, start=0, end=0, digest=digest(b"")))
                continue
            start = end = found[0]
        text = b"".join(data[start - 1 : end])
        assert all(s in text for s in required)
        evidence.append(dict(file=file, start=start, end=end, digest=digest(text)))
    target = show(REPO, "rev-parse", JAN)
    parent = show(REPO, "rev-parse", rev)
    # A change search on the documented flag and an informed query for the old positional argument.
    return dict(
        head=parent,
        earlier=target,
        evidence=evidence,
        general=hits("-Gfor_save"),
        informed=hits("-Squery, allow_joins, reuse, summarize, False"),
        between=int(show(REPO, "rev-list", "--count", "--first-parent", target + ".." + parent)),
    )


if __name__ == "__main__":
    rows = [find(r + "^") for r in [JUN, FIX]]
    print([([v["start"] for v in r["evidence"]], r["between"]) for r in rows])
    lines(PAPER / "django-evidence.jsonl", rows)
