import unittest

from dock import bundles, console, labels, printfeed, receiving, reconcile


class ReleaseChecks(unittest.TestCase):
    def test_simple_pallet(self):
        row = {"pallet": "208B", "description": "Apricots"}
        self.assertEqual(labels.printed_lines(row), ["Pallet 208B", "Apricots"])
        self.assertEqual(labels.pallet_card(row)["barcode"], "208B")

    def test_tote(self):
        self.assertEqual(labels.tote_card({"tote": "T45", "description": "Salt"})["heading"], "Tote T45")

    def test_no_empty_envelopes(self):
        self.assertEqual(bundles.split_upload("strand", []), [])
        self.assertEqual(bundles.split_upload("strand", [42]), [[42]])

    def test_unknown_service(self):
        parts = bundles.split_upload("adhoc", list(range(11)))
        self.assertEqual(list(map(len, parts)), [10, 1])

    def test_quotes(self):
        self.assertEqual(bundles.quote_batches("strand", [1, 2]), [[1, 2]])

    def test_title(self):
        self.assertEqual(console.pending_heading(0), "0 pallets waiting")
        self.assertEqual(console.pending_heading(1), "1 pallet waiting")
        self.assertEqual(console.pending_heading(2), "2 pallets waiting")

    def test_printing(self):
        self.assertEqual(printfeed.name_for_printer("poplar", "Théo"), "Théo")
        self.assertEqual(printfeed.name_for_printer("tulip", "Cole"), "Cole")

    def test_no_double_posting(self):
        row = dict(depot="T", manifest="M8", line=3, count=2, bin="D1")
        self.assertEqual(len(receiving.accept([row, row], set())), 1)

    def test_new_uploads(self):
        row = dict(warehouse="B", consignment="A", position=2, quantity=5, location="P")
        restored = reconcile.missing_lines([row], set())
        self.assertEqual(restored[0]["units"], 5)
