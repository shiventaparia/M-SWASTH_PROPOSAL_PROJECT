# Public optical motion-capture validation — NOT RUN
Candidate: [Kuopio gait dataset](https://doi.org/10.5281/zenodo.10559504), Lavikainen et al., v1.0.0 (2024): wearable thigh/shank IMUs and synchronized optical motion capture. The data endpoint returned HTTP 403 in this execution environment. No data were downloaded, no MAE or limits were calculated, and no human-motion accuracy claim is made.

The [Camargo et al. dataset](https://www.epic.gatech.edu/opensource-biomechanics-camargo-et-al/) also provides thigh/shank accelerometers, gyroscopes and optical inverse-kinematics references, but requires individual large subject downloads.

## Predeclare evaluation
1. Obtain the original dataset and documentation under its own terms. Do not redistribute participant recordings in this repository. Inspect calibration/quiet standing trials and synchronization. If no suitable simultaneous locked-axis calibration exists, report protocol mismatch (do not fit the hinge axis to optical labels or use the evaluated trial as calibration).
2. Export selected, independently identified calibration and test IMU trials to KneeMotion CSV (sample,timestamp_ms,thigh_ax,thigh_ay,thigh_az,thigh_gx,thigh_gy,thigh_gz,shin_ax,shin_ay,shin_az,shin_gx,shin_gy,shin_gz). Units m/s² and deg/s. Preserve timing; if resampling to 100 Hz, document original rate and anti-aliasing and do not bridge missing samples. First 1.5 s quiet and final 1 s quiet are required by this protocol. Do not invent quiet intervals.
3. Export the synchronized **optical** knee sagittal angle as timestamp_ms,knee_deg; not IMU-derived angles or goniometer. Record sign convention and synchronization offset from dataset documentation, not by minimizing test error.
4. Manifest example (paths local, never committed):
```json
{"dataset":"Kuopio (DOI 10.5281/zenodo.10559504)","version":"1.0.0","trials":[{"id":"trial-id","participant":"deidentified-id","calibration":"cal.csv","imu":"trial.csv","reference":"optical.csv","sign":1,"offset_ms":0}]}
```
5. Run `node validate_mocap.js /private/manifest.json > /private/results.json`. The script returns acceptance coverage, per-trial and per-participant errors, pooled MAE, bias and descriptive 95% Bland–Altman limits (bias ± 1.96 sample SD). Zero both signals using their matched initial quiet baseline. Rejected trials count toward coverage, not accuracy. Frames within a person are correlated; do not interpret pooled limits as independent-subject confidence intervals. Report participant-level distributions and predeclare all exclusion rules.
6. This validates algorithm transfer only, not the MPU6050/ESP32 hardware or clinical utility. Walking may not fit the rigid planar bench protocol; report rejection rather than silently relaxing thresholds.
