# Synthetic stress results — revised protocol

Reproduce from KneeMotion: `node tests/stress.js /tmp/stress.json`, then `python validation/render_stress.py /tmp/stress.json` (requires matplotlib).

**Correction:** The earlier 0–90° table was a coordinate-transform control, not remount tolerance. Calibration and measurement used the same fixed sensor rotations; PCA cancels those ideal rotations. It did not establish accuracy under slipping straps or stale calibration.

## Design
- Three deterministic mount/noise seeds per level. Separate calibration and measurement noise streams; independent 3-D rotation axes for each IMU. In the stable controls, the physical transform is intentionally shared across calibration and measurement.
- Use a locked rigid calibration swing (both sensors moving), followed by a different five-cycle measurement (thigh stationary, shin moving). For the remount/slip sweeps, the starting mounting is 30° and an added shin-only rotation is **not** included in calibration, except in the explicit recalibration control.
- Cross-axis rotation is about the sensor-mapped physical X axis; hinge-axis rotation is about the sensor-mapped physical Y axis. Dynamic slip is a smooth one-way half-second rotation mid-recording, including the corresponding relative gyro angular rate. True hinge motion is unchanged.
- Sign is fixed by the positive first calibration swing, not flipped after looking at the estimated curve. The simulation is ideal planar motion with simplified accelerometer gravity, noise and perturbations, not realistic full-body dynamics. No patient or hardware data.
- MAE averages over accepted trials; max error is the worst accepted sample. Rejections have no angle error reported. Cross marks represent rejections, not zero MAE. A low accepted error does not incorporate rejected trials.

![Stable mounting, remount and slip](stress.svg)

![Other one-factor stress controls](stress-faults.svg)

## Important findings
- Stable mounting up to 90° and explicitly recalibrated remounts retain low error **only in ideal coordinate-transform controls**.
- Stale cross-axis remount and dynamic cross-axis slip are distinct. Baseline/axis gates reject sufficiently large cross-axis remounts but smaller changes can pass.
- Static hinge-axis remount can be invisible to this relative-angle estimator because the starting angle is zeroed. Hinge-axis slip **during** measurement introduces substantial accepted error; gyro-axis energy does not distinguish actual hinge motion from sensor rotation about that same axis.
- Recalibrate on every refit, mechanically key/secure mounts, and independently check start/end reference poses. Do not infer automatic detection of strap slip. The existing thresholds and fixed-Y physical fixture acceptance limits are unchanged; these simulations expose weaknesses, not clinical limits.

