import unittest

from scale_lab.design import OUT, components, evidence, render


class Cohort(unittest.TestCase):
    def test_group_shared_earlier_commits_transitively(self):
        cases = [
            dict(commit="a", prior="b", older="d", test=1),
            dict(commit="c", prior="d", older="", test=0),
            dict(commit="e", prior="c", older="", test=1),
            dict(commit="f", prior="", older="", test=0),
            dict(commit="g", prior="", older="", test=0),
        ]
        actual = components(cases)
        self.assertEqual(actual["proxy_groups"], 3)
        self.assertEqual(actual["test_groups"], 1)
        self.assertEqual(actual["triple_groups"], 1)
        self.assertEqual(actual["largest_group"], 3)
        self.assertEqual(actual["references"][0], ("d", 2))

    def test_census_and_workload(self):
        data = evidence()
        recent = data["pool"]["recent"]
        self.assertEqual(recent["total"]["triple_groups"], 51)
        self.assertEqual(recent["total"]["proxy_groups"], 796)
        self.assertEqual(recent["django"]["changes"], 608)
        self.assertEqual(data["pool"]["older"]["total"]["references"][0][1], 229)
        self.assertEqual([r["output"] for r in data["pilot"].values()], [3345, 5518, 8991])

    def test_page(self):
        html = render()
        self.assertEqual(html, (OUT / "scale.html").read_text())
        self.assertNotIn("__PLANNING__", html)
        self.assertNotIn("<script src", html)
