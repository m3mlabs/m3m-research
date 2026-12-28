import json
import unittest

from memory_lab.episodes import BASE
from memory_lab.report import diff, encode


class Rendering(unittest.TestCase):
    def test_script_boundaries(self):
        data = {"answer": "</script><img onerror='crash'>& &lt; ✓"}
        self.assertNotIn("<", encode(data))
        self.assertEqual(json.loads(encode(data)), data)

    def test_line_diff(self):
        name = "web/welcome.py"
        change = diff({name: BASE[name].replace("Welcome", "Hello")})
        self.assertIn('-    return "Welcome, "', change)
        self.assertIn('+    return "Hello, "', change)
        self.assertEqual(diff({}), "")
