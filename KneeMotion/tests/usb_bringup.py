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
        (serial / "__init__.py").write_text(SERIAL)
        (serial / "tools.py").write_text("""
from types import SimpleNamespace
list_ports = SimpleNamespace(comports=lambda: [SimpleNamespace(device="COM12", vid=123, pid=456)])
""")

    def check_usb(self, a="0 104 1", b="0 104 1", case="normal", outcome="RETRY",
                  commands="XVD", port="COM12", menu=False):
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
            command.append("--usb")
        command.extend(["--out", "runs"])
        for name in ("commands", "closed"):
            (kit / name).unlink(missing_ok=True)
        before = set(kit.glob("runs/*/summary.json"))
        result = subprocess.run(command, cwd=kit, env=env, input=("U\n" if menu else "") + port + "\n",
                                text=True, capture_output=True, timeout=20)
        self.assertEqual(result.returncode, int(outcome in ("RETRY", "NO_RESPONSE")),
                         result.stdout + result.stderr)
        new = set(kit.glob("runs/*/summary.json")) - before
        self.assertEqual(len(new), 1, result.stdout)
        path = new.pop()
        packet = json.loads(path.read_bytes())
        self.assertEqual(packet["outcome"], outcome, result.stdout)
        self.assertEqual(packet["physical_result"], "NOT_TESTED")
        self.assertEqual(packet["checks"]["dual_imu"]["status"], "NOT_TESTED")
        self.assertEqual(packet["captures"], {})
        self.assertEqual(list(path.parent.iterdir()), [path])
        self.assertNotIn("PASS", result.stdout)
        self.assertEqual((kit / "closed").exists(), bool(commands))
        self.assertEqual((kit / "commands").read_text() if (kit / "commands").exists() else "", commands)
        return result.stdout, packet

    def test_address_matrix(self):
        absent = "2 -1 0"
        self.check_usb(absent, absent, outcome="NO_RESPONSE")
        for a, b, address in [("0 104 1", absent, "0x68"), (absent, "0 104 1", "0x69")]:
            text, packet = self.check_usb(a, b, outcome="SINGLE_ADDRESS", menu=True)
            self.assertIn("shared address", text)
            self.assertEqual(packet["sensors"][address]["who_am_i"], "0x68")
        self.check_usb(outcome="BOTH_READABLE")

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
