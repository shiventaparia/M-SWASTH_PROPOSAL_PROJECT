"""Synthetic KM2 replay and serial transport tests."""
from binascii import crc_hqx
import json
import math
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from accept_hardware import Capture, read_live, replay


def stream(*, count=501, skip=(), freeze=False, wrap=False, corrupt=None):
    packets = [b"KM_READY\r\nKM_FW fixture-v1\r\n"]
    for seq in range(count):
        if seq in skip:
            continue
        t = (0xFFFFA000 if wrap else 100_000) + seq * 10_000
        gy = round(3800 * math.sin(seq / 15))
        thigh = (0, 0, 8192, 0, gy, 0)
        shin = (0, 20, 8192, 0, 0 if freeze else gy * 2, 0)
        payload = struct.pack("<4sIIH12h320x", b"KM2!", seq, t & 0xFFFFFFFF, 8, *thigh, *shin)
        crc = crc_hqx(payload, 0xFFFF) ^ int(seq == corrupt)
        packets.append(payload + struct.pack("<H", crc))
    return b"".join(packets)


class ReplayTests(unittest.TestCase):
    def assess(self, **opts):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.bin"
            path.write_bytes(stream(**opts))
            capture = Capture()
            result = replay(path, 5, capture)
            return capture.report(5, result)

    def test_valid(self):
        r = self.assess()
        self.assertEqual((r["status"], r["firmware_id"], r["effective_hz"]), ("PASS", "fixture-v1", 100))
        self.assertEqual(r["device_duration_seconds"], 5)
        self.assertEqual(r["sensors"]["thigh_0x68"]["usable_samples"], 501)
        self.assertEqual(r["sensors"]["shin_0x69"]["usable_samples"], 501)

    def test_loss_and_corrupt(self):
        r = self.assess(skip=(0, 100, 101), corrupt=240)
        self.assertEqual((r["status"], r["missing_sequence_frames"], r["bad_crc_candidates"]), ("RETRY", 4, 1))

    def test_frozen_shin(self):
        r = self.assess(freeze=True)
        self.assertEqual(r["status"], "RETRY")
        self.assertEqual(r["sensors"]["shin_0x69"]["unique_samples"], 1)
        self.assertTrue(any("shin_0x69 lacks movement" in reason for reason in r["retry_reasons"]))

    def test_truncated_capture(self):
        r = self.assess(count=125)
        self.assertEqual(r["status"], "RETRY")
        self.assertIn("ended early", r["termination"])

    def test_timer_wrap(self):
        r = self.assess(wrap=True)
        self.assertEqual((r["status"], r["timer_wraps"], r["effective_hz"]), ("PASS", 1, 100))

    def test_live_disconnect_sends_stop(self):
        class Port:
            now = 0.0
            commands = []
            sent = False

            def read(self, size):
                self.now += 0.1
                if b"M" not in self.commands:
                    return b""
                if not self.sent:
                    self.sent = True
                    return stream(count=3)
                if b"K" in self.commands:
                    raise OSError("simulated unplug")
                return b""

            def write(self, data):
                self.commands.append(data)

        port, capture = Port(), Capture()
        termination = read_live(port, 5, capture, clock=lambda: port.now)
        self.assertEqual(port.commands, [b"XV", b"M", b"K", b"X"])
        self.assertIn("simulated unplug", termination)
        self.assertEqual(capture.report(5, termination)["status"], "RETRY")

    def test_live_success_with_fragmented_serial_reads(self):
        class Port:
            now = 0.0

            def __init__(self):
                self.commands = []
                self.packets = memoryview(stream(wrap=True).split(b"\r\n", 2)[2])
                self.offset = 0
                self.boot_pending = False

            def read(self, size):
                self.now += 0.005
                if self.boot_pending:
                    self.boot_pending = False
                    return b"KM_FW fixture-live\r\n"
                if b"M" not in self.commands:
                    return b""
                offset = self.offset
                self.offset += 197
                return self.packets[offset:self.offset]

            def write(self, data):
                self.commands.append(data)
                if data == b"XV":
                    self.boot_pending = True

        port, capture = Port(), Capture()
        termination = read_live(port, 5, capture, clock=lambda: port.now)
        report = capture.report(5, termination)
        self.assertEqual((report["status"], report["firmware_id"]), ("PASS", "fixture-live"))
        self.assertEqual(port.commands[-1], b"X")
        self.assertIn(b"K", port.commands)

    def test_cli_saves_report_and_returns_retry_code(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "fixture.bin"
            path.write_bytes(stream(freeze=True))
            run = subprocess.run([sys.executable, str(ROOT / "accept_hardware.py"),
                                  "--replay", str(path), "--seconds", "5", "--out", tmp],
                                 capture_output=True, check=False)
            self.assertEqual(run.returncode, 1, run.stderr.decode())
            reports = list(Path(tmp).glob("kneemotion-*.json"))
            self.assertEqual(len(reports), 1)
            self.assertEqual(json.loads(reports[0].read_text(encoding="utf8"))["status"], "RETRY")


if __name__ == "__main__":
    unittest.main()
