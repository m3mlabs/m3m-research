"""Put a size on the search space and distinguish it from the answer."""

from .layout import data


def fmt(n):
    return f"{n:,}" if n % 1 else f"{int(n):,}"


def context(b):
    x = data("text-sizes")
    full, expiry = (x["releases"][j] for j in ("full", "expiry"))
    native, ticket = (x["public"][j] for j in ("field", "ticket"))
    assert full["latest"]["median"] == 479 and full["notes"]["median"] == 358
    assert ticket["outside_sympy"]["median"] == 57694 and ticket["masked"]["million"] == 61
    b.page("archive-size", "Appendix   /   Input size", "How much text does a reader need?")
    b.lead(
        "A 1,953-file archive can contain a 479-token answer. The archive size alone says little about the difficulty of recovering it."
    )
    items = []
    for j, name in [
        ("archive", "All files in the mirror"),
        ("approvals", "Approval channels"),
        ("customer", "This account, both dates"),
        ("latest", "Latest available approvals"),
        ("ranked", "Three initial search results"),
        ("notes", "Six current explanations"),
    ]:
        items.append([name, fmt(full[j]["median"]), fmt(expiry[j]["median"])])
    b.grid(
        ["Release material", "Retained  ·  128", "Expired  ·  64"],
        items,
        [222, 130, 130],
        highlight=(3, 5),
        dy=20,
    )
    b.caption(
        "Median tokens.",
        "The registry connects all three account names. Filtering by field and date yields six approvals when the source survives and four after expiry. The six explanations cover every rule in both conditions. The initial search can return unrelated records.",
    )
    b.para(
        "All six notes could fit on a single page. This experiment isolates the consequences of missing decisions, source selection and conflicting versions. A maintained file with the same rules could carry the same information. Our inline comparison tests one way of doing that."
    )
    b.head("Public history and the current question")
    values = []
    for name, job, archive in [
        ("Earlier changes", native, "assignment"),
        ("Searchable issues", ticket, "masked"),
    ]:
        values.append(
            [
                name,
                job[archive]["n"],
                fmt(job[archive]["median"]),
                fmt(job["request"]["median"]),
                fmt(job["comments"]["median"]),
                fmt(job["notes"]["median"]),
            ]
        )
    b.grid(
        ["Native panel", "Jobs", "Earlier text", "Request", "Thread", "Notes"],
        values,
        [143, 42, 91, 74, 67, 65],
    )
    b.caption(
        "Median tokens.",
        "Earlier text covers integrated work in the mirror. The other columns describe the current request, its pre-opening comments and the offered handoff. The 59-job panel offered pointers to earlier releases. We count absent text as zero.",
    )
    b.para(
        "All 61 issue histories above a million tokens come from SymPy. Outside that project the median falls to 57,694. Even in the largest histories we named the file containing the current discussion. Reading it was a short route to the primary source."
    )
    b.note(
        "The screening table fixes earlier text at the checkout date. A native worker could also search records dated before the pull request opened on the same Git tree. Across 167 jobs, seven gained a document and ten gained text in an existing file. The issue panel masks mail links. We count each document separately with the pinned Qwen4 tokenizer, without paths added by the client, code, tool formatting or chat templates. Hosted token usage is measured separately. See review/volumes.py."
    )