| Factor | Level | Accepted | MAE (°) | Max error (°) | Rejection reason(s) |
|---|---:|---:|---:|---:|---|
| stable_mount_control | 0 | 3/3 | 0.177 | 0.353 | — |
| stable_mount_control | 10 | 3/3 | 0.177 | 0.353 | — |
| stable_mount_control | 20 | 3/3 | 0.177 | 0.353 | — |
| stable_mount_control | 45 | 3/3 | 0.177 | 0.353 | — |
| stable_mount_control | 60 | 3/3 | 0.177 | 0.353 | — |
| stable_mount_control | 90 | 3/3 | 0.177 | 0.353 | — |
| stale_remount_cross_axis | 0 | 3/3 | 0.177 | 0.353 | — |
| stale_remount_cross_axis | 5 | 3/3 | 0.177 | 0.393 | — |
| stale_remount_cross_axis | 10 | 3/3 | 0.288 | 0.744 | — |
| stale_remount_cross_axis | 15 | 3/3 | 0.576 | 1.602 | — |
| stale_remount_cross_axis | 20 | 0/3 | — | — | Shin baseline unstable or off axis |
| stale_remount_cross_axis | 30 | 0/3 | — | — | Shin baseline unstable or off axis; Rotation off the hinge axis. Check both Y arrows and refit.; Individual sensor off hinge axis |
| stale_remount_cross_axis | 45 | 0/3 | — | — | Shin baseline unstable or off axis; Rotation off the hinge axis. Check both Y arrows and refit.; Individual sensor off hinge axis |
| stale_remount_cross_axis | 60 | 0/3 | — | — | Shin baseline unstable or off axis; Rotation off the hinge axis. Check both Y arrows and refit.; Individual sensor off hinge axis |
| stale_remount_cross_axis | 90 | 0/3 | — | — | Shin baseline unstable or off axis; Rotation off the hinge axis. Check both Y arrows and refit.; Too little relative motion; Check alignment or drift; Individual sensor off hinge axis |
| recalibrated_remount_control | 0 | 3/3 | 0.177 | 0.353 | — |
| recalibrated_remount_control | 10 | 3/3 | 0.177 | 0.353 | — |
| recalibrated_remount_control | 30 | 3/3 | 0.177 | 0.353 | — |
| recalibrated_remount_control | 60 | 3/3 | 0.177 | 0.353 | — |
| recalibrated_remount_control | 90 | 3/3 | 0.177 | 0.353 | — |
| stale_remount_hinge_axis | 0 | 3/3 | 0.177 | 0.353 | — |
| stale_remount_hinge_axis | 10 | 3/3 | 0.177 | 0.353 | — |
| stale_remount_hinge_axis | 30 | 3/3 | 0.177 | 0.353 | — |
| stale_remount_hinge_axis | 60 | 3/3 | 0.177 | 0.353 | — |
| stale_remount_hinge_axis | 90 | 3/3 | 0.177 | 0.353 | — |
| dynamic_slip_cross_axis | 0 | 3/3 | 0.177 | 0.353 | — |
| dynamic_slip_cross_axis | 5 | 3/3 | 0.179 | 0.393 | — |
| dynamic_slip_cross_axis | 10 | 3/3 | 0.245 | 0.744 | — |
| dynamic_slip_cross_axis | 15 | 3/3 | 0.403 | 1.602 | — |
| dynamic_slip_cross_axis | 20 | 3/3 | 0.641 | 2.877 | — |
| dynamic_slip_cross_axis | 30 | 3/3 | 1.337 | 6.604 | — |
| dynamic_slip_cross_axis | 45 | 0/3 | — | — | Rotation off the hinge axis. Check both Y arrows and refit.; Individual sensor off hinge axis |
| dynamic_slip_hinge_axis | 0 | 3/3 | 0.177 | 0.353 | — |
| dynamic_slip_hinge_axis | 5 | 3/3 | 2.338 | 5.345 | — |
| dynamic_slip_hinge_axis | 10 | 3/3 | 4.587 | 10.345 | — |
| dynamic_slip_hinge_axis | 15 | 3/3 | 6.835 | 15.345 | — |
| dynamic_slip_hinge_axis | 20 | 3/3 | 9.083 | 20.345 | — |
| dynamic_slip_hinge_axis | 30 | 3/3 | 13.580 | 30.345 | — |
| dynamic_slip_hinge_axis | 45 | 3/3 | 20.325 | 45.345 | — |
| drift | 0 | 3/3 | 0.177 | 0.353 | — |
| drift | 1 | 3/3 | 0.248 | 0.692 | — |
| drift | 3 | 3/3 | 0.593 | 1.480 | — |
| drift | 6 | 3/3 | 1.155 | 2.772 | — |
| drift | 12 | 0/3 | — | — | End pose moving or gyro bias changed; finish with one second still |
| drift | 24 | 0/3 | — | — | End pose moving or gyro bias changed; finish with one second still |
| drift | 40 | 0/3 | — | — | End pose moving or gyro bias changed; finish with one second still |
| noise | 0 | 3/3 | 0.177 | 0.353 | — |
| noise | 1 | 3/3 | 0.198 | 0.572 | — |
| noise | 3 | 3/3 | 0.297 | 1.057 | — |
| noise | 6 | 0/3 | — | — | Calibration: hold both sensors still initially |
| noise | 10 | 0/3 | — | — | Calibration: hold both sensors still initially |
| noise | 20 | 0/3 | — | — | Calibration: hold both sensors still initially |
| impact | 0 | 3/3 | 0.177 | 0.353 | — |
| impact | 0.5 | 3/3 | 0.169 | 0.373 | — |
| impact | 1 | 3/3 | 0.177 | 0.353 | — |
| impact | 2 | 0/3 | — | — | Impact or excessive acceleration |
| impact | 3 | 0/3 | — | — | Impact or excessive acceleration |
| impact | 4 | 0/3 | — | — | Shin saturation; Impact or excessive acceleration |
| drops | 0 | 3/3 | 0.177 | 0.353 | — |
| drops | 1 | 0/3 | — | — | Missing samples or timing error |
| drops | 2 | 0/3 | — | — | Missing samples or timing error |
| drops | 5 | 0/3 | — | — | Missing samples or timing error |
| drops | 20 | 0/3 | — | — | Missing samples or timing error |
| speed | 0.25 | 3/3 | 0.020 | 0.035 | — |
| speed | 0.5 | 3/3 | 0.066 | 0.119 | — |
| speed | 1 | 3/3 | 0.177 | 0.353 | — |
| speed | 1.5 | 3/3 | 0.274 | 0.614 | — |
| speed | 2 | 3/3 | 0.354 | 0.874 | — |
| speed | 3 | 3/3 | 0.478 | 1.383 | — |
| speed | 5 | 3/3 | 0.639 | 2.360 | — |
