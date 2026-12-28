import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from memory_lab.episodes import BY_NAME
from memory_lab.replicate import POINTER, TextBridge, compare_pointer, pointer_study
from memory_lab.run import SEEDS, read, run_block
from memory_lab.workspace import ROOT


class ReadOne:
    def session(self):
        return []

    def complete(self, state, messages, *args):
        if state:
            reply = "No changes."
        else:
            state.append(1)
            reply = (
                "<tool_call><function=read><parameter=path>jobs/reminders.py"
                "</parameter></function></tool_call>"
            )
        return reply, dict(input_hash="same", prompt=20, prefill=20, generated=2, finish="stop")


class Replication(unittest.TestCase):
    def test_text_only_contract_and_last_position(self):
        class Hidden:
            def __getitem__(self, indices):
                return indices

        network = SimpleNamespace(model=lambda ids, cache: Hidden(), lm_head=lambda x: x)
        bridge = TextBridge(network)
        self.assertIsNone(bridge.get_input_embeddings([], None).inputs_embeds)
        self.assertRaises(AssertionError, bridge.get_input_embeddings, [], [0])
        output = bridge.language_model([], cache=[], logits_to_keep=1)
        self.assertEqual(output.logits, (slice(None), slice(-1, None), slice(None)))

    def test_pointer_reads_real_mem_and_shares_blind_reminder_patch(self):
        cases = [BY_NAME["hosted"], BY_NAME["onsite"]]
        with tempfile.TemporaryDirectory() as root:
            original = Path(root) / "original"
            pointer = Path(root) / "pointer"
            original.mkdir()
            pointer.mkdir()
            binary = ROOT / "m3m"
            with (
                patch("memory_lab.replicate.CASES", cases),
                patch("memory_lab.replicate.SEEDS", SEEDS[:1]),
            ):
                run_block(original, ReadOne(), binary, 0, cases)
                pointer_study(ReadOne(), pointer, binary)
                report = compare_pointer(original, pointer)
                for case in ("hosted", "onsite"):
                    self.assertEqual(report[case]["delivered"], 1)
                    self.assertEqual(report[case]["same_first_calls"], 1)
                trace = read(pointer / "00-onsite-pointer.json")
                self.assertEqual(trace["reused"], "00-hosted-pointer.json")
                self.assertIn(POINTER, trace["actions"][0]["hook"])
                self.assertNotIn("gateway", trace["actions"][0]["hook"])
