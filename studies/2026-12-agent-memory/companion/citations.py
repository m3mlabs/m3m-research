"""Present the assessed sample with one vote per later change."""

import re
from datetime import datetime, timezone

BASE = (
    "shared",
    "shared_code",
    "history",
    "nearby",
    "text",
    "fusion",
    "fresh",
    "priority",
    "within",
    "saved",
    "linked",
    "checked",
    "unknown",
    "pending",
    "returned",
    "rank_limit",
    "fresh_n",
    "pending_n",
    "returned_n",
    "fusion_n",
    "priority_n",
    "history_n",
    "nearby_n",
    "text_n",
)
EXTRA = (
    "patch",
    "four",
    "first",
    "four_up",
    "first_up",
    "shortened",
    "prior_short",
    "source_short",
)
READ = ("code_mark", "git_mark", "git_why", "code_why")
POINT = ("origin_code", "origin_note", "fate_code", "fate_note")
ALL = ("category", "explanation", "earlier", "later", "project")


def date(timestamp):
    return datetime.fromtimestamp(int(timestamp), timezone.utc).date().isoformat()


def join(read):
    def indexed(name):
        return {r["index"]: r for r in read(name) if r["index"] != "0"}

    table = indexed("citation-routes")
    patched = indexed("citation-patch-ranks")
    claims = indexed("cited-claims")
    windows = indexed("cited-access")
    assert len(table) == len(patched) == 768 and len(claims) == 471 and len(windows) == 60
    result = []
    for r in read("citation-readings"):
        i = r["index"]
        assert int(i) == len(result) + 1 and re.fullmatch(r"[\w.-]+/[\w.-]+", r["project"])
        assert all(re.fullmatch("[0-9a-f]{40}", r[k]) for k in ("earlier", "later"))
        src, patch = table.pop(i), patched.pop(i)
        claim, local = claims.pop(i, {}), windows.pop(i, {})
        for view in (src, patch, claim, local):
            if view:
                assert all(view[k] == r[k] for k in ("project", "earlier", "later"))
        assert src["group"] == r["category"] and src["grade"] == r["grade"]
        assert bool(local) == (claim.get("fate_code") in ("Q", "S"))
        fields = {k: r[k] for k in ALL}
        fields.update({k: int(src[k]) for k in BASE})
        fields.update({k: int(patch[k]) for k in EXTRA})
        fields.update({k + "_n": int(patch[k + "_n"]) for k in EXTRA[:5]})
        for key in ("history", "nearby", "text", "fusion", "priority", "fresh", *EXTRA[:5]):
            assert 0 <= fields[key] <= fields[key + "_n"]
        fields.update({k: claim[k] for k in POINT if claim})
        fields.update({k: local[k] for k in READ if local})
        if local:
            fields.update(
                {k: int(local[k]) for k in ("ordinary", "clipped_or_limited", "empty", "generous")}
            )
        result.append(
            dict(
                id=i,
                start=date(r["old_date"]),
                end=date(r["date"]),
                days=int(src["days"]),
                gap=int(src["intervening"]),
                **fields,
            )
        )
    assert not table and not patched and not claims and not windows
    return result
