"""Two xarray comments. One guard disappeared and one instruction outlived its scope."""

from .layout import data, link, rows

BASE = "https://github.com/pydata/xarray/"
OLD = BASE + "issues/725"
CHANGE = BASE + "pull/1017"
REMOVED = BASE + "pull/3234"
REPAIRED = BASE + "pull/3393"
CATCH = BASE + "issues/3377"
TOLD = BASE + "pull/8326#discussion_r1365514813"
WHY = BASE + "pull/8326#discussion_r1365311316"
LAST = BASE + "pull/11232"


def view(revision, path, at):
    return BASE + f"blob/{revision}/{path}#L{at}"


def incident(b):
    history = data("xr-routes")["align"]["history"]
    assert history["opening"]["gap"] == 8
    b.page(
        "xr-incident", "Appendix   /   When a reason survives", "A check its author had explained"
    )
    b.lead(
        f"An xarray contributor {link(REPAIRED, 'described deleting a check')} despite having written a comment explaining it. A reader could still find a bug report and a regression test. We investigated why the test had let the change through."
    )
    b.head("The intended behavior")
    b.para(
        f"In 2016 a user working with {link(OLD, 'atmospheric pressure levels')} needed to replace a coordinate. Aligning values to the old labels introduced a missing value. On assignment the replacement index should win. In contrast, aligning a new data variable to an existing index can be exactly right."
    )
    b.para(
        f"The {link(BASE + 'pull/750', 'February repair')} added a test. In July a {link(BASE + 'pull/857', 'guard and short explanation')} appeared in the alignment code. The check moved to the merge code in August. Its comment now linked the issue. The check and link moved back in January 2017. By October 2019, {link(view(history['before']['head'], 'xarray/core/alignment.py', '376-L379'), 'both were still together')}."
    )
    b.head("The change and the report")
    b.para(
        f"The {link(REMOVED, 'index refactor')} changed six source files. A {link(REMOVED + '#issuecomment-534837855', 'reader')} had pointed out the difficulty of reviewing it without changes to tests. On October 7 a user {link(CATCH, 'reported a failing downstream test')} on the development branch. The coordinate was padded with missing values."
    )
    b.grid(
        ["Slice a three-element index to two", "Code as found", "Toggle guard", "Neighbor test"],
        [
            ["Oct 3   Before the refactor", "0, 1", "0, 1, NaN", "Pass"],
            ["Oct 3   Refactor lands", "0, 1, NaN", "0, 1", "Pass"],
            ["Oct 11   Repair opens", "0, 1, NaN", "0, 1", "Pass"],
            ["Oct 11   Repair lands", "0, 1", "0, 1, NaN", "Pass"],
        ],
        [195, 96, 100, 91],
        dy=20,
        highlight=(1, 2),
    )
    b.caption(
        "Toggle means insert or remove just the index membership condition.",
        "The new regression test failed exactly when the slice produced an extra missing value. Assigning an array or using the coordinate interface instead worked throughout. The adjacent alignment test passed with either version of the condition.",
    )
    b.para(
        f"Eight other changes landed between removal and repair. A contributor {link(CATCH + '#issuecomment-541025099', 'credited a test later removed downstream')}. The team caught this {link(CATCH + '#issuecomment-540928701', 'before release')}. The October 14 notes carry the 0.14 date. Both guard and new test survived to the December 2026 snapshot."
    )
    b.note(
        "This is one selected episode. We examined the issue and later review before the first intervention. We followed the older citation afterward. The direct checks concern the submitted code and its recorded assumptions."
    )


