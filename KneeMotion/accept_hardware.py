"""Capture and assess single-leg KneeMotion packets locally."""
import argparse
from binascii import crc_hqx
from datetime import datetime, timezone
import json
from pathlib import Path
import re
import struct
import time
from statistics import median

MAGIC = b"KM2!"
FRAME_BYTES = 360
MOTION = struct.Struct("<4sIIH12h")
BAUD = 921600
MIN_SECONDS = 5
MAX_SECONDS = 120
MIN_GYRO_SPAN_DPS = 20
MASK = 0xFFFFFFFF


class Capture:
    def __init__(self, on_frame=None):
        self.on_frame = on_frame
        self.pending = bytearray()
        self.boot = bytearray()
        self.corrupt = 0
        self.skipped_bytes = 0
        self.frames = []

    def feed(self, data):
        self.pending.extend(data)
        while len(self.pending) >= len(MAGIC):
            start = self.pending.find(MAGIC)
            if start != 0:
                count = start if start > 0 else len(self.pending) - 3
                if not self.frames and self.corrupt == 0:
                    self.boot.extend(self.pending[:min(count, 4096 - len(self.boot))])
                else:
                    self.skipped_bytes += count
                del self.pending[:count]
                continue
            if len(self.pending) < FRAME_BYTES:
                break
            frame = self.pending[:FRAME_BYTES]
            if crc_hqx(frame[:-2], 0xFFFF) != int.from_bytes(frame[-2:], "little"):
                self.corrupt += 1
                del self.pending[0]
                continue
            self.frames.append(MOTION.unpack_from(frame)[1:])
            if self.on_frame is not None:
                self.on_frame(frame)
            del self.pending[:FRAME_BYTES]

    def report(self, target, termination, *, require_movement=True):
        frames = self.frames
        reasons = []
        missing = seq_errors = timestamp_errors = wraps = 0
        duration_us = 0
        intervals = []
        if frames:
            if 0 < frames[0][0] <= MAX_SECONDS * 110:
                missing = frames[0][0]
            elif frames[0][0]:
                seq_errors += 1
            for prev, frame in zip(frames, frames[1:]):
                gap = (frame[0] - prev[0]) & MASK
                if 1 <= gap <= MAX_SECONDS * 110:
                    missing += gap - 1
                else:
                    seq_errors += 1
                dt = (frame[1] - prev[1]) & MASK
                if 0 < dt <= 2_000_000:
                    intervals.append(dt / 1000)
                    duration_us += dt
                    wraps += frame[1] < prev[1]
                else:
                    timestamp_errors += 1
        duration = duration_us / 1_000_000
        rate = (len(frames) - 1) / duration if duration else None
        # A read can stop between packets. Treat trailing bytes as separate evidence.
        if termination != "complete":
            reasons.append(termination)
        if duration < target:
            reasons.append("Capture stopped before the requested device duration.")
        if rate is None or not 95 <= rate <= 105:
            reasons.append("Effective frame rate outside 95–105 Hz.")
        if intervals and max(intervals) > 30:
            reasons.append("Device timestamp gap exceeds 30 ms.")
        if missing or self.corrupt or self.skipped_bytes:
            reasons.append("Packet loss or corruption. Check the USB cable and serial port.")
        if seq_errors or timestamp_errors:
            reasons.append("Unexpected sequence or timestamp change. Check for a board reset.")
        invalid_mode = sum((frame[2] & ~3) != 8 for frame in frames)
        if invalid_mode:
            reasons.append("Unexpected status bits. Flash the single-leg sketch and use motion-only mode.")

        sensors = {}
        for index, name in enumerate(("thigh_0x68", "shin_0x69")):
            offset = 3 + 6 * index
            good = [frame[offset:offset + 6] for frame in frames if frame[2] == 8]
            errors = sum(bool(frame[2] & (1 << index)) for frame in frames)
            spans = [max(axis) - min(axis) for axis in zip(*good)]
            gyro_span = max(spans[3:], default=0) / 65.5
            saturated = sum(any(abs(value) >= 32760 for value in row) for row in good)
            sensors[name] = {
                "usable_samples": len(good), "read_error_frames": errors,
                "unique_samples": len(set(good)), "accel_axis_spans_g": [v / 8192 for v in spans[:3]],
                "gyro_axis_spans_dps": [v / 65.5 for v in spans[3:]],
                "saturated_samples": saturated,
            }
            if errors:
                reasons.append(f"{name} reported I²C read failures. Check power, wiring and AD0.")
            if require_movement and (len(set(good)) < 2 or gyro_span < MIN_GYRO_SPAN_DPS):
                reasons.append(f"{name} lacks movement evidence. Rotate that mount and retry.")
            if saturated:
                reasons.append(f"{name} reached the sensor range. Move the jig more slowly.")
        if frames and all(f[3:9] == f[9:15] for f in frames):
            reasons.append("Sensor streams are identical. Check sensor addresses and connections.")

        marker = re.search(rb"(?:^|[\r\n])KM_FW ([!-~]{1,80})[\r\n]", self.boot)
        return {
            "schema": 1, "recorded_at_utc": datetime.now(timezone.utc).isoformat(),
            "firmware_id": marker[1].decode("ascii") if marker else None,
            "ready_marker_seen": b"KM_READY" in self.boot,
            "protocol": "KM2", "requested_seconds": target, "device_duration_seconds": duration,
            "termination": termination, "valid_crc_frames": len(frames), "effective_hz": rate,
            "missing_sequence_frames": missing, "bad_crc_candidates": self.corrupt,
            "skipped_bytes_after_start": self.skipped_bytes, "trailing_bytes": len(self.pending),
            "sequence_errors": seq_errors, "timestamp_errors": timestamp_errors, "timer_wraps": wraps,
            "median_interval_ms": median(intervals) if intervals else None,
            "max_interval_ms": max(intervals, default=None), "unexpected_mode_frames": invalid_mode,
            "sensors": sensors, "status": "RETRY" if reasons else "PASS", "retry_reasons": reasons,
        }


