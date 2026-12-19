"""KneeMotion offline Windows bench kit for a mechanical hinge."""
import argparse
from contextlib import contextmanager
import csv
from datetime import datetime, timezone
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import re
import subprocess
import sys
import time
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
WINDOWS = os.name == "nt"
NODE = str(ROOT / "runtime/node.exe") if (ROOT / "runtime").is_dir() else "node"
SOURCES = (
    "Start-Bench-Windows.bat", "BENCH-KIT.md", "bench_kit.py", "bench/usb.py", "bench/motion.py",
    "bench/__init__.py", "bench/protocol.py", "bench/synthetic.py", "bench/hold_angles.js",
    "accept_hardware.py", "analysis.js", "fixture/read_angles.js",
    "fixture/__init__.py", "fixture/compare.py", "fixture/readings-template.csv", "fixture/provisional-targets.md",
    "fixture/dimensions.json", "firmware/KneeMotion/KneeMotion.ino", "firmware/KneeMotion/Frame.h",
)
CHECKS = ("installation", "port", "usb_check", "dual_imu", "before", "remount", "after",
          "worksheet", "backlash", "stage_mae", "paired_error_change", "return_to_zero")


class Retry(Exception):
    """The run requires a new attempt."""


def timestamp():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


class Packet:
    def __init__(self, destination, mode):
        run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ-") + uuid4().hex
        self.directory = destination / run_id
        self.directory.mkdir(parents=True)
        self.summary = dict(schema=1, run_id=run_id, started_utc=timestamp(), mode=mode,
                            physical_result="NOT_TESTED", outcome="INCOMPLETE",
                            raw_capture_opt_in=False, checks={
                                name: {"status": "NOT_TESTED"} for name in CHECKS
                            }, captures={}, references={}, holds={})
        self.active = "installation"
        self.save()

    def save(self):
        pending = self.directory / "summary.pending"
        with pending.open("w", encoding="utf-8") as stream:
            json.dump(self.summary, stream, indent=2, allow_nan=False)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        pending.replace(self.directory / "summary.json")

    def begin(self, name):
        self.active = name
        self.summary["checks"][name] = {"status": "IN_PROGRESS"}
        self.save()

    def check(self, status, **details):
        self.summary["checks"][self.active] = {"status": status, **details}
        self.save()

    def finish(self, outcome, physical_result):
        self.summary.update(outcome=outcome, physical_result=physical_result, ended_utc=timestamp())
        self.save()
        print(f"\n{self.summary['mode']} | {outcome} | Physical result: {physical_result}")
        for name, result in self.summary["checks"].items():
            if "measured_deg" in result:
                print(f"  {name}: {result['status']}  {result['measured_deg']:.3f} deg "
                      f"(limit {result['limit_deg']:g} deg)")
            else:
                print(f"  {name}: {result['status']}")
            if result.get("reason"):
                print(f"    {result['reason']}")
        print(f"Packet: {self.directory}", flush=True)
        return 0 if outcome in ("PASS", "REPLAY_COMPLETE", "SINGLE_ADDRESS", "BOTH_READABLE", "MOTION_CONFIRMED") else 1


def check_files(packet):
    try:
        hashes = {name: sha256((ROOT / name).read_bytes()).hexdigest() for name in SOURCES}
        manifest = ROOT / "bench-package.json"
        if manifest.exists():
            declared = json.loads(manifest.read_bytes())
            if (ROOT / "runtime").is_dir():
                for name in declared["sha256"]:
                    if name.startswith("runtime/"):
                        hashes[name] = sha256((ROOT / name).read_bytes()).hexdigest()
            for name, digest in hashes.items():
                if declared["sha256"].get(name) != digest:
                    raise Retry(f"Package file changed: {name}. Extract a clean kit.")
        if sys.version_info < (3, 10):
            raise Retry("Install Python 3.10 or newer and reopen the launcher.")
        packet.summary.update(sha256=hashes, python=sys.version.split()[0])
    except (OSError, KeyError, ValueError, TypeError, AttributeError) as exc:
        raise Retry("Missing or invalid kit files. Extract the complete ZIP and retry.") from exc


