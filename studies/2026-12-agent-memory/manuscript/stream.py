"""Trace one reported uncertainty at Black to the lifetime of an output stream."""

import json

from .layout import DATA, DIM, HEAVY, INK, LINE, SANS, TEAL, WARM, L, R, data, link

BASE = "https://github.com/psf/black/"
MERGE = "8d6d92aa5b5248b5ff70ebf7977f8af5cbcb10b9"
REPAIR = "4d71d74a442ccc6c309a0667147997c1eeb755fd"
QUESTION = BASE + "pull/1266#discussion_r377171796"
REPORT = BASE + "issues/1664"
CHECK = REPORT + "#issuecomment-718274517"
FIX = BASE + "commit/" + REPAIR
PY = "https://www.python.org/downloads/release/python-380/"
COLOR = "https://pypi.org/project/colorama/0.4.3/"
SECTION = "Case history   /   Black"


def lifetime(b):
    left = L + 117
    dx = (R - left - 36) / 3
    y = b.y + 3
    b.line(L, y, R, y, LINE)
    for j, label in enumerate(["After printing", "After collection", "Next write"]):
        b.text(left + dx / 2 + j * (dx + 18), y + 15, label, HEAVY, 8.5, DIM, "middle", limit=dx)
    for j, (color, label, first, second, third) in enumerate(
        [
            (TEAL, "Real detach", "Buffer separated", "Buffer open", "Succeeds"),
            (WARM, "No operation", "Still attached", "Buffer closed", "Fails"),
        ]
    ):
        m = y + 32 + 27 * j
        b.text(L, m + 3, label, HEAVY, 9.3, INK)
        for z, t in enumerate([first, second, third]):
            x = left + z * (dx + 18)
            b.rect(x, m - 10, dx, 20, "#E7F3EF" if j == 0 else "#FDF0EA")
            b.text(x + dx / 2, m + 3, t, SANS, 9, color, "middle", limit=dx - 4)
            if z:
                b.line(x - 17, m, x - 2, m, color, 0.8)
                b.line(x - 5, m - 2.4, x - 2, m, color, 0.8)
                b.line(x - 5, m + 2.4, x - 2, m, color, 0.8)
    b.line(L, y + 77, R, y + 77, LINE)
    b.space(84)


def history(b):
    d = data("black-history")
    assert d["changes"] == [REPAIR, MERGE]
    first, second = d["prior"][0]["changed"][::-1]
    b.page("black-review", SECTION, "Why did the formatter detach?")
    b.lead(
        f"A contributor to Black {link(QUESTION, 'said in review')} that they did not fully understand a call to detach or why it mattered. They had just made that call do nothing on one path. Four months after the merge, the project removed the replacement."
    )
    b.head("What the project history told us")
    b.para(
        f"The Python formatter used a temporary text stream to print each diff to the same output. Just before the issue opened, before the review comment and before integration, a search found two calls to detach. Blame and Git’s search for changes in the number of calls led to {link(BASE + 'commit/' + first, 'a 2018 change about line endings')} and {link(BASE + 'commit/' + second, 'a follow-up')}. No mainline message to that point mentioned detach."
    )
    b.para(
        f"In 44 entries from {link(BASE + 'issues/258', 'the earlier issue')} and {link(BASE + 'pull/288', 'its review')}, counting empty entries, we found no explanation of the stream lifetime. We searched for detach, closed and buffer and read the discussion. The new question in 2020 remained without that explanation in our extract."
    )
    b.head("A color feature affected ordinary output")
    b.para(
        f"On May 8 the project {link(BASE + 'blob/' + MERGE + '/black.py#L746-L798', 'merged support for colored diffs')}. A helper for Windows tried importing the optional Colorama package. If it succeeded, the helper replaced detach on the returned object. The ordinary file path used the helper even when no color was requested."
    )
    lifetime(b)
    b.caption(
        "Same initial diff, different lifetime.",
        "We forced collection of the temporary objects between two calls on one buffer. Without that intervention a failure could occur later.",
    )
    b.para(
        f"On September 1 a {link(REPORT, 'Linux user reported')} failures over a large tree. A single file worked. A {link(REPORT + '#issuecomment-686051444', 'reply')} isolated the optional dependency. A reviewer then pointed out {link(BASE + 'pull/1670#issuecomment-686065189', 'how the proxy forwards attributes')}. The September 27 {link(FIX, 'repair')} removed the replacement. There were 128 mainline changes between introduction and repair."
    )
    b.para(
        f"In a {link(CHECK, 'subsequent check on 144 files')}, a user reported 86 failures before the repair and none afterwards. That is a public report. Our own tests use successive calls to the formatter on macOS."
    )
    b.note(
        "We selected this case after reading the repair. The review entry was created February 10 and updated May 8, about five minutes before integration. Its file matches the landing. We cannot date every word to February. The change was excluded from agent trials at issue opening because its input had changed."
    )


