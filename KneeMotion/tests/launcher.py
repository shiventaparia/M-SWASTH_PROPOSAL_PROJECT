"""Run with python3 tests/launcher.py from the KneeMotion directory."""
from http.client import HTTPConnection
from pathlib import Path
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]


class LauncherTest(unittest.TestCase):
    def test_preflight_does_not_start_server(self):
        result = subprocess.run(
            [sys.executable, str(ROOT / "serve.py"), "--check"],
            capture_output=True, text=True, timeout=5,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Hardware has not been checked", result.stdout)

    def test_local_entry_point(self):
        with subprocess.Popen(
            [sys.executable, str(ROOT / "serve.py"), "--no-browser", "--port", "0"],
            cwd=ROOT.parent, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        ) as process:
            try:
                url = process.stdout.readline().split()[1]
                self.assertTrue(url.startswith("http://127.0.0.1:"))
                conn = HTTPConnection(url.split("//", 1)[1].rstrip("/"), timeout=5)
                try:
                    for route, name in [("/", "index.html"), ("/analysis.js", "analysis.js"),
                                         ("/screening.js", "screening.js"), ("/dashboard.js", "dashboard.js"), ("/serial.js", "serial.js")]:
                        conn.request("GET", route)
                        result = conn.getresponse()
                        self.assertEqual(result.status, 200)
                        self.assertEqual(result.read(), (ROOT / name).read_bytes())
                        self.assertEqual(result.getheader("Cache-Control"), "no-store")
                    conn.request("HEAD", "/")
                    result = conn.getresponse()
                    self.assertEqual(result.status, 200)
                    self.assertEqual(result.read(), b"")
                    conn.request("GET", "/serve.py")
                    result = conn.getresponse()
                    self.assertEqual(result.status, 404)
                    result.read()
                finally:
                    conn.close()
            finally:
                process.terminate()
                process.wait(timeout=5)


if __name__ == "__main__":
    unittest.main()
