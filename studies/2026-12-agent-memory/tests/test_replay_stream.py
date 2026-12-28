import unittest

from replay_lab.stream import event, summarize, writer_prior


def row(name, begin, finish):
    return dict(
        id=name,
        created=begin,
        available=finish,
        repo="org/p",
        canonical="org/p",
        start=begin,
        end=finish,
        issue=name,
        pr=name,
        landing=name,
        base=name + "^",
    )


class StreamTests(unittest.TestCase):
    def test_work_in_progress_not_available_to_earlier_reader(self):
        a, b, c = row("a", 3, 7), row("b", 5, 10), row("c", 8, 11)
        group = [a, b, c]
        self.assertEqual(writer_prior(group, b), [a])
        states = {"a": "checked", "b": "unsafe_link", "c": "checked"}
        pairs = []
        for t in group:
            pairs.append(event("writer", t, writer_prior(group, t), states, states[t["id"]], "docs"))
            pairs.append(event("reader", t, [a] if t == c else [], states, "checked", "docs"))
        self.assertEqual(pairs[4]["cohort"], 2)
        self.assertEqual(len(pairs[4]["prior"]), 1)
        stats = summarize(pairs)
        self.assertEqual(stats["eligible_pairs"], 1)
        self.assertEqual(stats["no_later_reader"], 1)
        pairs[3]["prior"].append(pairs[0]["slot"])
        with self.assertRaises(ValueError):
            summarize(pairs)