def installation(packet):
    try:
        version = subprocess.check_output([NODE, "--version"], timeout=5, text=True).strip()
        if not re.fullmatch(r"v\d+\.\d+\.\d+", version) or int(version.split(".")[0][1:]) < 18:
            raise Retry("Install Node.js 18 or newer and reopen the launcher.")
        from bench import protocol
        from fixture import compare
        import accept_hardware
        header = (ROOT / "fixture/readings-template.csv").read_text(encoding="utf-8-sig").splitlines()
        if header != [",".join(compare.FIELDS)]:
            raise Retry("The supplied worksheet template does not match the comparator.")
        helper = subprocess.run([NODE, "--check", str(ROOT / "bench/hold_angles.js")],
                                capture_output=True, timeout=5)
        modules = subprocess.run(
            [NODE, "-e", "require(process.argv[1]); require(process.argv[2]);",
             str(ROOT / "analysis.js"), str(ROOT / "fixture/read_angles.js")],
            capture_output=True, timeout=5)
        if helper.returncode or modules.returncode:
            raise Retry("The installed angle reader could not be loaded. Extract a clean kit.")
    except (OSError, ImportError, KeyError, ValueError, TypeError, AttributeError,
            SyntaxError, subprocess.SubprocessError) as exc:
        raise Retry(f"Installation check failed ({type(exc).__name__}). Check kit files and Node.js.") from exc
    packet.summary.update(protocol=protocol.PROTOCOL,
                          node=version, limits=protocol.LIMITS,
                          schedule={"acceptance_seconds": protocol.ACCEPTANCE_SECONDS,
                                    "stage_seconds": protocol.STAGE_SECONDS, "window_seconds": 1,
                                    "holds": [{"target_deg": target, "move_s": move, "read_s": read}
                                              for target, move, read in protocol.HOLDS]})
    return protocol, compare, accept_hardware


def ask(label):
    value = input(label + " [Q to abort]: ").strip()
    if value.upper() == "Q":
        raise KeyboardInterrupt
    return value


def code(label):
    while True:
        value = ask(label)
        if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,39}", value):
            return value
        print("Use a short equipment or operator code with letters, numbers, dots, underscores or hyphens.")


def number(label, low=-360, high=360):
    while True:
        try:
            value = float(ask(label))
        except ValueError:
            value = math.nan
        if low <= value <= high:
            return value
        print(f"Enter a number between {low:g} and {high:g}.")


def confirm(instructions):
    while ask(f"{instructions}\nPress Enter to confirm"):
        print("Press Enter when ready, or Q to abort.")


def pick_port(packet):
    if not WINDOWS:
        raise Retry("USB access requires Windows and a physical ESP32 on a COM port.")
    try:
        import serial
        from serial.tools import list_ports

        if tuple(map(int, serial.VERSION.split(".")[:2])) < (3, 5):
            raise Retry("Install pyserial 3.5 for this Python installation.")
        ports = {entry.device.upper(): entry for entry in list_ports.comports()
                 if re.fullmatch(r"COM[1-9][0-9]*", entry.device.upper())}
        if not ports:
            raise Retry("No COM ports found. Connect the ESP32 and check the USB driver.")
        print("Match the ESP32 port to Arduino IDE or Device Manager.")
        for name, entry in sorted(ports.items()):
            description = getattr(entry, "description", "") or ""
            print(f"  {name}  {description}")
        name = ask("Enter the ESP32 COM port, e.g. COM5 or 5").upper()
        if name.isdecimal():
            name = "COM" + name
        if name not in ports:
            raise Retry("The selected port is absent from the Windows COM list.")
        selected = ports[name]
        if selected.vid is None or selected.pid is None:
            raise Retry("Windows did not identify a USB device on this port. Check the ESP32 USB driver.")
        packet.summary.update(com_port=name, usb_vid=selected.vid, usb_pid=selected.pid,
                              pyserial=serial.VERSION)
        return serial, name
    except (ImportError, AttributeError, ValueError) as exc:
        raise Retry("Use the portable ZIP or install pyserial 3.5 for this Python installation.") from exc


