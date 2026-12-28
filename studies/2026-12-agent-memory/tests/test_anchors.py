import unittest

from memory_lab.anchors import DOCUMENT, observe, variants
from memory_lab.episodes import BY_NAME
from memory_lab.workspace import ROOT


class AnchorEffect(unittest.TestCase):
    def test_mentioning_inventory_does_not_subscribe_to_inventory_changes(self):
        ep = BY_NAME["upgrade"]
        item = dict(
            spans=[ep.focus + ":2-3"],
            reason="Crane drops rows past 250. Check records/OPS-92.txt before changing this.",
        )
        interventions = variants(item, DOCUMENT + ":2-3")
        self.assertEqual(interventions["code"], item)
        self.assertEqual(interventions["code"]["reason"], interventions["both"]["reason"])
        heads = set()
        for source, mem in interventions.items():
            for path in (DOCUMENT, ep.focus):
                result = observe(ep, mem, ROOT / "m3m", path)
                heads.add(result["head"])
                self.assertEqual(result["drift"], source == "both")
                self.assertEqual(result["delivered"], source == "both" or path == ep.focus)
                self.assertEqual(result["broken"], source == "both")
        self.assertEqual(len(heads), 1)
