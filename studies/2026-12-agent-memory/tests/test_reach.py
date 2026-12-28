import unittest
from contextlib import closing

from memory_lab.archive import Archive
from memory_lab.reach import locate, probe, summarize
from memory_lab.replay import Frozen
from memory_lab.workspace import ROOT


def corpus():
    path = "docs/release.txt"
    text = "The receiver accepts a single unit per connection.\n"
    before = {path: text}
    review = {**before, "docs/note.txt": "Release candidate\n"}
    later = {**review, path: "Overview of release\n" + text}
    return Archive(
        before, review, later, [dict(spans=[path + ":1"], reason="One unit per connection.")], []
    )


class Reach(unittest.TestCase):
    def test_exact_passage_and_duplicate(self):
        a = corpus()
        self.assertEqual(locate(a.background[0], a), ("docs/release.txt", 1, 2))
        a.later["docs/release.txt"] += a.before["docs/release.txt"]
        self.assertEqual(locate(a.background[0], a)[2], None)

    def test_new_session_and_repeat(self):
        a = corpus()
        with closing(Frozen(a, ROOT / "m3m")) as w:
            w.advance(a.later, "later")
            data = probe(w, a)
        self.assertEqual(len(data), 1)
        score = summarize(data)["all"]
        self.assertEqual(score["locations"], dict(moved=1))
        self.assertEqual(score["exact"], 1)
        self.assertEqual(score["either_read"], 1)
        self.assertEqual(score["precise_lookup"], 1)
        self.assertEqual(score["all_file_lookup"], 1)
        self.assertEqual(score["repeat"], 0)
