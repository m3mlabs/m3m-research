import unittest

from forward_lab.ordinary import position


def read(**values):
    event = dict(tool="Read", action="src/code.py", result="first\npart\nsecond", batch=1, error="")
    return dict(event, **values)


class OrdinaryEvidence(unittest.TestCase):
    def test_only_pre_edit_ordinary_output_counts(self):
        def match(events, edit=None):
            return position({"tools": events}, "src/code.py", {1: "first part", 3: "second"}, edit)

        self.assertEqual(match([read()]), 1)
        self.assertEqual(match([read(), read(batch=2)], 2), 1)
        self.assertEqual(match([read(tool="Bash", action="git show HEAD:src/code.py")]), 1)
        self.assertEqual(match([read(tool="Grep", action="src", result="code.py first part second")]), 1)
        self.assertIsNone(match([read(), read()], 2))
        self.assertIsNone(match([read()], 1))
        self.assertIsNone(match([read(result="first part"), read(result="second")]))
        for invalid in [
            read(action="m3m lookup code.py", tool="Bash"),
            read(result="", hook="first part second"),
            read(error="blocked"),
            read(tool="Edit"),
            read(action="another.py"),
        ]:
            self.assertIsNone(match([invalid]))