def transition(b):
    d = data("index-review")
    contrasts = rows("index-contrast")
    assert len(contrasts) == 26
    without = [v for v in contrasts if v["guard"] == "0"]
    assert sum(v["exact_pass"] == "0" for v in without) == 1
    assert all(v["explicit"] == "0" for v in without)
    assert all(v["explicit"] == "1" for v in contrasts if v["guard"] == "1")
    b.page("xr-shift", "Appendix   /   When a reason survives", "The same test lost its protection")
    b.lead(
        f"The {link(view(d['bounds']['origin']['head'], 'xarray/test/test_dataarray.py', '628-L634'), 'seven-line test')} was byte-for-byte identical at its introduction and on either side of a change ten months later. What changed was the object the test constructed."
    )
    b.head("An index silently disappears from the setup")
    b.para(
        "The test created an array with a named dimension and assigned new labels 1, 2 and 3. The library used to give it labels 0, 1 and 2 by default. The test therefore tried to replace an index even though it never specified an initial one."
    )
    b.para(
        f"On December 14, 2016, {link(CHANGE, 'change 1017')} made indexes optional. Now the same line set labels on a dimension that had none. We traced execution at the condition. Both runs reached the line. Only the earlier run tried to overwrite an existing index."
    )
    b.grid(
        ["With the guard absent", "Initial index", "Original test", "Specify 0, 1, 2"],
        [
            ["Before 1017", "Present", "Fails", "Fails"],
            ["At 1017", "Absent", "Passes", "Fails"],
            ["11 later snapshots, 2018–19", "Absent", "All pass", "All fail"],
        ],
        [188, 89, 94, 111],
        dy=23,
        highlight=(1,),
    )
    b.caption(
        "The modified example restores the initial labels explicitly.",
        "In all 13 snapshots it returned a missing value followed by 1 and 2 without the guard. With the guard it returned 1, 2 and 3. Converting to a Dataset as discussed in 2016 produced the same dependence on initial labels in this replay.",
    )
    b.head("Which record would have drawn attention?")
    b.para(
        f"At the {link(view(d['parent'], 'xarray/core/dataarray.py', '74-L76'), 'default assignment')}, a dimension without labels received an index from a small helper in {link(view(d['parent'], 'xarray/core/variable.py', '88-L93'), 'another file')}. The change removed both. In the same diff, the test moved down 40 lines and the guard moved up one. The comment moved with it."
    )
    b.para(
        "We put a generic pointer in a fresh store at the parent of 1017, once for each site. Review and a full drift scan stayed quiet for the test, its setup line, the guard and the comment. All four links still worked by direct lookup. Two other placements warned on the change. They pointed to the call that created the default index and its definition. We knew where to look."
    )
    b.para(
        "The guard disappeared 902 mainline changes later. This time, fresh pointers on the guard and the explanation both raised warnings. A useful handoff could have identified the precondition to check, or a maintainer could have made it explicit in the test itself."
    )
    b.note(
        "The warning does not assert loss of coverage. The dependency sites were chosen in hindsight. We have no evidence a reader would have acted on either warning. These changes belong to one history."
    )


def zarr(b):
    history = data("xr-routes")["zarr"]["history"]
    assert history["chunk"]["comment"]["trimmed"] == history["both"]["comment"]["trimmed"]
    visits = rows("xr-warnings")
    selected = [
        r
        for r in visits
        if r["topic"] == "zarr"
        and r["checkout"] == "full"
        and r["start"] == "chunk"
        and r["label"] == "split"
    ]
    assert {r["pointer"]: r["fresh"] for r in selected} == {"code": "1", "comment": "0"}
    b.page("xr-zarr", "Appendix   /   When a reason survives", "A fix with an expiration date")
    b.lead(
        f"An xarray reviewer {link(TOLD, 'asked for an explanation')} to be recorded inline. The {link(WHY, 'answer')} describes why a region write can update data without changing metadata. It also describes a specific way to do so."
    )
    b.head("In 2023 the choice of store mattered")
    b.para(
        f"In {link(BASE + 'issues/8323', 'the reported failure')}, the main store for consolidated metadata was read-only. The chunk store could accept writes. The project switched the write to that store, added a 15-line comment linking the review, and extended tests to vary the empty-chunk option."
    )
    b.grid(
        ["Write a region with the option off", "Main store", "Chunk store"],
        [
            ["Zarr 2.16.1   Consolidated", "Read-only error", "Pass"],
            ["Zarr 2.16.1   Unconsolidated", "Pass", "Pass"],
            ["Zarr 3.1.3   Either mode, format 2", "Pass", "Missing attribute"],
            ["Zarr 3.1.3   Either mode, format 3", "Pass", "Missing attribute"],
        ],
        [211, 128, 143],
        dy=21,
        highlight=(2,),
    )
    b.caption(
        "The library version mattered even with the storage format held fixed.",
        "We wrote four integers locally and replaced the middle two. All successful writes produced 1, 8, 9, 4. All failed writes left 1, 2, 3, 4. The original example instead saved a deferred, two-dimensional array and used the full region.",
    )
    b.head("In 2024 the advice needed a condition")
    b.para(
        f"In October, {link(BASE + 'pull/9552', 'change 9552')} chose the main store on version 3 and the chunk store otherwise. The old explanation survived. The pointer at the operation triggered review. The pointer at the explanation did not. Neither had warned on the first later touch of that file in 2023."
    )
    b.para(
        f"We first dated the split to {link(BASE + 'pull/9795', '9795')}. Checking the parent showed that this November edit only reformatted the choice, amid other changes. Indentation changed in the comment, triggering a fresh warning without changing its advice."
    )
    b.head("In 2026 the old operation would fail")
    b.para(
        f"{link(LAST, 'Change 11232')} removed the old path and amended the recommendation. The {link(view(history['tip']['head'], 'xarray/backends/zarr.py', '1207-L1223'), 'explanation at the tip')} still describes a metadata wrapper. We observed a local store with no chunk-store attribute. Substituting that attribute broke all 12 combinations of three snapshots, two formats and two consolidation settings."
    )
    b.note(
        "This is a literal substitution, with no model choosing it. We tested local storage only. The general principle about protecting metadata can remain useful after the method changes."
    )


