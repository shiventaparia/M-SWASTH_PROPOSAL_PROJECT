"""Run the extracted launcher against a process-local, simulated USB serial adapter."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]

# Only the test child can import this fake pyserial package. The product has
# no simulation switch or route from USB diagnostics into physical acceptance.
SERIAL = '''
import os
from pathlib import Path

VERSION = "3.5"

class Serial:
    def __init__(self, port, baud, **options):
        assert port == "COM12" and baud == 921600
        if os.environ["CASE"] == "busy":
            raise PermissionError()
        self.pending = bytearray(b"KM_READY\\r\\n")

    def __enter__(self):
        return self

    def __exit__(self, *args):
        Path("closed").touch()

    def reset_input_buffer(self):
        self.pending.clear()

    def write(self, data):
        with open("commands", "ab") as log:
            log.write(data)
        if data == b"V":
            if os.environ["CASE"] == "late_boot":
                self.pending.extend(b"KM_READY\\r\\n")
            self.pending.extend(b"KM_FW " + os.environ["FW"].encode() + b"\\r\\n")
        if data == b"D":
            if os.environ["CASE"] == "unplug":
                raise OSError("disconnected")
            self.pending.extend(os.environ["REPLY"].encode())

    def read(self, size):
        if not self.pending:
            return b""
        chunk = self.pending[:size]
        del self.pending[:size]
        return bytes(chunk)
'''


# Simulate device time in the child process while keeping the real serial
# parser, timing checks, keepalives, CRC and stop logic.
MOTION_SERIAL = r"""
from binascii import crc_hqx
from functools import partial
import math
import struct
import time
import accept_hardware

class Serial(Serial):
    elapsed = 0.0
    seq = 0
    streaming = False

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        time.sleep = lambda seconds: None
        time.monotonic = lambda: self.elapsed
        accept_hardware.read_live = partial(accept_hardware.read_live, clock=time.monotonic)

    def write(self, data):
        super().write(data)
        if data == b"XV":
            self.pending.extend(b"KM_FW " + os.environ["FW"].encode() + b"\r\n")
        if data == b"M":
            self.streaming = True
        if data == b"X":
            self.streaming = False

    def read(self, size):
        if not self.streaming:
            self.elapsed += 0.1 if size > 1 else 0.001
            return super().read(size)
        case = os.environ["CASE"]
        if self.seq >= 400 and case == "dropped":
            raise OSError("unplugged")
        while len(self.pending) < size:
            t = self.seq / 100
            gyro = round(3600 * math.sin(t * 6))
            a = gyro if 2 <= t < 7 else 0
            b = gyro if 9 <= t < 14 else 0
            if case == "swapped":
                a, b = b, a
            if case == "together":
                a = b = a + b
            if case == "frozen":
                b = 0
            raw = struct.pack("<4sIIH12h320x", b"KM2!", self.seq,
                              (0xffff0000 + self.seq * 10000) & 0xffffffff, 8,
                              0, 0, 8192, 0, a, 0, 0, 2, 8192, 0, b, 0)
            self.pending.extend(raw + struct.pack("<H", crc_hqx(raw, 0xffff)))
            self.seq += 1
        self.elapsed += size / 36000
        return super().read(size)
"""


class USBTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory(prefix="KM USB ")
        cls.addClassCleanup(temp.cleanup)
        root = Path(temp.name)
        archive = root / "kit.zip"
        subprocess.run([sys.executable, "-m", "bench.package_kit", str(archive)], check=True, cwd=ROOT)
        with ZipFile(archive) as kit:
            kit.extractall(root)
        cls.kit = root / "KneeMotion-Bench"
        serial = root / "serial"
        serial.mkdir()
        (serial / "__init__.py").write_text(SERIAL + MOTION_SERIAL)
        (serial / "tools.py").write_text("""
