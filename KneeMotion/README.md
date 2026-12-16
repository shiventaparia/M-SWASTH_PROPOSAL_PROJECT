# KneeMotion 2.0
**Shiven Taparia • M-Swasth proposal • Engineering bench prototype**

Two MPU6050 motion sensors, an ESP32-WROOM and optional INMP441 digital microphone. No force sensors, phone app, database, API key, cloud service or Python package needed for the dashboard. The demo works without a board.

## Screening experiment
[Compare the two trained models and review the evidence](EVALUATION.md). The dashboard now displays both scores, flags disagreement and checks hinge alignment for knee recordings.

[Open the model card and instructions](SCREENING.md). Use **Gait ML demo** for the two bilateral foot classifiers. They are not valid for thigh/shin recordings. The same dashboard can load a separately fitted five-cycle knee model. The two placements never share weights. Neither mode is approved for clinical use.

## First minute
1. Extract the ZIP. Open **index.html** in desktop Chrome or Edge with all four JavaScript files beside it. The starting recording is synthetic.
2. The generated input moves through 68° five times with a 625 Hz test tone. Expect about 67.8° excursion, five cycles, 89.1°/s peak relative speed and a 625 Hz peak. These are software fixtures.
3. Click **Pin current**, then **Test a data gap**. Five missing samples force review and hide the measurements. Run **node examples/generate.js** to create synthetic CSV fixtures. Load **examples/steady.csv** to see motion alone.
4. Use **Print report** and choose Save as PDF. Save session preserves both streams and device flags. Audio can include conversations. Save only authorised data. Refreshing the page clears in-memory history.
5. For a real bench capture follow **BUILD.md**. On Windows with Python 3 installed, run **Start-Windows.bat** or run **py serve.py**. On macOS/Linux run **python3 serve.py**. Open http://127.0.0.1:8765/ in a desktop browser with Web Serial. Stop the server with Ctrl+C.

## What the prototype can establish
- Motion. The pitch filter assumes parallel sensor Y axes along a single hinge. The angle starts at zero. Excursion is the largest relative angle minus the smallest. Speed comes from the difference of the Y gyroscopes after removing initial bias. Timing spans the first departure through the fifth return. This is a threshold-based cycle estimate, not a clinical chair-rise time.
- Sound. The dashboard removes low frequencies with a first-order high-pass filter near 100 Hz. It displays a 10 ms RMS envelope and an average spectrum from successive 512-point Hann windows with 50% overlap. Frequency spacing is 31.25 Hz. Peak search covers 125–4,000 Hz. Levels are digital, not calibrated sound pressure. An air microphone can pick up the room or strap movement. It cannot isolate cartilage or prove joint damage.
- Quality. The first 150 samples establish a quiet reference. The software checks sample continuity, mean rate, time gaps, frozen channels, saturation, baseline stability, relative rotation, packet CRC and microphone quality. Limits are provisional. Minor timing variations are plotted at uniform spacing. Check alignment and visible motion manually. No automatic detection of every strap slip.
- Comparison. Pin one recording and load another under matching conditions. CSV discards audio and hardware metadata, so retain session JSON as the original. CSV with error flags cannot be exported. Loading CSV cannot establish its provenance.
- Modelling. **RESEARCH.md** covers optional Isolation Forest and gradient boosting evaluation. The separate gait experiment uses labelled cohort data. No validated thigh/shin model is included. The application does not diagnose osteoarthritis, direct referrals or estimate clinical risk.

## Source map
| Path | Purpose |
| --- | --- |
| firmware/KneeMotion/KneeMotion.ino | ESP32 acquisition, optional audio, serial watchdog |
| firmware/KneeMotion/Frame.h | Little-endian layout and checksum |
| analysis.js | Parser, fusion, cycles, signal checks and FFT |
| index.html | Dashboard, serial controls, exports and print |
| serve.py | Restricted local server for browser hardware access |
| research.py | Paired model evaluation on independent outcomes |
| tests/ | Repeatable synthetic and interface tests |
| BUILD.md | Components, pinout, assembly, acceptance checks |
| RESEARCH.md | Design evidence, limitations, data format and tests |

## Scope and privacy
Use a mechanical hinge on the bench. The assembly has no patient electrical safety, mounting, cleaning, clinical performance or regulatory clearance. Do not attach a USB-connected development kit to a patient. Human testing would require appropriate safety, consent, ethics, privacy and clinical review. Keep recordings in a protected folder outside the project and outside GitHub. A recording may contain identifiable voice data. Files are plain text without encryption. The local dashboard never uploads them.
