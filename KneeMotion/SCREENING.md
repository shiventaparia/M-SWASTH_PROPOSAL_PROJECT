# KneeMotion screening research

**Bench demonstration only.** See [the new relative model and comparison of five candidates](EVALUATION.md). This page describes the original model. The trained model distinguishes two small research cohorts. It missed 6 of 15 osteoarthritis cases and flagged 3 of 9 controls in internal cross-validation. It cannot rule out disease, diagnose a patient, select referrals or guide treatment. There is no clinical validation of the ESP32 system.

## Run now
1. Download the repository ZIP from this branch and extract it. Open KneeMotion/index.html in desktop Chrome or Edge. Keep its four JavaScript files alongside it. No server, training or Python installation is needed for demo playback.
2. Select **Gait ML demo**. Two simulated foot channels run through the same feature and inference functions used after hardware capture. Expect +0.244 for original bands and −0.256 for relative bands. The disagreement is visible. This is a pipeline check on simulated input. A margin is a signed distance in the classifier's decision function, not a calibrated probability. Zero separates the two fitted classes.
3. Select **Five-cycle demo**. The gait classifier must disappear. Select **Test a data gap** to verify the quality rejection. These switches prevent applying a foot model to a knee bend.
4. For Web Serial, use Start-Windows.bat or python serve.py from this directory. Open http://127.0.0.1:8765/ in Chrome or Edge. Flash this version of firmware/KneeMotion/KneeMotion.ino following BUILD.md. Close the serial monitor.
5. Under **Record from ESP32**, select the correct placement before connecting. Capture on a mechanical bench, then press **Stop**. Inference is automatic after capture. Use Save session for local replay. Do not walk attached to a USB development kit. A future study needs an independently reviewed untethered logger, mounting, sample synchronisation, consent and safety procedures.

## Placement contract
| Mode | Input and hardware | Model behaviour |
| --- | --- | --- |
| Both feet | 0x68 right foot, 0x69 left foot. F command, ±16 g, 2048 counts/g. Flags 32 plus 8. No audio. | Bundled feet85-v1 research classifier for the complete 8.5 m walk, U-turn and 8.5 m return protocol. No initial still period in that reference. Use bench replay only. |
| Thigh and shin | 0x68 thigh, 0x69 shin. M command, ±4 g. Hold still for two seconds. | Local hinge5-v1 classifier requires a matching independently labelled training set and exactly five completed cycles. |
| Thigh, shin and microphone | Same positions, A command, optional audio. | Local knee_audio model adds acoustic peak and level. Withhold if either is missing. |

The browser sends the mode over USB at 921600 baud. It checks framing, CRC, sequence and timing, converts raw counts, computes features and evaluates coefficients locally. No server receives the recording. The ESP32 acquires data and the computer runs ML. Placement flags identify the requested mode, not physical placement. The operator must verify the setup. Legacy CSV files have no placement flag and cannot drive the gait classifier. Save sessions and model outputs outside the repository. The app does not authenticate imported files.

