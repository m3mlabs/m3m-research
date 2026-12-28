"""How one ten-year-old rule survived while three uses of null diverged."""

import json

from .layout import DATA, DIM, HEAVY, INK, LIGHT, SANS, TEAL, WARM, L, link

PROJECT = "https://github.com/django/django/"
PR = PROJECT + "pull/"
C = PROJECT + "commit/"
B = PROJECT + "blob/"
TRAC = "https://code.djangoproject.com/ticket/"
ORIGIN = PR + "3825#discussion_r22777475"
OLD = B + "65246de7b1d70d25831ab394c4f4a75813f629fe/django/db/models/expressions.py#L645-L650"
CITE = PR + "19503#discussion_r2116274178"
SWAP = PR + "19503#issuecomment-2946669036"
DECISION = PR + "19503#issuecomment-2949147586"
RECAP = PR + "19555#discussion_r2145333784"
SAFETY = PR + "19555#discussion_r2145585063"
RELEASE = PR + "19794#discussion_r2455306538"
SECTION = "Case history   /   Django"


def read(k):
    return [json.loads(s) for s in (DATA / ("django-" + k + ".jsonl")).read_text().splitlines()]


def review(b):
    cases = read("nulls")
    assert len(read("discussion")) == 292
    b.page("django-review", SECTION, "A ten-year-old exception")
    b.lead(
        "A database update can ask a question and write an answer. In 2015 a Django contributor explained why the two need different treatment. In 2025 a repair changed both."
    )
    b.head("January 2015   /   Which part is being saved?")
    b.para(
        f"Suppose we want to update a record when a key in a JSON object contains null. The key test is a filter. Only the value on the other side of the decision is being saved. A {link(ORIGIN, 'review reply')} explained why a flag called for_save should reach the result and be false for the condition. The {link(OLD, 'implementation')} followed that rule."
    )
    b.head("January 2025   /   A different bug")
    b.para(
        f"Django had to reject certain uses of composite primary keys. A {link(C + cases[1]['head'], 'change on January 22')} removed the custom methods for Case and When. Both now inherited the check. They also inherited a behavior that dropped the flag for both children. A bulk update could store JSON null when the caller intended a database NULL."
    )
    b.head("May and June   /   The old discussion was reachable")
    b.para(
        f"On May 30, in {link(CITE, 'review of the bulk repair')}, a participant linked the 2015 pull request and connected it to bulk updates. On June 5 a {link(SWAP, 'further investigation')} described opposite consequences for two spellings of null. A {link(DECISION, 'reply shortly before merge')} linked a follow-up issue for the explicit spelling."
    )
    b.para(
        f"On {link(C + cases[5]['head'], 'June 6')} the base implementation began passing the flag to every child. Now the condition could miss a match. A {link(TRAC + '36453', 'PostgreSQL report')} was initially classified as a duplicate of the open bulk problem. A {link(TRAC + '36445#comment:8', 'version comparison')} helped separate them. A {link(C + cases[7]['head'], 'June 16 change')} restored the exception while retaining the common check."
    )
    b.head("Two different kinds of evidence")
    b.para(
        "The public discussion establishes a link to the original review. It cannot tell us who read or remembered that particular reply. We can test a narrower claim. Would preserving the distinction in the old explanation have made a difference in the later code?"
    )
    b.note(
        "Selected after reading references 131 and 280 in the additional 2021–25 set. We collected links, time stamps, body hashes and term indicators for 292 entries from nine public pull requests, including 74 empty bodies. We used the ticket log to check the sequence separately."
    )


def grid(b):
    y = b.y
    x = L + 126
    for k, label in enumerate(["Result gets false", "Result gets save flag"]):
        b.text(x + 87 + k * 179, y + 9, label, HEAVY, 9.2, DIM, "middle")
    for i, label in enumerate(["Condition gets false", "Gets save flag"]):
        v = y + 18 + i * 33
        b.text(L, v + 18, label, HEAVY, 9.3, INK)
        for j, case in enumerate(
            [("Bulk fails", "All three pass"), ("Bulk and filter fail", "Filter fails")][i]
        ):
            good = case == "All three pass"
            z = x + 179 * j
            b.rect(z, v, 174, 28, LIGHT if good else "#FDF0EA")
            b.text(
                z + 87, v + 17, case, HEAVY if good else SANS, 10, TEAL if good else WARM, "middle"
            )
    b.space(88)


