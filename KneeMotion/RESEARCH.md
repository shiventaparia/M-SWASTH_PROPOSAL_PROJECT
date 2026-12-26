# Evidence and optional research tools

## Local knee models

From the KneeMotion directory, install the optional Python dependencies with `python -m pip install -r requirements.txt`.

After approvals, define one task, placement, side, timing protocol and independent reference outcome with a clinician. Document exclusions and repeat sessions. Record exactly five cycles on a consistent protocol and choose **Export features** on each fresh ESP32 session. Store the files outside Git. Copy examples/manifest.csv into that folder. Each row needs a unique feature filename, a coded participant identifier and a binary reference label. Use 1 for the prespecified case definition and 0 for controls. Never generate labels from sensor features. Repeat visits for one participant must use the same code. A minimum of five people per class only enables software execution.

    python train.py knee ../private/manifest.csv ../private/local-knee.json
    python train.py knee_audio ../private/manifest.csv ../private/local-audio.json

For PCA, use a separate manifest and a model explicitly declaring the PCA protocol:

    python train.py knee ../private/pca-manifest.csv ../private/local-pca.json --protocol hinge5-pca-v2
    python train.py knee_audio ../private/pca-manifest.csv ../private/local-pca-audio.json --protocol hinge5-pca-v2

The default remains hinge5-v1 for existing fixed-Y exports. Mixing protocols rejects the manifest instead of silently excluding rows. The browser validates the model's own protocol on load and requires an exact recording-protocol match on inference. PCA model artifacts carry the current analysis version (hinge-pca-2.0); existing fixed-Y artifacts remain supported. PCA feature exports must be from a fresh, quality-passing five-cycle ESP32 recording and include live two-sensor calibration provenance (same firmware/version; calibration before measurement). Imported, synthetic and reopened data cannot score or train as original live evidence. JSON provenance is editable, not authenticated. Motion-only is preferred; the knee_audio mode needs actual valid audio.

Use the second command only for matched audio data. The first uses excursion, peak relative angular speed and time across five cycles. The second adds spectral peak and sound level. Choose **Load knee model**, then make a fresh five-cycle recording. The browser accepts coefficient JSON only. Independent validation remains necessary. The model loader cannot establish clinical provenance. Keep any research recordings private. The companion research.py compares exploratory algorithms separately.

## Engineering review
The implementation is original. The following public repositories were reviewed through their README files and the source of the starting logger. None supplies clinical validation for this build.