def live_inputs(packet):
    print("Mechanical fixture only. Enter equipment and operator codes. Keep patient data out.")
    limits = packet.summary["limits"]
    print(f"Provisional limits in degrees: per-stage MAE <= {limits['stage_mae_deg']}, "
          f"paired signed error change <= {limits['max_absolute_paired_error_change_deg']}, "
          f"return-to-zero error <= {limits['absolute_return_to_zero_error_deg']}, "
          f"60 deg backlash <= {limits['backlash_at_60_deg']}.")
    while ask("Type ACCEPT to confirm these v1 engineering limits for this run") != "ACCEPT":
        print("Review fixture/provisional-targets.md before confirming.")
    metadata = packet.summary
    metadata.update(rig_id=code("Rig ID"), fixture_revision=code("As-built fixture revision"),
                    mount_operator=code("Mount operator code"), firmware_build=code("Flashed build ID"),
                    reference_instrument={"model": code("Reference gauge model code"),
                                          "asset_id": code("Reference gauge asset code"),
                                          "calibration_id": code("Gauge calibration record code"),
                                          "resolution_deg": number("Gauge resolution in degrees", 0.001, 1)})
    while True:
        reader = code("Independent reader operator code")
        if reader.casefold() != metadata["mount_operator"].casefold():
            metadata["reader"] = reader
            break
        print("Use two distinct operator codes.")
    while True:
        sign = ask("Fixture sign established from a slow lift (+1 or -1, normally -1)")
        if sign in ("+1", "-1"):
            metadata["angle_sign"] = int(sign)
            break
    packet.save()


def hinge_cues(protocol):
    return [(0, "Hold the zero position still."), *(
        event for target, move, start in protocol.HOLDS for event in (
            (move, f"Move to {target} deg and settle."),
            (start, f"READ {target} deg NOW. Keep the fixture still."),
            (start + 1, "Reading window closed. Keep holding until the next cue."),
        )
    )]


def cue_callback(schedule):
    cues = iter(schedule)
    next_cue = next(cues)
    host_start = None

    def progress(elapsed):
        nonlocal next_cue, host_start
        now = time.monotonic()
        if host_start is None:
            host_start = now - elapsed
        if abs(now - host_start - elapsed) > 0.4:
            raise Retry("The COM stream fell out of sync with the capture cues.")
        if next_cue and elapsed >= next_cue[0]:
            scheduled, message = next_cue
            if elapsed - scheduled > 0.4:
                raise Retry("A timing cue was delayed. Repeat the capture with the PC idle.")
            print(message, flush=True)
            next_cue = next(cues, None)

    return progress