from types import SimpleNamespace
list_ports = SimpleNamespace(comports=lambda: [SimpleNamespace(device="COM12", vid=123, pid=456)])
""")

    def check_usb(self, a="0 104 1", b="0 104 1", case="normal", outcome="RETRY",
                  commands="XVD", port="COM12", menu=False, mode="usb", extra=""):
        kit = self.kit
        reply = f"KM_IMU 68 {a}\r\nKM_IMU 69 {b}\r\nKM_DIAG_END\r\n"
        if case == "partial":
            reply = reply.split("KM_DIAG_END")[0]
        env = dict(os.environ, PYTHONPATH=str(kit.parent), CASE=case, REPLY=reply,
                   FW="old" if case == "old" else "kneemotion-km2-usb-v2")
        if os.name == "nt":
            command = ["cmd.exe", "/d", "/c", "Start-Bench-Windows.bat"]
        else:
            # Exercise the same main() on Linux, replacing only the host OS gate and reset delay.
            command = [sys.executable, "-c", "import bench_kit as k; k.WINDOWS=True; "
                       "k.time.sleep=lambda seconds: None; raise SystemExit(k.main())"]
        if not menu:
            command.append("--" + mode)
        command.extend(["--out", "runs"])
        for name in ("commands", "closed"):
            (kit / name).unlink(missing_ok=True)
        before = set(kit.glob("runs/*/summary.json"))
        result = subprocess.run(command, cwd=kit, env=env, input=(mode[0].upper() + "\n" if menu else "") + port + "\n" + extra,
                                text=True, capture_output=True, timeout=20)
        self.assertEqual(result.returncode, int(outcome in ("RETRY", "NO_RESPONSE")),
                         result.stdout + result.stderr)
        new = set(kit.glob("runs/*/summary.json")) - before
        self.assertEqual(len(new), 1, result.stdout)
        path = new.pop()
        packet = json.loads(path.read_bytes())
        self.assertEqual(packet["outcome"], outcome, result.stdout)
        self.assertEqual(packet["physical_result"], "NOT_TESTED")
        if mode == "usb":
            self.assertEqual(packet["checks"]["dual_imu"]["status"], "NOT_TESTED")
            self.assertEqual(packet["captures"], {})
        self.assertEqual(list(path.parent.iterdir()), [path])
        self.assertNotIn("PASS", result.stdout)
        self.assertEqual((kit / "closed").exists(), bool(commands))
        actual = (kit / "commands").read_text() if (kit / "commands").exists() else ""
        if commands == "stream":
            self.assertRegex(actual, r"^XVDXVMK+X$")
        else:
            self.assertEqual(actual, commands)
        return result.stdout, packet

    def test_address_matrix(self):
        absent = "2 -1 0"
        self.check_usb(absent, absent, outcome="NO_RESPONSE")
        for a, b, address in [("0 104 1", absent, "0x68"), (absent, "0 104 1", "0x69")]:
            text, packet = self.check_usb(a, b, outcome="SINGLE_ADDRESS", menu=True)
            self.assertIn("shared address", text)
            self.assertEqual(packet["sensors"][address]["who_am_i"], "0x68")
        self.check_usb(outcome="BOTH_READABLE")

    def test_motion_without_hinge(self):
        text, packet = self.check_usb(mode="motion", case="late_boot", commands="stream",
                                      outcome="MOTION_CONFIRMED", menu=True, extra="\n", port="12")
        self.assertIn("Rotate A", text)
        self.assertIn("Rotate B", text)
        report = packet["captures"]["acceptance"]
        self.assertEqual(report["timer_wraps"], 1)
        self.assertEqual(len(report["separation"]["windows"]), 2)
        self.assertEqual(report["status"], "MOTION_CONFIRMED")
        self.assertEqual(packet["checks"]["before"]["status"], "NOT_TESTED")

    def test_motion_failure_modes(self):
        for case, reason in [("swapped", "Too little movement"), ("together", "Separate the boards"),
                             ("frozen", "lacks movement"), ("dropped", "Reconnect USB")]:
            with self.subTest(case=case):
                text, packet = self.check_usb(mode="motion", case=case, commands="stream", extra="\n")
                self.assertIn(reason, text)
                self.assertEqual(packet["captures"]["acceptance"]["status"], "RETRY")
        text, packet = self.check_usb(mode="motion", b="2 -1 0")
        self.assertIn("shared address", text)
        self.assertEqual(packet["captures"], {})
        self.assertEqual(packet["checks"]["usb_check"]["status"], "SINGLE_ADDRESS")

    def test_faults(self):
        for value, reason in [("0 112 0", "UNEXPECTED_ID"), ("0 -1 0", "IDENTITY_UNREADABLE"),
                              ("5 -1 0", "BUS_ERROR"), ("0 104 0", "INIT_OR_READ_FAILED")]:
            text, _ = self.check_usb(value)
            self.assertIn(reason, text)
        self.check_usb("0 113 1")
        self.check_usb(case="partial")

    def test_port_recovery(self):
        self.assertIn("COM list", self.check_usb(port="COM4", commands="")[0])
        self.assertIn("Close Serial Monitor", self.check_usb(case="busy", commands="")[0])
        self.assertIn("flash firmware", self.check_usb(case="old", commands="XV")[0])
        self.assertIn("Reconnect", self.check_usb(case="unplug")[0])


if __name__ == "__main__":
    unittest.main()