## Training evidence
The [clinical gait study](https://doi.org/10.1038/s41597-025-05959-w) describes 100 Hz wearable recordings using other IMU hardware. We used the [RightStep feature table](https://github.com/RightStep-Health/rsh-osteoarthritis-classification/blob/8f2f894fa0842bfec565782fa5d1235fb9a829ac/features/features_dataset_final_with_speed.csv) with reference [processing notebook](https://github.com/RightStep-Health/rsh-osteoarthritis-classification/blob/8f2f894fa0842bfec565782fa5d1235fb9a829ac/features/features.ipynb). The repository includes no copies of that table or participant-level predictions. Review upstream rights before any reuse or distribution.

There were 438 KOA or healthy trials from 91 individuals across distances. Most control trials used a 10 m outbound path while most KOA trials used 8.5 m. We restricted the model to the 8.5 m protocol to reduce distance confounding. This left 71 KOA trials from 15 people and 25 control trials from 9 people. Mean participant ages were 68.1 and 61.1 years respectively. Population, age, gait speed, instrumentation and site differences may drive the result. There are no other diagnoses in the negative class. The outcome is study cohort membership, not prospective early disease or referral need.

The model uses acceleration magnitude in g, zero-phase second-order Butterworth filtering at 20 Hz and a zero-padded FFT to the next power of two, minimum 512. In each band (0–3, 3–6 and 6–10 Hz), sum frequency times amplitude (2/N scaling) with both floored endpoint bins included to match the reference code. Take the bilateral mean and absolute difference. Age, speed, subject ID and clinical scores never enter the six predictors. RightStep supplies precomputed features. Feature parity was checked against a separate SciPy implementation on simulated signals, not against the original raw recordings.

The learner is logistic regression with L2 regularisation, C=0.25. We weight participants equally within each class and both classes equally. Stratified five-fold evaluation splits unique individuals before fitting scaling and model weights, seed 42. We average held-out margins over each participant's trials, then apply zero as the prespecified threshold. A single device recording is not directly equivalent to this multi-trial evaluation.

| Internal result | Value |
| --- | --- |
| Participants | 24 |
| ROC AUC | 0.644 |
| Sensitivity | 9/15 (60%) |
| Specificity | 6/9 (66.7%) |
| Balanced accuracy | 63.3% |

The shipped weights refit all 24 participants. No independent external holdout, prospective trial or device-level accuracy is available. The score is suppressed on flagged packets, missing or duplicated channels, excessive timing errors, clipping and inputs outside individual training feature ranges. This range check cannot detect every distribution shift. Internal metrics cover all participants before the deployment range check. Validate abstention rate separately. A failure to score says nothing about disease.

## Reproduce the bundled model
Use Python 3.12 with scikit-learn 1.8.0 and NumPy 2.3.5 for the original environment. Install requirements.txt. Download the pinned CSV above to a private directory outside the checkout. The Git blob SHA is b48a91144e16865c6f770ea64d9e3e9a50f09dcf. Run from KneeMotion.

    python -m pip install -r requirements.txt
    python train.py feet ../private/features_dataset_final_with_speed.csv gait-rebuilt.js

Compare the metrics and parameters with gait-model.js. The browser loads gait-model.js and relative-model.js. The checked-in model is an exploratory baseline. No third-party pickle files or code execution are needed.

## Train for the original hardware
The original clinical CSV lacks paired sensor readings and independent outcomes. Do not reuse the circular label from Model_trial.py. The [sit-to-stand study](https://doi.org/10.1038/s43856-026-01537-2) used smartphone video. Its weights cannot be assumed to transfer to the wearable. These alternatives motivate separate evaluation.

After approvals, define one task, placement, side, timing protocol and independent reference outcome with a clinician. Document exclusions and repeat sessions. Record exactly five cycles on a consistent protocol and choose **Export features** on each fresh ESP32 session. Store the files outside Git. Copy examples/manifest.csv into that folder. Each row needs a unique feature filename, a coded participant identifier and a binary reference label. Use 1 for the prespecified case definition and 0 for controls. Never generate labels from sensor features. Repeat visits for one participant must use the same code. A minimum of five people per class only enables software execution.

    python train.py knee ../private/manifest.csv ../private/local-knee.json
    python train.py knee_audio ../private/manifest.csv ../private/local-audio.json

Use the second command only for matched audio data. The first uses excursion, peak relative angular speed and time across five cycles. The second adds spectral peak and sound level. Choose **Load knee model** in knee mode, then make a fresh five-cycle recording. The browser accepts coefficient JSON only. Independent validation remains necessary. The model loader cannot establish clinical provenance. Keep any research recordings private. The companion research.py compares exploratory algorithms separately.

## Verification
Run the C++ fixture and Node test in RESEARCH.md, then run python tests/screening.py and python tests/model.py. The checks cover synthetic binary frames, JavaScript versus SciPy features, score parity, placement errors, corrupt packets and both local training modes. They do not measure clinical accuracy. See BUILD.md for physical checks.
