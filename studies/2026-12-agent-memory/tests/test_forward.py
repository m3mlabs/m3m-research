import tempfile
import unittest
from collections import Counter, defaultdict
from pathlib import Path

from forward_lab.setup import PROMPT, canonical, diff, request, sample, schedule, store_digest
from forward_lab.write import base, folder


class Design(unittest.TestCase):
    def test_assignment(self):
        jobs = schedule()
        self.assertEqual(len(jobs), 72)
        self.assertEqual(jobs, schedule())
        self.assertEqual(set(sample()), set(range(1, 37)))
        by_id = defaultdict(list)
        for i, model, arm in jobs:
            by_id[i].append((model, arm))
        for i, pair in by_id.items():
            self.assertEqual(pair[0][0], pair[1][0])
            self.assertEqual({a for _, a in pair}, {"usual", "asked"})
            self.assertNotEqual(folder(Path("data"), i, "asked"), base(Path("data"), i))
        for block in [jobs[:36], jobs[36:]]:
            self.assertEqual(len(set(i for i, _, _ in block)), 36)
            counts = Counter(
                (sample()[i]["project"], sample()[i]["production"], m, a) for i, m, a in block
            )
            self.assertEqual(len(counts), 24)
            for (_, production, _, _), n in counts.items():
                self.assertEqual(n, 2 if production else 1)

    def test_prompt_no_future_hint(self):
        for x in sample().values():
            text = request(x["project"], "usual")
            self.assertNotIn(x["commit"], text)
            self.assertNotIn("m3m", text)
            self.assertEqual(request(x["project"], "asked"), text + PROMPT)
        with self.assertRaises(ValueError):
            request("black", "other")

    def test_changes(self):
        a = dict(id="alpha", reason="old", spans=[{"path": "docs"}])
        b = dict(a, id="beta")
        self.assertEqual(canonical([a]), canonical([b]))
        self.assertNotEqual(canonical([a]), canonical([a, b]))
        c = dict(a, reason="new")
        self.assertEqual(diff([a], [c]), [c])
        self.assertEqual(diff([a, b], [b, a]), [])
        d = dict(a, spans=[{"path": "src"}])
        self.assertEqual(diff([a], [d]), [d])
        self.assertEqual(diff([a, b], [a]), [])

    def test_freeze_includes_paths_and_bytes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            f = root / "store"
            f.write_bytes(b"one")
            first = store_digest(root)
            f.write_bytes(b"two")
            second = store_digest(root)
            self.assertNotEqual(first, second)
            f.rename(root / "other")
            self.assertNotEqual(second, store_digest(root))