def measure(packet, hardware, name, seconds, *, live=None, replay=None, firmware=None, progress=None):
    """Check transport with the existing acceptance parser. Retain motion frames only."""
    frames = bytearray()
    unexpected_payload = False

    def collect(frame):
        nonlocal unexpected_payload
        if int.from_bytes(frame[12:14], "little") == 8:
            if any(frame[hardware.MOTION.size:-2]):
                unexpected_payload = True
            else:
                frames.extend(frame)

    capture = hardware.Capture(on_frame=collect)
    if live is not None:
        live.reset_input_buffer()
        try:
            termination = hardware.read_live(live, seconds, capture, progress=progress)
        except Retry as exc:
            termination = str(exc)
    else:
        # A replay has a bounded canonical header and exactly one complete motion stream.
        header, separator, payload = replay.partition(b"\r\n")
        if not separator or not re.fullmatch(rb"KM_FW [!-~]{1,80}", header) or not payload.startswith(hardware.MAGIC):
            raise Retry(f"{name}: invalid KM2 replay header or empty stream.")
        capture.feed(header + separator)
        for offset in range(0, len(payload), 4096):
            capture.feed(payload[offset:offset + 4096])
        termination = "complete"
        if capture.pending:
            termination = "Replay has an incomplete trailing frame."

    report = capture.report(seconds, termination, require_movement=name == "acceptance")
    reasons = report["retry_reasons"]
    if report["firmware_id"] != firmware:
        reasons.append(f"Expected firmware marker {firmware}. Check the flashed build or replay source.")
    if unexpected_payload:
        reasons.append("Unexpected payload in motion-only frames.")
    if report["unexpected_mode_frames"] or any(frame[2] != 8 for frame in capture.frames):
        reasons.append("Capture contains frames outside clean motion-only mode.")
    motion_check = packet.summary["mode"] == "MOTION CHECK"
    if motion_check and not reasons:
        from bench import motion
        report["separation"], problem = motion.assess(capture.frames)
        if problem:
            reasons.append(problem)
    if reasons:
        report["status"] = "RETRY"
    elif motion_check:
        report["status"] = "MOTION_CONFIRMED"
    elif replay is not None:
        report["status"] = "REPLAY_OK"
    report["motion_frame_sha256"] = sha256(frames).hexdigest()
    if replay is not None:
        report["replay_input_sha256"] = sha256(replay).hexdigest()
    packet.summary["captures"][name] = report
    if name == "acceptance":
        print(f"Received {len(capture.frames)} valid frames at {report['effective_hz'] or 0:.1f} Hz. "
              f"Missing: {report['missing_sequence_frames']}. Bad CRC: {capture.corrupt}.")
        for sensor, details in report["sensors"].items():
            span = max(details["gyro_axis_spans_dps"], default=0)
            print(f"  {sensor}: gyro span {span:.1f} deg/s, read errors {details['read_error_frames']}")
    if reasons:
        if live is not None and (not capture.frames or termination.startswith("Serial")):
            reasons.insert(0, "Reconnect USB with both sensors wired at boot and run U again.")
        raise Retry(" ".join(reasons))
    if packet.summary["raw_capture_opt_in"]:
        raw = packet.directory / "motion"
        raw.mkdir(exist_ok=True)
        pending = raw / f"{name}.pending"
        with pending.open("xb") as stream:
            stream.write(f"KM_FW {firmware}\r\n".encode("ascii"))
            stream.write(frames)
        pending.rename(raw / f"{name}.bin")
    packet.save()
    return frames


def angle_rows(packet, name, frames, protocol, compare):
    starts = [str(start) for _, _, start in protocol.HOLDS]
    args = [NODE, str(ROOT / "bench/hold_angles.js"), str(packet.summary["angle_sign"]), *starts]
    proc = subprocess.run(args, input=frames, capture_output=True, timeout=15, check=False)
    if proc.returncode:
        reason = proc.stderr.decode("utf-8", errors="replace").splitlines()
        raise Retry("Angle quality check: " + (reason[0] if reason else "angle reader stopped."))
    holds = json.loads(proc.stdout)
    packet.summary["holds"][name] = holds
    references = packet.summary["references"][name]
    rows = []
    for hold in holds:
        target = hold["target_deg"]
        reference = references["relative_deg"][str(target)]
        if abs(reference - target) > protocol.LIMITS["reference_target_offset_deg"]:
            raise Retry(f"{name}: independent reference at {target} deg is outside the hold setup tolerance.")
        if hold["device_span_deg"] > protocol.LIMITS["device_hold_span_deg"]:
            raise Retry(f"{name}: device angle moved during the {target} deg measurement window.")
        meta = packet.summary
        rows.append(dict(zip(compare.FIELDS, (meta["rig_id"], meta["run_id"], meta["mount_operator"],
                                             meta["reader"], target, name, reference, hold["device_deg"]))))
    return rows


def installed_firmware():
    firmware_source = (ROOT / "firmware/KneeMotion/KneeMotion.ino").read_text(encoding="utf-8")
    firmware = re.search(r'firmwareId\[\]\s*=\s*"([!-~]+)"', firmware_source)
    if not firmware:
        raise Retry("The installed firmware source is missing its build marker.")
    return firmware[1]


