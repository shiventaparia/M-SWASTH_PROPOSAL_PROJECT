"""Generate the labeled offline replay fixture. Contains no acquired data."""
from binascii import crc_hqx
import math
from pathlib import Path
import struct

from .protocol import ACCEPTANCE_SECONDS, CAPTURES, HOLDS, STAGE_SECONDS

FIRMWARE = "synthetic-km2-bench-example"


def make_capture(name):
    acceptance = name == "acceptance"
    seconds = ACCEPTANCE_SECONDS if acceptance else STAGE_SECONDS
    packets = bytearray(f"KM_FW {FIRMWARE}\r\n".encode("ascii"))
    for seq in range(seconds * 100 + 1):
        t = seq / 100
        if acceptance:
            gyro = round(3500 * math.sin(t * 5))
            a = (0, 0, 8192, 0, gyro, 0)
            b = (0, 20, 8192, 0, gyro * 2, 0)
        else:
            angle, velocity, previous = 0, 0, 0
            for target, cue, _ in HOLDS:
                if t >= cue:
                    angle = previous + (target - previous) * min((t - cue) / 2, 1)
                    velocity = (target - previous) / 2 if t < cue + 2 else 0
                previous = target
            rad = math.radians(angle)
            a = (0, 0, 8192 + seq % 2, 0, 0, 0)
            b = (round(8192 * math.sin(rad)), 0, round(8192 * math.cos(rad)),
                 0, round(-65.5 * velocity), 0)
        frame = struct.pack("<4sIIH12h320x", b"KM2!", seq, 100_000 + seq * 10_000, 8, *a, *b)
        packets.extend(frame)
        packets.extend(struct.pack("<H", crc_hqx(frame, 0xFFFF)))
    return bytes(packets)


def write_example(directory):
    directory.mkdir(parents=True)
    for name in CAPTURES:
        with (directory / f"{name}.bin").open("xb") as stream:
            stream.write(make_capture(name))


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, help="New destination")
    write_example(parser.parse_args().directory)