def causal(b):
    d = data("black-summary")
    assert d["calls"] == 200
    table = []
    for step, action, label in [
        ("before", "observed", "Before color support"),
        ("before", "skip", "Skip original detach"),
        ("merged", "observed", "May merge"),
        ("merged", "omit", "Remove only the override"),
        ("release", "observed", "Release 20.8b1"),
        ("pre_fix", "observed", "September parent"),
        ("repair", "observed", "September repair"),
        ("repair", "restore", "Restore only the override"),
    ]:
        test = [t for t in d["table"] if t["stage"] == step and t["action"] == action]

        def completed(v, k):
            (x,) = [s["batches"] for s in test if s["python"] == v and s["colorama"] == k]
            return x

        assert completed("3.8.20", 0) == completed("3.9.25", 0)
        table.append(
            [label, completed("3.8.20", 0), completed("3.8.20", 1), completed("3.9.25", 1)]
        )
    b.page("black-intervention", SECTION, "It worked on the first file")
    b.lead(
        "The temporary stream and the caller shared an output buffer. Replacing a single method could close the buffer while the caller still needed it. The first diff still printed."
    )
    b.grid(
        ["Plain file diffs completed", "Without, both", "With, 3.8", "With, 3.9"],
        table,
        [210, 106, 83, 83],
        dy=19,
        highlight=(2, 3),
    )
    b.caption(
        "One buffer, at most 128 writes of file diffs.",
        "We used CPython 3.8.20 and 3.9.25 with and without Colorama 0.4.3. Without it the two interpreters agreed. Values below 128 indicate a closed stream at the next call. The failure count depends on allocation and collection timing.",
    )
    b.head("Why the second call sometimes worked")
    b.para(
        "On our Mac the helper got the original text handle back. A discarded converter and its proxy held references to one another and to that handle. It stayed alive after the formatter returned. A weak reference showed the handle disappeared when we collected the cycle. The buffer stayed usable only if the real detach had separated it."
    )
    b.para(
        "We controlled garbage collection in paired calls. Collecting after the first call closed the buffer before the second. Delaying collection let both calls finish. Collecting then closed the buffer before a final marker write. Using an instrumented buffer sometimes changed when the failure appeared. The longer runs above kept the interpreter defaults."
    )
    b.head("A small, checkable obligation")
    b.para(
        "After the formatter releases its temporary handle, its caller must still be able to write to the shared output. That statement suggests a test that writes again after collection. It also tells a later worker which behavior must survive a rewrite, even if the mechanism changes."
    )
    b.note(
        "The comparison isolates the overwrite on this platform. We did not reproduce a Linux pool schedule, exercise Windows or measure the probability that an agent would consult a record."
    )


