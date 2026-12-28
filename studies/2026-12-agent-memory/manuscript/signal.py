"""Vary only the search and read operations shown to the two hook adapters."""

from .layout import data


def route(b):
    b.page("signals", "Appendix   /   Evidence delivery", "What actually triggered the return?")
    b.lead(
        "A search can return the correct line and still miss its memory. An empty result can carry all six rules if the client passes the search to the read hook."
    )
    d = data("signal-results")
    p = d["probes"]
    assert not any(p["disagreements"].values())
    assert not any(p["extra"].values())
    checks = p["counts"]["codex"]
    assert checks == p["counts"]["claude-code"]
    assert all(not v["warning"] and v["any"] == v["six"] for v in checks.values())
    b.para(
        "In 35 release jobs, the first return of both missing rules included an automatic delivery on a search call. Every one of the 35 actions also opened the contract. In 26 there was no explicit query. In four a lookup supplied no visible copy of the rules. In five the lookup returned a second copy."
    )
    b.para(
        "We varied what the hook saw on a fresh session for each probe. We held the contract and record text constant within each job. The search and read commands below used the same disposable histories as the release experiment."
    )
    entries = []
    for label, tool, key in [
        ("Read just the field map", "cat", "alone"),
        ("List the files including that map", "rg --files", "listing"),
        ("Search the archive for the customer", "rg -l", "customer"),
        ("Search the archive, then read the map", "rg -l, cat", "search_first"),
        ("Read the map, then search the archive", "cat, rg -l", "read_first"),
        ("Find a field in the map file", "rg -n -F", "file"),
        ("Find the same field in its directory", "rg -n -F", "directory"),
        ("Search the file for a missing approval ID", "rg -n -F", "absent"),
        ("Recreate the file reads through the map", "cat", "prefix"),
    ]:
        r = checks[key]
        assert r["six"] == (0 if key in {"listing", "customer", "directory"} else r["n"])
        entries.append([label, tool, r["n"], r["six"]])
    b.grid(
        ["Replayed operation", "Command", "Probes", "All six rules"],
        entries,
        [250, 86, 64, 82],
        align="llrr",
        highlight=(5, 6),
    )
    b.caption(
        "Read hook in m3m 0.1.2.",
        "Each row reports one adapter. The two adapters agreed on every rule. All probes returned either six rules or none. In the last row we kept only the observed read paths up to the contract. The other rows use all 64 checkout histories with expiry.",
    )
    b.head("The same match in two places")
    b.para(
        "The file search returned one numbered line. The directory search returned the same line with a filename prefix and no other matches. Changing the form and scope of the query changed what the adapter returned. A count of search hits alone would miss this distinction."
    )
    b.para(
        "The approval ID was absent from the file. The real search exited with code one and no output. We supplied that empty output to the hook as a completed tool call. A harness that treats the exit as a failure may skip this hook. This probe tests the adapter when invoked."
    )
    b.note(
        "The replay isolates possible delivery routes. It cannot reconstruct an agent’s attention, establish which part of a combined call caused a particular live return or estimate how often an agent would choose each command."
    )