@contextmanager
def connected_board(packet, hardware):
    from bench import usb

    packet.begin("port")
    serial, selected = pick_port(packet)
    expected = installed_firmware()
    packet.summary.update(expected_firmware=expected, baud=hardware.BAUD)
    try:
        port = serial.Serial(selected, hardware.BAUD, timeout=0.1, write_timeout=0.5)
    except OSError as exc:
        raise Retry(f"Cannot open {selected}. Close Serial Monitor, the dashboard and other "
                    "port users. " + usb.RECONNECT) from exc
    with port:
        packet.check("OPENED")
        packet.begin("usb_check")
        print(f"Checking {selected} at {hardware.BAUD} baud. Wait for the ESP32 to start.", flush=True)
        try:
            sensors = usb.probe(port, expected)
        except usb.DiagnosticError as exc:
            raise Retry(str(exc)) from exc
        except OSError as exc:
            raise Retry("USB connection lost. " + usb.RECONNECT) from exc
        packet.summary.update(firmware_id=expected, sensors=sensors)
        for address, item in sensors.items():
            print(f"{address}  {item['state']}  WHO_AM_I={item['who_am_i'] or 'unavailable'}")
        outcome, action = usb.interpret(sensors)
        packet.check(outcome, next_action=action)
        if packet.summary["mode"] == "USB SENSOR CHECK":
            print(action)
        elif outcome != "BOTH_READABLE":
            packet.begin("dual_imu")
            raise Retry(action)
        yield port, expected, outcome


def usb_workflow(packet, check_motion):
    try:
        from bench import motion, usb
        import accept_hardware as hardware
    except (ImportError, SyntaxError) as exc:
        raise Retry("USB tools unavailable. Extract the complete ZIP and retry.") from exc
    packet.summary["protocol"] = "KM-MOTION-1" if check_motion else "KM-USB-1"
    packet.check("READY")
    print("No hinge required. Full bench acceptance is NOT_TESTED.")
    with connected_board(packet, hardware) as (port, firmware, outcome):
        if check_motion:
            packet.begin("dual_imu")
            confirm("Place A (0x68) and B (0x69) separately on an insulated surface with slack leads. "
                    "Follow the 16-second cues. Rotate one board at a time, keeping the other still.")
            print("Starting capture. Hold still and wait for the first rotation cue.", flush=True)
            measure(packet, hardware, "acceptance", motion.SECONDS, live=port, firmware=firmware,
                    progress=cue_callback(motion.CUES))
            outcome = "MOTION_CONFIRMED"
            packet.check(outcome)
            print("A and B responded separately. Use R for the physical hinge test when ready.")
    return packet.finish(outcome, "NOT_TESTED")


def live_workflow(packet, protocol, compare, hardware):
    with connected_board(packet, hardware) as (live, firmware, _):
        packet.begin("dual_imu")
        live_inputs(packet)
        confirm("Prepare to rotate each sensor mount gently during the dual-IMU check.")
        print("Wait for the rotation cue.", flush=True)
        measure(packet, hardware, "acceptance", protocol.ACCEPTANCE_SECONDS, live=live, firmware=firmware,
                progress=cue_callback([(0, "Rotate BOTH mounts gently now for 10 seconds.")]))
        packet.check("PASS")
        packet.begin("backlash")
        a = number("60 deg backlash check: relative gauge reading approaching from below")
        b = number("60 deg backlash check: relative gauge reading approaching from above")
        if any(abs(value - 60) > protocol.LIMITS["reference_target_offset_deg"] for value in (a, b)):
            raise Retry("The 60 deg backlash readings must be relative to the fixed arm and near 60 deg.")
        packet.summary["references"]["backlash_deg"] = [a, b]
        packet.check("COMPLETE")
        rows = []
        for stage in protocol.STAGES:
            if stage == "after":
                packet.begin("remount")
                confirm("Remove BOTH carriers completely, refit by hand, and check the keys and cable slack.")
                packet.check("PASS")
            packet.begin(stage)
            print(f"\n{stage.upper()} REMOUNT | Lock arm A, align both arms at physical zero, and set the gauge.")
            fixed = number("Gauge on fixed arm A at zero")
            zero = number("Gauge on moving arm B at zero")
            if abs(zero - fixed) > protocol.LIMITS["reference_target_offset_deg"]:
                raise Retry("The starting arms are not aligned at physical zero.")
            packet.summary["references"][stage] = dict(arm_a_zero_deg=fixed, arm_b_zero_deg=zero)
            packet.save()
            confirm("Keep the hinge still at zero. Reader: write B gauge readings at each READ cue.")
            frames = measure(packet, hardware, stage, protocol.STAGE_SECONDS, live=live,
                             firmware=firmware, progress=cue_callback(hinge_cues(protocol)))
            readings = {str(target): number(f"{stage}: B gauge reading taken at the {target} deg READ cue")
                        for target, _, _ in protocol.HOLDS}
            packet.summary["references"][stage].update(
                arm_b_hold_deg=readings, relative_deg={target: value - zero for target, value in readings.items()})
            rows.extend(angle_rows(packet, stage, frames, protocol, compare))
            packet.check("COMPLETE")
    return rows


