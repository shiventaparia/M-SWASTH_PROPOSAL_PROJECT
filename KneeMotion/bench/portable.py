"""Build-time inputs for a self-contained Windows x64 kit. Only the builder uses the network."""
from hashlib import sha256
from pathlib import Path
from urllib.request import urlopen
from urllib.error import HTTPError, URLError
from time import sleep
from zipfile import ZipFile

PYTHON = "python-3.13.12-embed-amd64.zip"
NODE = "node-v24.14.0-win-x64"
SERIAL = "pyserial-3.5-py2.py3-none-any.whl"
LICENSE = "pyserial-LICENSE.txt"
INPUTS = {
    PYTHON: (f"https://www.python.org/ftp/python/3.13.12/{PYTHON}",
             "76f238f606250c87c6beac75dccd35ee99070a13490555936abb6cb64ecce3d0"),
    NODE + ".zip": (f"https://nodejs.org/dist/v24.14.0/{NODE}.zip",
                    "313fa40c0d7b18575821de8cb17483031fe07d95de5994f6f435f3b345f85c66"),
    SERIAL: ("https://files.pythonhosted.org/packages/07/bc/587a445451b253b285629263eb51c2d8e9bcea4fc97826266d186f96f558/" + SERIAL,
             "c4451db6ba391ca6ca299fb3ec7bae67a5c55dde170964c7a14ceefec02f2cf0"),
    LICENSE: ("https://raw.githubusercontent.com/pyserial/pyserial/v3.5/LICENSE.txt",
              "f91cb9813de6a5b142b8f7f2dede630b5134160aedaeaf55f4d6a7e2593ca3f3"),
}


def verify(path):
    if sha256(path.read_bytes()).hexdigest() != INPUTS[path.name][1]:
        raise ValueError(f"Incorrect SHA-256 for {path.name}. Replace the staged file.")


def add_runtime(files, stage):
    for name in INPUTS:
        verify(stage / name)
    with ZipFile(stage / PYTHON) as python:
        for name in python.namelist():
            files["runtime/" + name] = python.read(name)
    # Isolated Python sees only its standard library, bundled modules and kit.
    files["runtime/python313._pth"] = b"python313.zip\r\n.\r\n..\r\n"
    with ZipFile(stage / SERIAL) as wheel:
        for name in wheel.namelist():
            if name.startswith("serial/") and name.endswith(".py"):
                files["runtime/" + name] = wheel.read(name)
    files["runtime/" + LICENSE] = (stage / LICENSE).read_bytes()
    with ZipFile(stage / (NODE + ".zip")) as node:
        files["runtime/node.exe"] = node.read(NODE + "/node.exe")
        files["runtime/node-LICENSE.txt"] = node.read(NODE + "/LICENSE")


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    stage = parser.parse_args().stage
    stage.mkdir(exist_ok=True, parents=True)
    for name, (url, digest) in INPUTS.items():
        path = stage / name
        if not path.exists():
            for attempt in range(3):
                try:
                    with urlopen(url, timeout=90) as stream:
                        data = stream.read()
                    break
                except (HTTPError, URLError, TimeoutError) as error:
                    if attempt == 2 or (isinstance(error, HTTPError) and error.code not in (429, 500, 502, 503, 504)):
                        raise
                    print(f"Transient download failure for {name}; retry {attempt+1}/2", flush=True)
                    sleep(2 ** (attempt+1))
            if sha256(data).hexdigest() != digest:
                raise ValueError(f"Unexpected download for {name}.")
            with path.open("xb") as target:
                target.write(data)
        verify(path)
        print(f"Verified {name}")