def read_live(port, target, capture, clock=time.monotonic, *, progress=None):
    """Own one motion session on an already-open pyserial port."""
    try:
        # Opening the port can reset the DevKit. Allow time for both IMUs to initialise.
        for seconds, command in ((1.5, b"XV"), (0.5, b"M")):
            end = clock() + seconds
            while clock() < end:
                handshake = port.read(4096)
                capture.boot.extend(handshake[:max(0, 4096 - len(capture.boot))])
            port.write(command)
        start = last_data = last_keepalive = clock()
        first_timestamp = None
        while clock() - start < target + 5:
            size = len(capture.frames)
            capture.feed(port.read(4096))
            now = clock()
            if len(capture.frames) != size:
                last_data = now
                if first_timestamp is None:
                    first_timestamp = capture.frames[0][1]
                elapsed = ((capture.frames[-1][1] - first_timestamp) & MASK) / 1_000_000
                if progress is not None:
                    progress(elapsed)
                if target <= elapsed <= target + 5:
                    return "complete"
            if now - last_data > (2 if capture.frames else 4):
                return "Serial stream stopped. Check USB connection and ESP32."
            if now - last_keepalive >= 0.5:
                port.write(b"K")
                last_keepalive = now
        return "Capture timed out before the requested device duration."
    except OSError as exc:
        return f"Serial connection failed: {exc}"
    finally:
        try:
            port.write(b"X")
        except OSError:
            pass


def replay(path, target, capture):
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(4096), b""):
            capture.feed(chunk)
    frames = capture.frames
    if len(frames) > 1 and ((frames[-1][1] - frames[0][1]) & MASK) / 1_000_000 >= target:
        return "complete"
    return "Replay ended early. Treat as an interrupted capture."


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--port", help="Windows COM port, e.g. COM5")
    source.add_argument("--replay", type=Path, help="Local synthetic or bench KM2 byte stream")
    parser.add_argument("--seconds", type=int, default=10, choices=range(MIN_SECONDS, MAX_SECONDS + 1),
                        metavar="5–120")
    parser.add_argument("--out", type=Path, default=Path("acceptance-reports"))
    args = parser.parse_args()
    capture = Capture()
    try:
        if args.port:
            import serial
            print("After capture starts, gently rotate each sensor mount on the jig.")
            with serial.Serial(args.port, BAUD, timeout=0.15, write_timeout=0.5) as port:
                port.reset_input_buffer()
                termination = read_live(port, args.seconds, capture)
        else:
            termination = replay(args.replay, args.seconds, capture)
    except (ImportError, OSError, KeyboardInterrupt) as exc:
        termination = f"Capture stopped: {exc or 'interrupted by operator'}"
    report = capture.report(args.seconds, termination)
    report["source"] = "serial" if args.port else "replay"
    args.out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
    path = args.out / f"kneemotion-{stamp}.json"
    with path.open("x", encoding="utf-8") as output:
        output.write(json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    print(f"{report['status']}  {path}")
    for reason in report["retry_reasons"]:
        print(f"- {reason}")
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
