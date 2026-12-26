"""Smoke-test the self-contained ZIP with no host Python or Node on PATH."""
from hashlib import sha256
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]


def main(stage):
    with tempfile.TemporaryDirectory(prefix="KM offline ") as temp:
        archive = Path(temp) / "kit.zip"
        subprocess.run([sys.executable, "-m", "bench.package_kit", str(archive), "--portable", str(stage)],
                       cwd=ROOT, check=True)
        with ZipFile(archive) as kit:
            kit.extractall(temp)
        directory = Path(temp) / "KneeMotion-Bench"
        manifest = (directory / "bench-package.json").read_bytes()
        print("Portable package manifest SHA-256", sha256(manifest).hexdigest())
        system = Path(os.environ["SystemRoot"]) / "System32"
        env = dict(os.environ, PATH=str(system))
        subprocess.run([str(directory / "runtime/python.exe"), "-B", "-c",
                        "import serial, serial.tools.list_ports, bench.motion; "
                        "assert serial.VERSION == '3.5'; serial.tools.list_ports.comports()"],
                       cwd=directory, env=env, check=True)
        for _ in range(2):
            subprocess.run([str(system / "cmd.exe"), "/d", "/c", "Start-Bench-Windows.bat",
                            "--replay", "--out", "runs"], check=True, env=env, cwd=directory, timeout=30)
        summaries = list(directory.glob("runs/*/summary.json"))
        assert len(summaries) == 2
        for path in summaries:
            summary = json.loads(path.read_bytes())
            assert summary["outcome"] == "REPLAY_COMPLETE"
            assert summary["physical_result"] == "NOT_TESTED"
            assert summary["python"] == "3.13.12" and summary["node"] == "v24.14.0"
            assert summary["sha256"]["runtime/node.exe"] == json.loads(manifest)["sha256"]["runtime/node.exe"]


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve())