def methods(b):
    b.page("xr-method", "Appendix   /   When a reason survives", "How to check the xarray cases")
    b.lead(
        "The incidents came from accounts of removing and requesting comments. Neither was admitted as a question about a previous decision internal to the project. We froze the discussion judgments separately."
    )
    b.head("Pinned versions and original methods")
    b.para(
        "For the index failure we extracted the two undecorated method bodies from change 3393. Both use the assertion from the checkout being tested. The neighboring method already matched the earlier files. We ran the bodies directly and separately repeated all three assignments. Version 0.13.0 in the earlier release commit still has a date corrected by the next commit. We use the Git dates and the authors’ release account."
    )
    b.para(
        "The later follow-up ran the 725 method with its own assertion API and traced whether the name of the assigned array was already an index. We also used a copy of the input with explicit labels and recorded its resulting values. All traced results matched untraced runs. Source coordinates, changes to the test body and the assertion address are in the receipts."
    )
    b.grid(
        ["Interpreter", "NumPy", "pandas", "Use in the checks"],
        [
            ["3.6.8   x86", "1.13.3", "0.20.3", "Two 2016 versions"],
            ["3.8.20   x86", "1.17.5", "0.25.3", "Eleven later versions"],
            ["3.9.25", "1.23.5", "1.5.3", "Index and Zarr 2 comparisons"],
            ["3.12.14", "2.2.6", "2.3.3", "Zarr 3 comparisons"],
        ],
        [107, 72, 67, 236],
        align="llll",
        dy=21,
    )
    b.caption(
        "The historical packages ran in fresh, restricted processes.",
        "Earlier imports failed on pandas 1.5.3, then on the missing pandas.tslib module in 0.25.3 and missing pkg_resources in the initial 3.6 environment. All 72 failed starts remain in the follow-up data. A preliminary JSON encoder also rejected NaN. The final recorder spells it out.",
    )
    b.para(
        "For the 2016 check we supplied the two version strings normally generated at build time. The two x86 interpreters used Apple translation. We used no historical setup scripts. The Zarr runs used numcodecs 0.12.1 and 0.18.0. We did not attempt to reproduce behavior on a particular version 3 beta."
    )
    b.head("What was visible to the CLI")
    b.para(
        "We used a fresh store for each placement, with only a pointer to the prior revision. We repeated the replay. Checked full trees and sparse paths agreed wherever both were available. The later 2026 trees contained agent instructions and were excluded from full checkouts. For those versions we used only named production files for CLI observations and a checked package export excluding tests for execution."
    )
    b.note(
        "The archive contains the protocols xarray, zarr, xarray-path and index-transition. The offline checks xr_cases and index_transition reconstruct the contrasts. The extra host records in xr-public carry retrieval metadata only. They do not amend the dated reading."
    )


def article(a):
    a.head("A regression test that forgot its setup", 2)
    a.p(
        "An xarray contributor reported removing a check despite having written a comment explaining it. A downstream project caught the regression before release. The comment pointed to a 2016 issue. Its regression test was still there.",
        ("xarray, change 3393 and issue 3377, October 2019.", "change 3393", REPAIRED),
    )
    a.p(
        "The test assigned new labels to an array. It relied on the library to supply the old labels. In December 2016 the project made those default labels optional.",
        (
            "xarray, change 1017, December 2016. See also issue 725 and the test introduced in change 750.",
            "change 1017",
            CHANGE,
        ),
        " The test stayed identical. Before that change it caught removal of the guard. Afterward it passed with the guard removed. It reached the same condition with no old index to overwrite. Giving the example its old labels explicitly exposed the error in all 13 versions we checked. The guard itself disappeared 902 mainline changes later.",
    )
    a.p(
        "In a replay, m3m links to the test, its setup line, the guard and the explanation all stayed quiet when coverage weakened. Links to the two places that supplied the default raised warnings. We chose those places with hindsight. When the guard itself disappeared, both the comment and the guard gave fresh warnings."
    )
    a.p(
        "A separate xarray review asked for a detailed explanation of a storage fix to be kept in the code.",
        ("xarray, discussion in change 8326, October 2023.", "discussion in change 8326", TOLD),
        " When the recommendation needed a version qualification, a pointer to the operation triggered review. A pointer to the unchanged words stayed quiet. Applying the old fix literally on the newer library broke every local write we tried, even in the older file format. These checks establish what could go wrong. No agent was asked to act on the warnings.",
    )