def experiment(b):
    cases = read("nulls")
    assert [r["variant"] for r in cases[10:14]] == ["00", "01", "10", "11"]
    earlier = cases[4]["head"]
    b.page("django-edits", SECTION, "Restoring the rule or the code")
    b.lead(
        "Of four ways to route the flag, only the one in the old review passed all three tests. Copying the old methods back would have broken the January repair."
    )
    b.head("Hold the rest of Django fixed")
    b.para(
        "We extracted the published tests for the composite key, the plain bulk update and the JSON condition. We ran all three before and after each repair, including tests still unwritten at the earlier dates. Then on the parent of the June 16 change we varied only what each child of When received during a save."
    )
    grid(b)
    b.caption(
        "Outcomes on June 16 before the repair.",
        "All four settings retained the composite key check. We also tested the actual method from the repair on its parent, removed it on the landing revision and undid the June 6 line alone on the parent.",
    )
    b.head("A silent failure")
    b.para(
        "With the June 6 code, the update still reported one affected row. The matching object was replaced with SQL NULL. With the exception restored, that object received its intended replacement. Reversing the entire June 6 line saved the object but broke the bulk test. Restoring the two deleted methods passed both JSON tests but allowed both forbidden key expressions."
    )
    b.head("How much could search recover?")
    b.para(
        f"Before both June changes the {link(B + earlier + '/docs/topics/db/queries.txt#L1052-L1067', 'documentation')} and a {link(B + earlier + '/django/db/models/fields/json.py#L104-L119', 'field comment')} distinguished the two nulls. Searching first-parent changes to expressions.py for the term for_save ranked the January deletion first and then second. The diff showed exactly what had been dropped."
    )
    b.para(
        f"Review of the later repair {link(RECAP, 'weighed duplication against resolving a condition twice')}. A contributor also {link(SAFETY, 'raised the composite key check')}. Reusing the design distinction allowed a different implementation under the new constraint."
    )
    b.note(
        "Two fresh runs on each of nine mainline snapshots and eight edits. We kept the three test bodies, used six extracted model definitions in a small fixture and checked the raw SQLite values separately. Python 3.12.14, SQLite 3.53.1, sqlparse 0.5.3, asgiref 3.8.1. The tip also agreed with asgiref 3.14.0."
    )


def releases(b):
    samples = read("release")
    assert len(samples) == 22
    b.page("django-releases", SECTION, "Two meanings of null")
    b.lead(
        "A value read back as None in Python could mean that a database field was empty, or that it held the JSON document null. A useful handoff must distinguish what was stored."
    )
    b.head("Separate the operations")
    b.para(
        "In an ordinary update, passing None wrote SQL NULL. Giving the old explicit expression Value(None, JSONField()) wrote JSON null. Both results were consistent across nine releases. Bulk updates treated the two inputs identically within every release. Which input got the desired result changed twice."
    )
    table = []
    for r in samples[:9]:
        d = r["results"]
        stored = ["SQL" if d[k]["bulk"]["missing"] else "JSON" for k in ["plain", "typed"]]
        changed = d["typed"]["match"]["read"]["key"] == "touched"
        table.append(
            [r["key"], *stored, "Yes" if changed else "No", "Both pass" if "literal" in d else "–"]
        )
    b.grid(
        ["Release", "Plain bulk", "Explicit bulk", "Key matched", "JSONNull()"],
        table,
        [82, 90, 107, 107, 96],
        dy=17,
    )
    b.caption(
        "What the database held.",
        "Plain should yield SQL, explicit should yield JSON. The fourth column uses the explicit expression in a conditional update. The last checks the newer syntax in the bulk operation and condition.",
    )
    b.head("What remained after the repair")
    b.para(
        f"Only 5.2.3 missed the key. A simple filter still found it. The {link(RELEASE, 'later review')} explicitly tested the bulk problem when introducing JSONNull(). That new form passed both checks. On 5.2.4, 6.0, 6.1 and the 2026 tip we removed just the June 16 method. The old conditional expression failed again on all four. The new syntax continued to work where available."
    )
    b.para(
        "An instruction to delete the condition exception once the new syntax shipped would therefore be premature for callers still using the old expression. A check of each supported call is more informative than the release date."
    )
    b.note(
        "Two runs per tag, nine mainline states and four removals. We used an explicit fallback to preserve unmatched rows. Other strings, missing keys and dictionary controls behaved as expected. No warnings appeared in these operations. Same interpreter and SQLite, asgiref 3.14.0 throughout. The fixture demonstrates an operation in SQLite. The original report used PostgreSQL."
    )


def article(a):
    a.head("The earlier answer was still there", 2)
    a.p(
        "A Django contributor explained in 2015 that an update should pass the save flag to the value being written, while its condition should behave as a filter.",
        (
            "Django, review of pull request 3825, January 12, 2015.",
            "review of pull request 3825",
            ORIGIN,
        ),
        " Ten years later a reviewer linked that pull request while investigating a bulk update.",
        (
            "Django, review of pull request 19503, May 30, 2025.",
            "review of pull request 19503",
            CITE,
        ),
        " That link tells us nothing about who read the particular comment.",
    )
    a.p(
        "Django had deleted two methods to inherit a check on composite keys. A June repair made every child expression inherit the save flag. That fixed one bulk update but could turn a condition that should succeed into a miss. We reproduced an update that reported one affected row and replaced its object with a database NULL. The June 16 repair restored the exception.",
        (
            "Django, fix for ticket 36453, June 16, 2025.",
            "fix for ticket 36453",
            C + "104cbfd44b9eff010daf0ef0e1ce434385855b13",
        ),
    )
    a.p(
        "On the parent of that repair we tried all four settings for the condition and the value. Only the distinction from 2015 passed all three regression tests. Pasting the old methods back fixed both JSON examples and lost the newer check on composite keys. The durable information was which part of the expression acted as a filter."
    )
    a.p(
        "A second replay at nine Django release tags showed why a date alone can mislead. Only 5.2.3 missed the match. Across all nine, ordinary updates distinguished two spellings of null while bulk updates stored them as the same thing. A newer expression, JSONNull(), worked for both uses in 6.1.",
        (
            "Django, review of JSONNull() in pull request 19794, October 23, 2025.",
            "review of JSONNull()",
            RELEASE,
        ),
        " The affected row count and the value read back in Python could each conceal a failure. We checked SQLite directly.",
    )
