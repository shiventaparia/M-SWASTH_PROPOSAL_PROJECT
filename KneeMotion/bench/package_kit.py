"""Build a deterministic Windows bench-kit ZIP beside the requested output path."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo, ZIP_STORED, ZIP_DEFLATED

from bench.portable import add_runtime
from bench_kit import ROOT, SOURCES

DOCUMENTS = (
    "BUILD.md", "fixture/README.md", "fixture/generate.py",
    "fixture/printable/arms.pdf", "fixture/printable/scale.pdf",
    "fixture/printable/mount-A.pdf", "fixture/printable/mount-B.pdf",
    "fixture/printable/arms.svg", "fixture/printable/scale.svg",
    "fixture/printable/mount-A.svg", "fixture/printable/mount-B.svg",
)


def package(output, wheel=None, portable=None):
    files = {}
    for name in sorted((*SOURCES, *DOCUMENTS)):
        data = (ROOT / name).read_bytes()
        files[name] = data if name.endswith(".pdf") else data.replace(b"\r\n", b"\n")
    if portable:
        add_runtime(files, portable)
    if wheel:
        if wheel.name != "pyserial-3.5-py2.py3-none-any.whl":
            raise ValueError("Supply the pyserial 3.5 universal wheel.")
        files[f"wheels/{wheel.name}"] = wheel.read_bytes()
    files["bench-package.json"] = (json.dumps({
        "schema": 1, "sha256": {name: sha256(data).hexdigest() for name, data in files.items()},
    }, indent=2) + "\n").encode("utf-8")
    with ZipFile(output, "x") as archive:
        for name, data in sorted(files.items()):
            entry = ZipInfo(f"KneeMotion-Bench/{name}", date_time=(1980, 1, 1, 0, 0, 0))
            entry.create_system = 0
            archive.writestr(entry, data, compress_type=ZIP_DEFLATED if portable else ZIP_STORED)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path, help="Path to a new ZIP file")
    options = parser.add_mutually_exclusive_group()
    options.add_argument("--pyserial-wheel", type=Path)
    options.add_argument("--portable", type=Path, help="Directory staged by python -m bench.portable")
    args = parser.parse_args()
    try:
        package(args.output, args.pyserial_wheel, args.portable)
    except (OSError, ValueError) as exc:
        parser.exit(1, f"{exc}\n")
