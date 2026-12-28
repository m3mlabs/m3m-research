"""Join the original comparison, the more conservative check and the study design."""

if __package__:
    from .verify import load, rows
else:
    from verify import load, rows

# The order is independent of the sign and size of any result.
# Each tuple gives a short label and the two conditions, in subtraction order.
DESIGNS = {
    "A1": ("Archive intact", "Rules", "Add current records", "Full archive", "contracts"),
    "A2": ("After expiry", "Expired rules", "Add current records", "Reduced archive", "contracts"),
    "B": ("Update", "Revised rules", "Current", "Old records", "contracts"),
    "H1": (
        "Routine capture",
        "Expired rules",
        "Carry the writer’s store",
        "Skip changes",
        "handoff",
    ),
    "H2": (
        "Routine upkeep",
        "Revised rules",
        "Carry the writer’s store",
        "Skip changes",
        "handoff",
    ),
    "S": ("Full archive", "Rules", "Linked explanation", "Archive join", "joined"),
    "C": ("Expiry", "Expired rules", "Linked explanation", "Comment", "inline"),
    "F": ("Full projects", "Repairs", "Release pointers", "Search", "field"),
    "local-archive": ("Qwen4, low", "Repairs", "Earlier note", "Base", "local"),
    "local-source": ("Qwen4, low", "Repairs", "Earlier note", "Excerpt", "local"),
    "direct-archive": ("Qwen4, direct", "Repairs", "Earlier note", "Base", "direct"),
    "direct-source": ("Qwen4, direct", "Repairs", "Earlier note", "Excerpt", "direct"),
    "strong-archive": ("Opus", "Repairs", "Earlier note", "Base", "strong"),
    "strong-source": ("Opus", "Repairs", "Earlier note", "Excerpt", "strong"),
    "triage-archive": ("Triage", "Repairs", "Triage note", "Base", "triage"),
    "triage-source": ("Triage", "Repairs", "Triage note", "Thread", "triage"),
    "K1": ("Assignment", "Lookup", "Own the handoff", "Routine", "ownership"),
    "K2": ("Assignment", "Lookup", "Also name m3m", "Own the handoff", "ownership"),
    "K+": ("Later release", "Releases", "Assign and name", "Routine", "continuity"),
    "M": ("Discussion path given", "Repairs", "Link the note", "Search", "ticket"),
    "repeat": ("New draws", "Difference", "Reminder effect", "Related note effect", "replication"),
    "files": ("Same writer", "Releases", "Files and store", "Files", "merge"),
    "confirm-opus": ("Opus", "Programs", "Checked", "Proposed", "ratify-opus"),
    "confirm-qwen": ("Qwen4", "Programs", "Checked", "Proposed", "ratify-qwen"),
    "dates-current": ("Older source", "Programs", "Checked", "Proposed", "supersession"),
    "dates-obsolete": ("Newer source", "Obsolete", "Checked", "Proposed", "supersession"),
    "dates-fix": ("Newer source", "Programs", "Correct the record", "Leave it", "supersession"),
    "discussion-lost": ("No thread", "Repairs", "Link the note", "Search", "unmarked"),
    "discussion-kept": ("Unmarked thread", "Repairs", "Link the note", "Search", "unmarked"),
    "display-preservation": ("Gap", "Programs", "Current summary", "Old source", "receipts"),
    "display-authorship": ("Gap", "Programs", "Current summary", "Filed copy", "receipts"),
    "display-redundancy": ("Intact", "Programs", "Add summary", "Search", "receipts"),
    "display-narrow": ("Intact", "Programs", "Both", "Focused search", "receipts"),
    "example": ("Units", "Programs", "Informative example", "Zero", "units"),
    "allocation-capture": ("Capture", "All three", "Standard", "Uniform", "queue"),
    "allocation-wording": ("Capture", "All three", "Clarified", "Standard", "queue"),
    "allocation-upkeep": ("Upkeep", "All three", "Standard", "Renew in place", "queue"),
    "rank-note": ("At integration", "Citation", "Note", "Excerpt", "slate"),
    "rank-both": ("At integration", "Citation", "Source and note", "Source", "slate"),
    "rank-late": ("At review", "Citation", "Later note", "Earlier note", "late"),
}


def registered(code, panel, d):
    if panel in ("contracts", "joined", "handoff"):
        return d["comparisons"][code]["primary"]
    if panel == "inline":
        return d["scores"]["expired"]
    if panel == "field":
        return d["questions"]["inherited_vs_reset"]["resolved"]
    part = code.split("-")[-1]
    if panel in ("local", "direct", "strong"):
        return d["questions"]["summary_vs_" + part]["resolved"]
    if panel == "triage":
        return d["comparisons"]["summary_minus_" + part]["main"]
    if panel == "ownership":
        role = "responsible" if code == "K1" else "named"
        return d["contrasts"][role]["got_lookup"]
    if panel == "continuity":
        return d["all"]["resolved"]
    if panel == "ticket":
        return d["comparisons"]["summary_archive"]["main"]
    if panel == "replication":
        dt = d["delta"]
        a, b = dt["welch"]
        return dict(mean=dt["estimate"], lower=a, upper=b, alpha=0.05, n=107)
    if panel == "merge":
        return dict(d["all"], alpha=0.05)
    if panel in ("ratify-opus", "ratify-qwen"):
        return d["contrasts"]["confirmed"]["resolved"]["estimate"]
    if panel == "supersession":
        return d["summaries"]["all"]["changes"][part]["estimate"]
    if panel == "unmarked":
        return d["contrasts"][part]["main"]
    if panel == "receipts":
        return d["summaries"]["all"]["comparisons"][part]["estimate"]
    if panel == "units":
        return d["summaries"]["all"]["pairs"]["zero_mem"]["mean"]["estimate"]
    if panel == "queue":
        group = "upkeep_partial" if part == "upkeep" else "capture_partial"
        return d["values"][group]["comparisons"][part]["estimate"]
    if panel == "slate":
        return d["past"]["frame"][part]
    if panel == "late":
        return d["past"]["all"]["comparison"]
    raise KeyError(panel)


def join(family, whole=True):
    assert len(DESIGNS) == 40
    if whole:
        assert len(family) == 40 and set(DESIGNS) == {x["contrast"] for x in family}
    cells = {x["contrast"]: x for x in family}
    book = []
    for code, (label, end, left, right, panel) in DESIGNS.items():
        if code not in cells:
            continue
        r = cells[code]
        n = int(r["n"])
        q = dict(
            code=code,
            group=label,
            metric=end,
            added=left,
            base=right,
            panel=panel,
            n=n,
            harm=(code == "dates-obsolete"),
            joint=[float(r[k]) for k in ("lower", "upper")],
        )
        if int(r["complete"]):
            x = registered(code, panel, load(panel + "-results"))
            assert int(x["n"]) == n
            assert abs(x["mean"] - float(r["mean"])) < 1e-7
            assert 0.01 < x["alpha"] <= 0.051
            assert x["lower"] <= x["mean"] <= x["upper"]
            assert q["joint"][0] <= x["mean"] + 1e-7 and x["mean"] <= q["joint"][1] + 1e-7
            q.update(mean=x["mean"], individual=[x["lower"], x["upper"]], alpha=x["alpha"])
        book.append(q)
    return book


def results():
    return join(rows("forty"))


if __name__ == "__main__":
    s = results()
    print(len(s), "main comparisons", sum("mean" in r for r in s), "complete")