def replay_workflow(packet, source, protocol, compare, hardware):
    from bench.synthetic import FIRMWARE, make_capture

    meta = packet.summary
    meta.update(rig_id="SYNTHETIC", fixture_revision="SYNTHETIC", mount_operator="SIM-MOUNT",
                reader="SIM-READER", firmware_build="SYNTHETIC", angle_sign=-1,
                reference_instrument={"model": "SIMULATED", "asset_id": "SIMULATED",
                                      "calibration_id": "SIMULATED", "resolution_deg": 0.1})
    meta["references"]["backlash_deg"] = [60, 60]
    rows = []
    for name in protocol.CAPTURES:
        packet.begin("dual_imu" if name == "acceptance" else name)
        duration = protocol.ACCEPTANCE_SECONDS if name == "acceptance" else protocol.STAGE_SECONDS
        if source is None:
            contents = make_capture(name)
        else:
            try:
                maximum = 100 + int((duration + 1) * 105) * hardware.FRAME_BYTES
                with (source / f"{name}.bin").open("rb") as stream:
                    contents = stream.read(maximum + 1)
                if len(contents) > maximum:
                    raise Retry(f"{name}.bin is larger than the synthetic fixture format allows.")
            except OSError as exc:
                raise Retry(f"Missing or unreadable synthetic capture: {name}.bin.") from exc
        frames = measure(packet, hardware, name, duration, replay=contents, firmware=FIRMWARE)
        if name != "acceptance":
            meta["references"][name] = {
                "arm_a_zero_deg": 0, "arm_b_zero_deg": 0,
                "relative_deg": {str(target): target for target, _, _ in protocol.HOLDS},
            }
            rows.extend(angle_rows(packet, name, frames, protocol, compare))
        packet.check("REPLAY_OK")
    return rows


