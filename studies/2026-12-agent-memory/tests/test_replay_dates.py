import tempfile
import unittest
from pathlib import Path

from replay_lab.catalog import timestamp
from replay_lab.discussions import get, links, more, query, unchanged, write_public
from replay_lab.timeline import dimension, documents, eligible, issue_identity, title_at, visible


def message(n=2, **kw):
    return dict(
        dict(
            number=n,
            url=f"https://github.com/one/repo/issues/{n}",
            author={"__typename": "User"},
            body="Please fix wrapping",
            createdAt="2022-01-01",
            lastEditedAt=None,
            comments={"nodes": [], "totalCount": 0},
        ),
        **kw,
    )


class DatedSources(unittest.TestCase):
    def test_extra_pages_only_append(self):
        before = message(comments=dict(nodes=[message(7)], totalCount=2))
        after = message(comments=dict(nodes=[message(7), message(8)], totalCount=2))
        self.assertTrue(more(before))
        self.assertFalse(more(after))
        self.assertTrue(unchanged(before, after))
        self.assertFalse(unchanged(after, before))
        after["comments"]["nodes"][0]["body"] = "replaced"
        self.assertFalse(unchanged(before, after))

    def test_restore_as_of_title(self):
        items = dict(
            totalCount=2,
            nodes=[
                dict(createdAt="2022-02-01", previousTitle="First", currentTitle="Second"),
                dict(createdAt="2022-05-01", previousTitle="Second", currentTitle="Fix disclosed"),
            ],
        )
        doc = message(title="Fix disclosed", timelineItems=items)
        self.assertEqual(title_at(doc, timestamp("2022-01-03")), "First")
        self.assertEqual(title_at(doc, timestamp("2022-05-01")), "Second")
        self.assertEqual(title_at(doc, timestamp("2022-06-01")), "Fix disclosed")
        self.assertIsNone(title_at(dict(doc, title="other"), timestamp("2022-02-01")))
        items["totalCount"] = 3
        self.assertIsNone(title_at(doc, timestamp("2022-02-01")))

    def test_only_query_named_public_repositories(self):
        for args in [("x", "issue", [1]), ("one/repo", "mutation", [1]), ("one/repo", "issue", ["1"])]:
            with self.assertRaises(ValueError):
                query(*args)
        self.assertTrue(query("one/repo", "pullRequest", [19, 35]).startswith("query "))
        refs = [
            dict(number=i, repository=dict(nameWithOwner=n, isPrivate=private))
            for i, n, private in [(2, "One/Repo", False), (3, "two/repo", False), (4, "one/repo", True)]
        ]
        row = message(
            12,
            url="https://github.com/One/Repo/pull/12",
            body="see #5 and https://github.com/two/repo/issues/7",
            closingIssuesReferences={"nodes": refs, "totalCount": 3},
        )
        self.assertEqual(links("one/repo", row), {2, 5})
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            with self.assertRaises(ValueError):
                write_public(folder, "one/repo", "issue", [12], {"isPrivate": True})
            write_public(
                folder,
                "one/repo",
                "pullRequest",
                [12],
                dict(isPrivate=False, nameWithOwner="One/Repo", n12=row),
            )
            self.assertEqual(
                len(get(folder, "pullRequest", 12)["item"]["closingIssuesReferences"]["nodes"]), 1
            )

    def test_publication_before_opening_with_no_later_edits(self):
        pr = message(12, createdAt="2023-05-03")
        body = "Title\n\n Please   fix wrapping"

        def check(items, request=body):
            return issue_identity(pr, items, request)[0]

        self.assertEqual(check([message()]), "dated")
        self.assertEqual(check([message(body="")]), "unmatched")
        self.assertEqual(check([message(author=None)]), "unknown_author_or_bot")
        self.assertEqual(check([message(), message(3)]), "ambiguous_issue")
        self.assertEqual(check([message(lastEditedAt="2023-05-03")]), "edited_or_late")
        self.assertEqual(check([message(createdAt="2023-05-04")]), "edited_or_late")
        self.assertEqual(check([message(body="see #12")], "see #12"), "inspect_request")

    def test_held_reviews_and_bot_filter(self):
        edit = message(body="first", url="first", publishedAt="2022-01-03")
        late = message(body="late", url="late", publishedAt="2022-01-04", lastEditedAt="2023-06-07")
        review = message(4, submittedAt="2022-02-03", comments={"nodes": [edit, late]})
        pr = message(
            2,
            reviews={"nodes": [review, message(5, submittedAt=None)]},
            comments={"nodes": [message(6, author={"__typename": "Bot"}), message(7, body="")]},
        )
        docs = list(documents(pr, "pr"))
        self.assertEqual([d["kind"] for d in docs], ["pr", "review", "inline", "inline"])
        self.assertEqual([d["at"] for d in docs[-2:]], [timestamp("2022-02-03"), timestamp("2023-06-07")])

    def test_cut_both_clocks_ancestry_and_repeated_request(self):
        a = dict(
            repo="p",
            canonical="p",
            id="1",
            landing="first",
            available=5,
            end=10,
            issue="one",
            request_status="dated",
        )
        b = dict(
            repo="p",
            canonical="p",
            id="2",
            landing="second",
            pr="two",
            issue="two",
            start=10,
            created=6,
            base_time=5,
            request_status="dated",
        )
        self.assertTrue(eligible(a, b))
        for change in (
            dict(id="2"),
            dict(landing="second"),
            dict(available=6),
            dict(end=11),
            dict(issue="two"),
            dict(repo="q"),
            dict(canonical="q"),
        ):
            self.assertFalse(eligible(dict(a, **change), b))
        self.assertEqual(visible([b, a], b), [a])
        self.assertFalse(eligible(a, dict(b, created=5, base_time=6)))
        self.assertFalse(eligible(a, dict(b, base_time=4)))
        self.assertEqual(
            dimension([a, b, dict(b, id="alias")])["requests"], {"dated": 1, "reused_issue": 2}
        )