| Source | Decision |
| --- | --- |
| [Shiven Taparia, M-Swasth](https://github.com/shiventaparia/M-SWASTH_PROPOSAL_PROJECT) | Keep the ESP32, sensor addresses, CSV column order and raw motion units. Replace slow text transmission for audio. Exclude the circular label from the earlier clinical model. |
| [Dual MPU joint measurement](https://github.com/anishamijar/Dual-MPU-Joint-Angle-Measurement-System) | Adopt a relative zero and explicit sign convention. |
| [Portable knee system](https://github.com/dawn-qvq/knee-joint) | Relative quaternions are a possible future alternative for out-of-plane movement. This version uses an inspectable single-axis filter and limits the jig accordingly. |
| [Smart Knee Goniometer](https://github.com/MahmoudSouliman/Smart-Knee-Goniometer-Android-ESP32) | Dual MPU6050 and ESP32 are a familiar pairing. Use USB and a desktop dashboard to avoid requiring a dedicated Android build. |
| [RightStep VAG CNN](https://github.com/RightStep-Health/rsh-vibroarthrography-cnn) | The authors describe weak, unstable results. Test incremental value against motion alone rather than deploying a pretrained disease label. |
| [Team KneeTles, SIH 160033](https://youtu.be/o73Ib3Ie3Ks) | Experiment with acoustic information, an Isolation Forest baseline and signal rejection. No confirmed public repository for this team was found. |

## Optional data study
Use only authorised, independently labelled data. The scripts implement research comparisons, not patient scoring. No trained model, participant data or clinical accuracy estimates ship with this package.

1. Use one fixed task and duration per study, consistent rig, gain, placement and environment. Log these details and track failed sessions separately. Retain exclusions for later bias review. Do not mix bench, synthetic and human recordings.
2. For each recording with both streams accepted, click **Export features**. Put the uniquely named JSON files in a protected local folder. Do not put this folder in Git. Feature files include motion excursion, speed, completed cycles, optional five-cycle duration, peak frequency and signal level.
3. Make a manifest CSV in the same folder with the header in examples/manifest.csv. Each row contains a unique JSON filename, a coded participant ID shared across repeat visits and an independently determined binary reference label. Set 0 for the reference population and 1 for the prespecified comparison group. No names. The script assumes a stable participant endpoint. Never derive it from predictor thresholds.
4. Use Python 3.11 or 3.12 with the following commands.

       python -m pip install -r requirements.txt
       python research.py path/to/manifest.csv --folds 4

   For PCA data, use the distinct PCA manifest with `--protocol hinge5-pca-v2`. The exploratory comparison uses five-cycle duration, not a constant cycle count, and the same provenance checks as train.py.

5. The command reports fold and mean participant-level ROC AUC. Each training fold fits an Isolation Forest on reference subjects only and a gradient-boosted tree classifier on both groups. The same held-out people test motion alone and motion plus audio. Repeats are averaged per participant before scoring. The script uses scikit-learn gradient boosting in place of XGBoost to reduce dependencies. Five-cycle duration is excluded so that incomplete cycles do not require fabricated times.
6. At least four independent people in each group are required for four folds, and each fold needs both groups. This is a computational minimum only. Determine study size separately. The code cannot verify consent, actual provenance or label independence. No external test set or calibration is implied. A clinic or microphone difference can masquerade as a health signal. Assess these confounders and validate independently before considering clinical use.

## Developer checks
Run from the extracted project folder on a system with Node 18+, a C++17 compiler and Python. For the research test install requirements.txt. Example commands use a POSIX shell.

    node examples/generate.js
    g++ -std=c++17 -Wall -Wextra tests/frame.cpp -o /tmp/kmframe
    /tmp/kmframe > /tmp/km.bin
    node tests/check.js /tmp/km.bin
    python tests/model.py
    python tests/screening.py

The desktop C++ fixture uses the real packet structure and CRC. The JS test exercises frame fragmentation, a timer wrap, damaged packets, static and saturated audio, data gaps, synthetic angle and cycle recovery and the dashboard with mocked DOM and Web Serial objects. The ML test uses random artificial inputs. Neither test flashes an ESP32. The optional real-browser test requires an installed Playwright browser.

    python -m pip install playwright
    python -m playwright install chromium
    python tests/browser.py

## Technical references
- [Espressif I²S standard driver](https://docs.espressif.com/projects/esp-idf/en/v5.3/esp32/api-reference/peripherals/i2s.html)
- [Arduino-ESP32 Wire header, 3.1.3](https://github.com/espressif/arduino-esp32/blob/3.1.3/libraries/Wire/src/Wire.h)
- [INMP441 digital microphone datasheet](https://invensense.tdk.com/wp-content/uploads/2015/02/INMP441.pdf)
- [Web Serial API](https://developer.chrome.com/docs/capabilities/serial)
- [Khokhlova et al., motion artefacts and knee sound sensor mounting](https://pubmed.ncbi.nlm.nih.gov/34892784/)


## Small-cohort uncertainty
train.py now reports 95% stratified participant bootstrap intervals for AUC and balanced accuracy using held-out participant predictions, and Wilson intervals for sensitivity and specificity. These conditional intervals do not capture refitting variability and can be misleading with only five participants per class or perfect separation; independent external validation remains necessary. No human cohort model is included. PCA protocol exports are trained as a separate protocol rather than mixed with hinge5-v1. The synthetic browser/trainer integration tests verify format and scoring only, not clinical effectiveness.
