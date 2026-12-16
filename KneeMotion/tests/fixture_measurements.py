"""Verify deterministic print templates and paired synthetic measurements."""
import copy
import json
import sys
import tempfile
import unittest
from pathlib import Path
from xml.etree import ElementTree

FIXTURE = Path(__file__).resolve().parents[1] / "fixture"
sys.path.insert(0, str(FIXTURE))
from compare import evaluate, load
from generate import generate, validate


class FixtureTests(unittest.TestCase):
    def test_printable_templates_match(self):
        cfg = json.loads((FIXTURE / "dimensions.json").read_text())
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            generate(cfg, path)
            for sheet in ("arms", "scale", "mount-A", "mount-B"):
                expected = FIXTURE / "printable" / f"{sheet}.svg"
                generated = path / expected.name
                self.assertEqual(generated.read_bytes(), expected.read_bytes())
                svg = ElementTree.parse(generated).getroot()
                self.assertEqual((svg.attrib["width"], svg.attrib["height"]), ("210mm", "297mm"))
            # Reject a substituted PCB hole that would overlap the small locating pin.
            cfg["A"]["board_holes_xy"][0] = cfg["A"]["key_holes_xy"][0]
            with self.assertRaises(ValueError):
                validate(cfg)

    def test_errors_use_actual_reference_and_paired_change(self):
        groups = load(FIXTURE / "synthetic-readings.csv")
        result = evaluate(groups)
        self.assertAlmostEqual(result["aggregate"]["mae_before_deg"], 1.5)
        self.assertAlmostEqual(result["aggregate"]["mae_after_deg"], 2.0)
        at30 = next(x for x in result["readings"] if x["target_deg"] == 30)
        self.assertAlmostEqual(at30["device_change_deg"], 1.6)
        self.assertAlmostEqual(at30["reference_change_deg"], 0.6)
        self.assertAlmostEqual(at30["paired_error_change_deg"], 1.0)

    def test_incomplete_pair_is_rejected(self):
        groups = copy.deepcopy(load(FIXTURE / "synthetic-readings.csv"))
        next(iter(groups.values())).pop((0, "after"))
        with self.assertRaisesRegex(ValueError, "Incomplete pair"):
            evaluate(groups)


if __name__ == "__main__":
    unittest.main()
