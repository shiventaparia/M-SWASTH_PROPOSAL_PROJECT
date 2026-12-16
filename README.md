# KneeMotion for M-Swasth

**Shiven Taparia · Single-leg engineering prototype**

KneeMotion measures how the thigh and shin move relative to each other. One ESP32 reads two MPU6050 sensors on the same leg. An optional INMP441 microphone records sound. The immediate goal is a repeatable bench measurement that a nurse and a remote clinician could eventually review across visits.

## Start here

| Goal | File |
| --- | --- |
| Try the five-cycle example without hardware | Download the repository ZIP, extract it and open [index.html](KneeMotion/index.html) in Chrome or Edge |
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

No explicit open-source licence has been declared.