def substitute(b):
    d = data("black-summary")
    (item,) = [
        r
        for r in d["table"]
        if r["python"] == "3.8.20"
        and r["stage"] == "merged"
        and r["action"] == "observed"
        and r["colorama"]
    ]
    assert item["sibling"] == {"pass": 4} and item["collect"] == {"closed": 3, "pass": 1}
    libs = [json.loads(t) for t in (DATA / "black-libraries.jsonl").read_text().splitlines()]

    def cite(i, start, label):
        source = libs[i]
        (span,) = [p for p in source["spans"] if p["first"] == start]
        return link(source["url"] + f"#L{start}-L{span['last']}", label)

    b.page("black-alternatives", SECTION, "Could an engineer reconstruct it?")
    b.lead(
        "Yes. The project did not have to be the only source. We checked the documentation and source code that were public before the 2020 review."
    )
    b.head("What the libraries said")
    b.para(
        f"The {link(PY, 'Python 3.8.0 release')} in October 2019 documented {cite(0, 808, 'detaching the buffer')} and {cite(0, 385, 'closing at destruction')} separately. The {cite(2, 1480, 'detach implementation')} removes the reference to the buffer. During {cite(3, 279, 'finalization')} an open wrapper is closed. Its {cite(2, 2991, 'close implementation')} closes the attached buffer. The {cite(1, 2170, 'Python equivalent')} shows the same operation."
    )
    b.para(
        f"The {link(COLOR, 'December 2019 release of Colorama')} {cite(4, 74, 'constructs a converter')} and only sometimes returns its proxy. The {cite(5, 80, 'converter keeps the proxy')}, which {cite(5, 25, 'keeps the converter and stream')}. The {cite(5, 106, 'test for wrapping')} can return false. We checked both files against both installed copies byte for byte."
    )
    b.head("What the project tests could show")
    b.grid(
        ["Four May tests, Python 3.8", "Passed", "Closed stream"],
        [
            ["Ordinary execution", "4", "0"],
            ["Collect on formatter return", "1", "3"],
            ["Remove override, collect on return", "4", "0"],
        ],
        [268, 94, 120],
        dy=21,
        highlight=(1,),
    )
    b.caption(
        "File and pipe, plain and colored.",
        "With Colorama installed, only plain standard input bypassed the affected path. We inserted a collection after the formatter returned and before its caller inspected the output. The project’s test bodies stayed intact.",
    )
    b.head("What could have produced a spurious failure?")
    b.para(
        "The test module initially needed extra server dependencies. On Python 3.9 the early file fixture failed to parse on line 149 even before the change. A temporary file inside the project also picked up a configuration that changed a trailing comma. We retained those results, verified the configuration lookup and moved the temporary directory beside the checkout."
    )
    b.note(
        "Across five groups, 100 pairs of fresh restricted processes agreed within each pair. The historical workflow requested Python through 3.8 and the server extras. Its installed packages are unknown. A discoverable explanation and a useful regression test can coexist with a real failure."
    )
    b.head("What the repair message got wrong")
    b.para(
        f"The {link(FIX, 'mainline message')} describes a conditional substitution. The code drops the substitution altogether. A worker summarizing the message alone could preserve a solution that had already been abandoned during review. The final patch and a check of the returned stream distinguish the two."
    )


def article(a):
    a.head("A question left open in review", 2)
    a.p(
        "In 2020 a contributor to Black reported uncertainty about why the formatter detached a temporary text stream. The patch replaced the method with one that did nothing on the affected path.",
        (
            "Black, inline review of pull request 1266, created February 10 and updated May 8, 2020.",
            "inline review of pull request 1266",
            QUESTION,
        ),
        " Git pointed to a change about line endings. We found no explanation of the stream lifetime in the earlier issue or review. The runtime source exposed the missing link. Closing a temporary wrapper could close a buffer still needed by its owner.",
        (
            "Python, CPython 3.8.0, text stream close implementation, October 2019.",
            "text stream close implementation",
            "https://github.com/python/cpython/blob/v3.8.0/Modules/_io/textio.c#L2991-L3026",
        ),
    )
    a.p(
        "A user later reported failure on a large tree. The project removed the replacement after 128 intervening mainline changes.",
        (
            "Black, repair of output stream handling, September 27, 2020.",
            "repair of output stream handling",
            FIX,
        ),
        " On macOS with the optional Colorama package we got two successive ordinary file diffs before the stream closed. Removing only the replacement let 128 complete. Restoring it after the fix brought back the failure on both tested interpreters. All four historical diff tests passed on Python 3.8 with the original patch. Forcing garbage collection on return exposed a closed stream in three. The useful thing to preserve is the requirement that the caller can write again after temporary streams are collected.",
    )
