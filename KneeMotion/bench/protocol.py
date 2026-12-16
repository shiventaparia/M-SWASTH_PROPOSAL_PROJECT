"""One paired mechanical hinge test. Values are degrees unless noted."""

ACCEPTANCE_SECONDS = 10
STAGE_SECONDS = 43
# target, move cue (device seconds), start of one-second measurement window
HOLDS = ((30, 3, 9), (60, 13, 19), (90, 23, 29), (0, 33, 39))
STAGES = ("before", "after")
CAPTURES = ("acceptance", *STAGES)
PROTOCOL = "KM-WINDOWS-BENCH-1"
LIMITS = {
    "stage_mae_deg": 5,
    "max_absolute_paired_error_change_deg": 3,
    "absolute_return_to_zero_error_deg": 3,
    "backlash_at_60_deg": 1,
    "device_hold_span_deg": 2,
    "reference_target_offset_deg": 5,
}
