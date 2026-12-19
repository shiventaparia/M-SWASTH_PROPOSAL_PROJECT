"""Guided, pre-hinge separation check on an integrity-checked dual KM2 stream."""
from statistics import median

from accept_hardware import MASK

SECONDS = 16
CUES = (
    (0, "Keep BOTH boards still."),
    (2, "Rotate A (0x68) back and forth now. Keep B on the table."),
    (7, "Put A down. Keep both still."),
    (9, "Rotate B (0x69) back and forth now. Keep A on the table."),
    (14, "Put B down. Hold both still until capture ends."),
)
# Leave a second at each edge of a movement cue for reaction and settling.
WINDOWS = (("A", 3, 6), ("B", 10, 13))
ACTIVE_DPS = 20
QUIET_DPS = 10
MIN_ACTIVE_FRACTION = 0.15
MAX_DISTURBED_FRACTION = 0.05


def assess(frames):
    """Report time fractions against each board's stationary gyro baseline."""
    timed = [(((frame[1] - frames[0][1]) & MASK) / 1e6, frame) for frame in frames]
    result = dict(baseline_s=[0, 1.5], active_dps=ACTIVE_DPS, quiet_dps=QUIET_DPS,
                  min_active_fraction=MIN_ACTIVE_FRACTION, max_disturbed_fraction=MAX_DISTURBED_FRACTION,
                  windows=[])
    baseline = [frame for t, frame in timed if t < 1.5]
    if len(baseline) < 130:
        return result, "Too few baseline frames. Check the USB cable and retry."
    speeds = {}
    for name, offset in (("A", 6), ("B", 12)):
        axes = range(offset, offset + 3)
        bias = {i: median(frame[i] for frame in baseline) for i in axes}
        speeds[name] = [max(abs(frame[i] - bias[i]) for i in axes) / 65.5 for _, frame in timed]
        if sum(v > QUIET_DPS for v in speeds[name][:len(baseline)]) > len(baseline) * MAX_DISTURBED_FRACTION:
            return result, f"Keep {name} stationary until the first movement cue and retry."
    problems = []
    for moving, start, end in WINDOWS:
        indices = [i for i, (t, _) in enumerate(timed) if start <= t < end]
        if len(indices) < 270:
            return result, "Too few frames in a movement window. Check the USB cable and retry."
        still = "B" if moving == "A" else "A"
        active = sum(speeds[moving][i] >= ACTIVE_DPS for i in indices) / len(indices)
        disturbed = sum(speeds[still][i] > QUIET_DPS for i in indices) / len(indices)
        result["windows"].append(dict(move=moving, start_s=start, end_s=end, samples=len(indices),
                                      active_fraction=active, disturbed_fraction=disturbed))
        if active < MIN_ACTIVE_FRACTION:
            problems.append(f"Too little movement from {moving}. Rotate it throughout its cue.")
        if disturbed > MAX_DISTURBED_FRACTION:
            problems.append(f"{still} moved during the {moving} cue. Separate the boards and loosen the leads.")
    if problems:
        problems.append("Check A = AD0 low and B = AD0 high. Repeat the motion check.")
    return result, " ".join(problems)
