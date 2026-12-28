import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from memory_lab.validate import unpack


class Archive(unittest.TestCase):
    def test_private_raw_history_and_path_escapes_rejected(self):
        for name in ["history/00-writer.json", "pilot/../other", "/pilot/bad", "summary.json"]:
            with self.subTest(name=name), TemporaryDirectory() as tmp:
                root = Path(tmp)
                path = root / "study.zip"
                with ZipFile(path, "w") as z:
                    z.writestr(name, "{}")
                with self.assertRaises(ValueError):
                    unpack(path, root, {"history", "pilot"})

    def test_no_existing_outputs_overwritten(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            path = root / "study.zip"
            with ZipFile(path, "w") as z:
                z.writestr("history/summary.json", "{}")
            unpack(path, root, {"history"})
            with self.assertRaises(ValueError):
                unpack(path, root, {"history"})
