"""Exercise the shipped bench entry point from an extracted package."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]


class BenchKitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp = tempfile.TemporaryDirectory(prefix="KneeMotion offline ")
        cls.addClassCleanup(cls.temp.cleanup)
        cls.root = Path(cls.temp.name)
        first, second = (cls.root / name for name in ("first.zip", "second.zip"))
        for path in (first, second):
            subprocess.run([sys.executable, "-m", "bench.package_kit", str(path)], cwd=ROOT,
                           check=True, timeout=15)
        if first.read_bytes() != second.read_bytes():
            raise AssertionError("Package ZIPs differ for the same source.")
        with ZipFile(first) as archive:
            archive.extractall(cls.root)
        cls.kit = cls.root / "KneeMotion-Bench"

    def setUp(self):
        self.case = self.root / self._testMethodName
        self.case.mkdir()
        self.packets = self.case / "packets"

    def run_kit(self, *args, input_text="", kit=None):
        kit = kit or self.kit
        # Exercise the actual batch launcher when Windows is available.
        command = (["cmd.exe", "/d", "/c", "Start-Bench-Windows.bat"] if os.name == "nt"
                   else [sys.executable, str(kit / "bench_kit.py")])
        before = set(self.packets.glob("*/summary.json"))
        result = subprocess.run([*command, "--out", str(self.packets), *map(str, args)],
                                cwd=kit, input=input_text, capture_output=True, text=True, timeout=30)
        new = set(self.packets.glob("*/summary.json")) - before
        self.assertEqual(len(new), 1, (result.stdout, result.stderr))
        path = new.pop()
        summary = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(summary["run_id"], path.parent.name)
        return result, path, summary

    def synthetic_files(self):
        fixture = self.case / "synthetic files"
        subprocess.run([sys.executable, "-m", "bench.synthetic", str(fixture)], cwd=self.kit,
                       check=True, timeout=15)
        return fixture

    def test_valid_replay_and_rerun_preserve_packets(self):
        first, first_path, summary = self.run_kit(input_text="P\n")
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertIn("SYNTHETIC REPLAY", first.stdout)
        self.assertEqual((summary["outcome"], summary["physical_result"]), ("REPLAY_COMPLETE", "NOT_TESTED"))
        self.assertFalse(summary["raw_capture_opt_in"])
        self.assertEqual({p.name for p in first_path.parent.iterdir()}, {"summary.json", "readings.csv"})
        self.assertEqual(summary["worksheet_comparison"]["aggregate"]["paired_targets"], 4)
        self.assertEqual(summary["checks"]["remount"]["status"], "NOT_TESTED")
        self.assertTrue(all(value["status"] != "PASS" for value in summary["checks"].values()))
        self.assertTrue(all(value["status"] == "REPLAY_OK" for value in summary["captures"].values()))
        files = {item: hashlib.sha256(item.read_bytes()).hexdigest() for item in first_path.parent.iterdir()}

        second, second_path, repeated = self.run_kit("--replay", self.synthetic_files())
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertNotEqual(first_path, second_path)
        self.assertEqual(summary["holds"], repeated["holds"])
        self.assertEqual(summary["worksheet_comparison"]["aggregate"],
                         repeated["worksheet_comparison"]["aggregate"])
        for item, digest in files.items():
            self.assertEqual(hashlib.sha256(item.read_bytes()).hexdigest(), digest)

    def test_corrupt_crc_in_after_capture(self):
        fixture = self.synthetic_files()
        after = fixture / "after.bin"
        contents = bytearray(after.read_bytes())
        contents[1000] ^= 1
        after.write_bytes(contents)
        run, path, summary = self.run_kit("--replay", fixture)
        self.assertEqual(run.returncode, 1)
        self.assertEqual((summary["outcome"], summary["physical_result"]), ("RETRY", "NOT_TESTED"))
        self.assertEqual(summary["checks"]["before"]["status"], "REPLAY_OK")
        self.assertEqual(summary["checks"]["after"]["status"], "RETRY")
        self.assertEqual(summary["checks"]["worksheet"]["status"], "NOT_TESTED")
        self.assertEqual(summary["captures"]["after"]["bad_crc_candidates"], 1)
        self.assertFalse((path.parent / "readings.csv").exists())

    def test_missing_capture(self):
        fixture = self.synthetic_files()
        (fixture / "acceptance.bin").unlink()
        run, _, summary = self.run_kit("--replay", fixture)
        self.assertEqual(run.returncode, 1)
        self.assertEqual(summary["physical_result"], "NOT_TESTED")
        self.assertIn("acceptance.bin", summary["checks"]["dual_imu"]["reason"])
        self.assertEqual(summary["checks"]["before"]["status"], "NOT_TESTED")

    def test_trailing_corruption_retried(self):
        fixture = self.synthetic_files()
        with (fixture / "before.bin").open("ab") as stream:
            stream.write(b"KM")
        run, _, summary = self.run_kit("--replay", fixture)
        self.assertEqual(run.returncode, 1)
        self.assertEqual(summary["captures"]["before"]["trailing_bytes"], 2)
        self.assertEqual(summary["outcome"], "RETRY")

    def test_damaged_installation(self):
        kit = self.case / "altered kit"
        shutil.copytree(self.kit, kit)
        with (kit / "analysis.js").open("ab") as stream:
            stream.write(b"\n// Mismatch\n")
        run, _, summary = self.run_kit("--replay", kit=kit)
        self.assertEqual(run.returncode, 1)
        self.assertIn("analysis.js", summary["checks"]["installation"]["reason"])
        self.assertEqual(summary["checks"]["dual_imu"]["status"], "NOT_TESTED")

    def test_abort_preserves_incomplete_packet(self):
        run, _, summary = self.run_kit("--real", input_text="Q\n")
        self.assertEqual(run.returncode, 1)
        self.assertEqual((summary["outcome"], summary["physical_result"]), ("ABORTED", "RETRY"))
        self.assertEqual(summary["checks"]["dual_imu"]["status"], "NOT_TESTED")


if __name__ == "__main__":
    unittest.main()
