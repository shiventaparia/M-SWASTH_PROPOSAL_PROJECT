# KneeMotion for M-Swasth

**Shiven Taparia · Single-leg engineering prototype**

KneeMotion measures how the thigh and shin move relative to each other. One ESP32 reads two MPU6050 sensors on the same leg. An optional INMP441 microphone records sound. The immediate goal is a repeatable bench measurement that a nurse and a remote clinician could eventually review across visits.

## Start here

| Goal | File |
| --- | --- |
| Try the five-cycle example without hardware | [Open the live reviewer demo](https://shiventaparia.github.io/M-SWASTH_PROPOSAL_PROJECT/) (synthetic default) |
| Wire the breadboard and verify the hinge | [Build guide](KneeMotion/BUILD.md) |
| Flash the ESP32 | [KneeMotion.ino](KneeMotion/firmware/KneeMotion/KneeMotion.ino) with Frame.h in the same folder |
| Run the offline Windows fixture test | [Bench kit guide](KneeMotion/BENCH-KIT.md) and [Start-Bench-Windows.bat](KneeMotion/Start-Bench-Windows.bat) |
| Connect a board on Windows | Install Python 3, then run [Start-Windows.bat](KneeMotion/Start-Windows.bat) |
| Record motion or optional sound | [Dashboard instructions](KneeMotion/README.md) |
| Run tests or train a local model | [Research guide](KneeMotion/RESEARCH.md) |

## Current capabilities

The dashboard estimates angular excursion, relative speed, completed cycles and cycle timing. It checks recording quality and can compare two sessions. Sound analysis is experimental. The software can train and load local models once suitable, independently labelled data exists. No trained single-leg clinical model ships with this build.

Use a mechanical hinge for testing. Do not attach the USB development rig to a patient. Store recordings outside the checkout. The project has no clinical clearance.

## M-Swasth proposal

Before a clinic study, compare the angle estimates with a goniometer and cycle timing with independent timing. Repeat after refitting the straps. A proposed nurse-led pilot would assess usable recordings, time per session, repeatability, patient acceptance, clinical usefulness and staff workload. It requires clinical oversight and appropriate safety, consent and privacy review.

| Development stage | Original engineering cost target |
| --- | ---: |
| Dual-sensor proof of concept | Up to ₹1,500 |
| Clinic pilot with battery operation and tablet connectivity | Below ₹5,000 |
| Expanded research configuration | Below ₹7,500 |

These are planning targets. Supplier pricing and the cost of running a pilot remain open.

## Earlier work

The [original proposal](https://github.com/shiventaparia/M-SWASTH_PROPOSAL_PROJECT/blob/a0b8c7fcfccf9900df8c87b302d2d901ff62def7/README.md) and [two-foot gait experiments](https://github.com/shiventaparia/M-SWASTH_PROPOSAL_PROJECT/blob/a0b8c7fcfccf9900df8c87b302d2d901ff62def7/KneeMotion/EVALUATION.md) remain in Git history. The gait models require measurements from both feet and cannot score the thigh-and-shin setup.

## Reliability work: PCA prototype

```mermaid
flowchart LR
 A[Thigh MPU6050 0x68] --> C[ESP32 KM2 CRC frames]
 B[Shin MPU6050 0x69] --> C
 C --> D[USB serial V and D diagnostics]
 D --> E[Separate locked hinge PCA calibration]
 E --> F[Rotate accelerometer and gyro vectors]
 F --> G[Quality gates and relative angle]
 G --> H[Local dashboard and traceable JSON]
 M[Optical reference data] --> V[Offline validation]
 G --> V
```

| Evidence | Result | Scope |
|---|---:|---|
| Stable synthetic mounting rotations 0–90° | ~0.18° MAE | Coordinate-transform control: same physical mounting during calibration and measurement; **not remount tolerance** |
| Cross-axis remount 15° with stale calibration | 0.58° MAE; 3/3 accepted | Ideal synthetic hinge |
| Cross-axis remount 20° with stale calibration | 0/3 accepted | Baseline/axis rejection |
| Hinge-axis slip during capture, 10° | 4.59° MAE; 10.35° max error; 3/3 accepted | Important undetected failure mode |
| Cross-axis remount 60° with fresh calibration | ~0.18° MAE | Ideal recalibration control |
| Synthetic final gyro drift 6°/s | 1.15° MAE | Simulation |
| Synthetic drift 12°/s; 2g added impulse; 1 dropped frame | Rejected | Engineering quality gates |
| Optical mocap human-motion MAE / Bland–Altman | Not run | Data acquisition blocked; see validation plan |
| Physical remount accuracy | Not tested in this change | Requires independent hinge and physical sensors |

![Stable mounting controls versus stale calibration and dynamic slipping](KneeMotion/validation/stress.svg)

![Other synthetic stress controls](KneeMotion/validation/stress-faults.svg)

PCA measurement exports now use a separate trainable/scorable hinge5-pca-v2 protocol. Fixed-Y models cannot score PCA recordings or vice versa. No pretrained human model is shipped. See [training and provenance rules](KneeMotion/RESEARCH.md).

[Stress results and limits](KneeMotion/validation/stress-results.md) · [Public dataset validation protocol](KneeMotion/validation/README.md)

### Dashboard preview

![KneeMotion dashboard screenshot showing the synthetic five-cycle example](KneeMotion/demo-assets/dashboard.png)

![30-second synthetic walkthrough: open example, pin reference, reject a missing-frame recording, restore example](KneeMotion/demo-assets/demo.gif)

These assets were rendered by Chromium in the passing CI run, not captured from physical hardware. Regenerate with `python tests/demo_assets.py` from KneeMotion.

### Live browser demo

[Open the live demo](https://shiventaparia.github.io/M-SWASTH_PROPOSAL_PROJECT/). Published via the dedicated gh-pages branch (static dashboard files only); the five-cycle example and missing-frame rejection were verified in the deployed browser. Live serial is deliberately local-only. The gh-pages snapshot mirrors the protocol-aware model loader and scoring controls. The synthetic demo cannot score a local clinical model.

### Continuous checks

[CI run: browser, analysis and firmware compile](https://github.com/shiventaparia/M-SWASTH_PROPOSAL_PROJECT/actions/runs/51928963627) · [Windows launcher/portable kit](https://github.com/shiventaparia/M-SWASTH_PROPOSAL_PROJECT/actions/runs/51928963600). Both passed. The ESP32 build uses Arduino-ESP32 3.1.3. Simulations are not physical validation.

### License
[Apache-2.0](LICENSE) is proposed for original project code and documentation: permissive reuse with attribution and express patent grant. External datasets and third-party materials retain their respective terms. No clinical or hardware warranty; do not contribute third-party material without rights.