def assess(packet, rows, protocol, compare):
    # Write the existing worksheet schema verbatim and feed it through the existing comparator.
    packet.begin("worksheet")
    path = packet.directory / "readings.csv"
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=compare.FIELDS)
        writer.writeheader()
        writer.writerows(rows)
    report = compare.evaluate(compare.load(path))
    packet.summary["worksheet_comparison"] = report
    packet.check("COMPLETE" if packet.summary["mode"] == "REAL BENCH" else "REPLAY_OK")
    limits = protocol.LIMITS
    comparisons = report["readings"]
    backlash = packet.summary["references"]["backlash_deg"]
    metrics = {
        "backlash": (abs(backlash[1] - backlash[0]), limits["backlash_at_60_deg"]),
        "stage_mae": (max(report["aggregate"][f"mae_{name}_deg"] for name in protocol.STAGES),
                      limits["stage_mae_deg"]),
        "paired_error_change": (max(abs(row["paired_error_change_deg"]) for row in comparisons),
                                limits["max_absolute_paired_error_change_deg"]),
        "return_to_zero": (max(abs(row[f"signed_error_{name}_deg"]) for row in comparisons
                              for name in protocol.STAGES if row["target_deg"] == 0),
                           limits["absolute_return_to_zero_error_deg"]),
    }
    failures = False
    for name, (measured, limit) in metrics.items():
        packet.active = name
        meets_limit = measured <= limit
        failures |= not meets_limit
        passing = "PASS" if packet.summary["mode"] == "REAL BENCH" else "REPLAY_OK"
        packet.check(passing if meets_limit else "FAIL", measured_deg=measured, limit_deg=limit)
    return failures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--usb", action="store_true", help="Idle USB sensor check without a hinge")
    modes.add_argument("--motion", action="store_true", help="Guided dual-sensor motion check without a hinge")
    modes.add_argument("--real", action="store_true", help="Physical fixture on Windows, using live serial only")
    modes.add_argument("--replay", nargs="?", const="", metavar="SYNTHETIC_DIR",
                       help="Synthetic replay exercise, with optional replacement fixture directory")
    parser.add_argument("--out", type=Path, default=Path.home() / "KneeMotion Bench Runs")
    args = parser.parse_args()
    choices = {"U": "USB SENSOR CHECK", "M": "MOTION CHECK", "R": "REAL BENCH", "P": "SYNTHETIC REPLAY"}
    if args.usb:
        choice = "U"
    elif args.motion:
        choice = "M"
    elif args.real:
        choice = "R"
    elif args.replay is not None:
        choice = "P"
    else:
        print("KneeMotion | Mechanical bench only")
        print("  P   Rehearse offline with synthetic data")
        print("  U   Check USB, firmware and sensor addresses")
        print("  M   Check A and B movement separately, without a hinge")
        print("  R   Run full hinge acceptance with a gauge and two operators")
        choice = ask("Choose P, U, M or R").upper()
        while choice not in choices:
            choice = ask("Enter one letter: P, U, M or R").upper()
    mode = choices[choice]
    real = choice == "R"
    print(f"\n=== {mode} ===", flush=True)
    if choice == "P":
        print("Synthetic replay exercises the tools. The physical result is always NOT_TESTED.")
    packet = Packet(args.out, mode)
    try:
        check_files(packet)
        if choice in ("U", "M"):
            return usb_workflow(packet, choice == "M")
        protocol, compare, hardware = installation(packet)
        packet.check("PASS" if real else "REPLAY_OK")
        if real:
            packet.summary["raw_capture_opt_in"] = ask(
                "Keep raw motion-only captures in this packet? Type KEEP to opt in, or Enter for summary only"
            ) == "KEEP"
            rows = live_workflow(packet, protocol, compare, hardware)
        else:
            rows = replay_workflow(packet, Path(args.replay) if args.replay else None, protocol, compare, hardware)
        failures = assess(packet, rows, protocol, compare)
    except (KeyboardInterrupt, EOFError):
        packet.check("RETRY", reason="Run aborted by the operator or input closed.")
        return packet.finish("ABORTED", "RETRY" if real else "NOT_TESTED")
    except Retry as exc:
        packet.check("RETRY", reason=str(exc))
        return packet.finish("RETRY", "RETRY" if real else "NOT_TESTED")
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        packet.check("RETRY", reason=f"Run could not finish ({type(exc).__name__}). Check cables, installation and disk.")
        return packet.finish("RETRY", "RETRY" if real else "NOT_TESTED")
    if failures:
        return packet.finish("FAIL" if real else "REPLAY_FAILED", "FAIL" if real else "NOT_TESTED")
    return packet.finish("PASS" if real else "REPLAY_COMPLETE", "PASS" if real else "NOT_TESTED")


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (KeyboardInterrupt, EOFError):
        raise SystemExit("Launcher closed before a mode was selected.")
    except OSError:
        raise SystemExit("Cannot save the packet. Choose a writable local output folder with --out.")
