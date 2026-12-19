"""Bounded, idle-only sensor checks over the KM2 serial connection."""
import re
import time

FLASH = ("Check the selected COM port and flash firmware/KneeMotion/KneeMotion.ino "
         "from this kit. Close Serial Monitor and retry.")
RECONNECT = "Reconnect the USB data cable, check the COM number in Device Manager and retry."
WIRING = ("Unplug USB. Check 3V3, common ground, SDA 21, SCL 22 and AD0. "
          "Test each module alone, then use opposite AD0 levels on the shared bus.")
AMBIGUOUS = ("One responding address cannot establish a board count. With two modules, "
             "a shared address, missing power or a wiring fault can look alike. " + WIRING)


class DiagnosticError(Exception):
    pass


def read_line(port, deadline):
    data = bytearray()
    while time.monotonic() < deadline and len(data) < 100:
        data.extend(port.read(1))
        if data.endswith(b"\n"):
            return data.rstrip(b"\r\n")
    raise DiagnosticError("Incomplete USB response. " + RECONNECT + " " + FLASH)


def probe(port, firmware):
    # Opening the DevKit port can reset the ESP32. Stop any previous session
    # and discard boot text before asking for a fresh firmware marker.
    time.sleep(1.5)
    for attempt in range(2):
        port.write(b"X")
        time.sleep(0.2)
        port.reset_input_buffer()
        port.write(b"V")
        deadline = time.monotonic() + 2
        try:
            marker = read_line(port, deadline)
            # Some USB bridges deliver reset output after the input flush.
            while marker in (b"", b"KM_READY", b"IMU_ERROR"):
                marker = read_line(port, deadline)
        except DiagnosticError:
            if attempt:
                raise
            print("Waiting for the ESP32 to restart. Checking its firmware again.", flush=True)
            continue
        if marker != b"KM_FW " + firmware.encode("ascii"):
            raise DiagnosticError("Unexpected firmware. " + FLASH)
        break
    port.write(b"D")
    deadline = time.monotonic() + 3
    sensors = {}
    for address in ("68", "69"):
        line = read_line(port, deadline)
        match = re.fullmatch(rb"KM_IMU (68|69) ([0-5]) (-1|[0-9]{1,3}) ([01])", line)
        if not match or match[1].decode() != address:
            raise DiagnosticError("Invalid or out-of-order sensor reply. " + FLASH)
        status, identity, readable = map(int, match.groups()[1:])
        if identity > 255 or (status and identity != -1) or (readable and identity != 0x68):
            raise DiagnosticError("Inconsistent sensor reply. " + FLASH)
        if status:
            state = "NO_ACK" if status == 2 else "BUS_ERROR"
        elif identity == -1:
            state = "IDENTITY_UNREADABLE"
        elif identity != 0x68:
            state = "UNEXPECTED_ID"
        else:
            state = "READABLE" if readable else "INIT_OR_READ_FAILED"
        sensors["0x" + address] = dict(state=state, wire_status=status,
                                       who_am_i=None if identity == -1 else f"0x{identity:02X}",
                                       motion_readable=bool(readable))
    if read_line(port, deadline) != b"KM_DIAG_END":
        raise DiagnosticError("Missing sensor report terminator. " + FLASH)
    return sensors


def interpret(sensors):
    ready = [address for address, item in sensors.items() if item["motion_readable"]]
    states = {item["state"] for item in sensors.values()}
    if "UNEXPECTED_ID" in states:
        return "RETRY", "Unexpected WHO_AM_I. Verify the module model and isolate each board. " + WIRING
    if states - {"READABLE", "NO_ACK"}:
        return "RETRY", "Bus, identity or motion read failed. " + WIRING
    if not ready:
        return "NO_RESPONSE", "Neither address acknowledged. " + WIRING
    if len(ready) == 1:
        return "SINGLE_ADDRESS", f"{ready[0]} readable. For a one-board check, repeat with the other module. " + AMBIGUOUS
    return "BOTH_READABLE", ("Both addresses readable. Run M to check movement. With the hinge ready, run R for "
                             "acceptance and the remount test.")
