"""Search the opening tree without supplying the later diff."""

from .layout import data

STARTS = [
    ("Near the final edit", "edit"),
    ("Issue, three hits", "issue"),
    ("Issue, first hit", "first"),
    ("Issue, matched", "matched"),
]


def start(b):
    q = data("issue-results")
    results = q["by"]
    i = results["issue"]
    d = i["code"]
    extra = d["either_beyond_combined"]
    assert d["total"]["pairs"] == 334 and d["total"]["jobs"] == 201
    assert extra["pairs"] == 39 and extra["new_jobs"] == 12
    assert d["read_beyond_combined"]["pairs"] == 0
    assert i["single"]["total"]["pairs"] == 19 and i["single"]["history"]["pairs"] == 18
    assert i["single"]["either_beyond_history"]["pairs"] == 0
    assert i["work"]["reads"] == 2856 and q["indexed"]["blocks"] == 4216483
    b.page("issue-first", "13   /   Public histories", "Start with just the issue")
    b.lead(
        "The original reads used lines we knew a maintainer would change. Could a worker find the same evidence before knowing where to edit?"
    )
    b.para(
        "We went back to all 952 assignments. Using the issue title and body we ranked blocks of code in the opening checkout. We froze three results per issue, each from a different file. No future patch entered that selection. We then read those blocks with the same store and traced their history with Git."
    )
    b.head("Two ways to reach a lead")
    b.para(
        "A search might find a cited line in the code itself. It might also find the prior change. To give the second route a generous allowance, we included the first five discussion results, earlier citations, every commit responsible for the returned lines and the five most recent changes to each file."
    )
    table = []
    for label, key in STARTS:
        r = results[key]["code"]
        beyond = r["either_beyond_combined"]
        table.append(
            [
                label,
                results[key]["work"]["reads"],
                r["any_line"]["pairs"],
                r["history"]["pairs"],
                r["either"]["pairs"],
                beyond["pairs"],
                beyond["new_jobs"],
            ]
        )
    b.grid(
        ["Start", "Reads", "Code", "History", "Linked", "Extra", "Jobs"],
        table,
        [134, 54, 53, 62, 60, 60, 59],
        highlight=(1,),
        dy=22,
    )
    b.caption(
        "The same 334 pairs with a citation in code or tests.",
        "Reads covers all 952 openings. Code requires a cited line. History requires the older change. Linked counts a return on read or explicit regional lookup. Extra counts linked pairs missed by both searches. Jobs counts openings with a first lead this way.",
    )
    b.head("Where the link adds something")
    b.para(
        f"Only {d['all_lines']['pairs']} pairs had all cited lines in the returned blocks. The store added {extra['pairs']} leads on {extra['jobs']} jobs. Each required an explicit lookup. Automatic delivery added none beyond the two searches. For {extra['new_jobs']} jobs the extra lead was the first. The others had leads to other releases."
    )
    b.para(
        "Matching the original number of files at each opening still gave 33 extra leads. Simply opening more files cannot account for the result."
    )
    b.para(
        "A different sample tells a different story. Of 19 eligible decisions identified by nominating a single earlier change, history already reached 18. The links added none. That nomination procedure itself often favored a discussion hit."
    )
    b.para(
        "A pointer gives a commit and suggests checking the tests. The reader still has to recover the decision. A longer history could reach some of the same commits."
    )
    b.note(
        "We identified these pairs through the original file and link review. That favors the original locations. This is a test of one search, with no follow-up queries. The cited lines need not be the only ones that could help."
    )


def methods(b):
    q = data("issue-results")
    u = q["by"]["issue"]
    totals = q["indexed"]
    b.page("query-files", "Appendix   /   Retrieval", "What the search brought back")
    b.lead(
        "The opening search returned 2,856 blocks from 952 repository snapshots. We gave each operation the same files and line ranges, including files the later change did not touch."
    )
    b.para(
        f"We indexed {totals['eligible']:,} file versions across the snapshots. We included tests and examples in the study languages, taking regular UTF-8 files of at most one MiB. We split each file into blocks of 21 lines and retained the last partial block. We excluded empty blocks, blocks larger than 24,000 bytes and locations the replay could not safely read."
    )
    b.para(
        "Each block and path formed a document. We scored it by BM25 with the original issue as query and the same tokenizer as the change search. We took the first three positive results on distinct paths. The query digest matched the earlier study. We repeated one full ranking in each project with the earlier scoring function."
    )
    b.head("How many earlier changes would a worker inspect?")
    records = []
    for label, k in [
        ("All", "all"),
        ("Outside review", "unreviewed"),
        ("Reviewed", "reviewed"),
        ("Preserve", "preserve"),
        ("Revise", "revise"),
        ("First sample", "single"),
    ]:
        r = u[k]
        records.append(
            [
                label,
                r["total"]["pairs"],
                r["discussions"]["pairs"],
                r["plus_five"]["pairs"],
                r["history"]["pairs"],
                r["read"]["pairs"],
                r["lookup"]["pairs"],
                r["full"]["pairs"],
            ]
        )
    b.grid(
        ["Pairs", "Total", "Prior", "+5", "History", "Read", "Line", "File"],
        records,
        [113, 56, 54, 48, 59, 49, 49, 54],
        dy=20,
        highlight=(3, 4),
        size=9,
    )
    b.caption(
        "Distinct releases per assignment, pooled across jobs.",
        "Prior combines five discussion hits with earlier direct citations. +5 adds the five most frequent commits by line attribution. History adds remaining commits and recent changes. Read, Line and File count the earlier release in automatic, regional and whole-file memory returns. The last row uses the eligible decisions in the separate, enriched sample of 127 jobs.",
    )
    b.para(
        f"Attribution and file logs together pointed to {u['work']['git']:,} distinct commits across jobs. These include revisions outside the release calendar. Among the 347 pairs worth preserving, the read hook added {u['preserve']['read_beyond_history']['pairs']} to History. Explicit regional lookup added {u['preserve']['lookup_beyond_history']['pairs']}. The two additions can overlap."
    )
    b.para(
        f"Of {u['all']['either']['pairs']} earlier changes returned on a read or regional lookup, {u['unreviewed']['either']['pairs']} fell outside the original assessment. Here we hold that assessment fixed. This compares access to known decisions. It cannot tell us which query found more relevant decisions overall."
    )
    b.note(
        "The first-parent attribution was checked against every inspected line. The original registration result matched on every earlier release. File contents and live stores remain outside the evidence package."
    )
