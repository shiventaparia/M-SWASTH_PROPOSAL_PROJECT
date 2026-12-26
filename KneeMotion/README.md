# KneeMotion 2.0
**Shiven Taparia • M-Swasth proposal • Engineering bench prototype**

Two MPU6050 motion sensors, an ESP32-WROOM and optional INMP441 digital microphone. No force sensors, phone app, database, API key, cloud service or Python package needed for the dashboard. The demo works without a board.

[Training and testing](RESEARCH.md) covers optional local knee models. Both sensors mount on the same side of a test hinge.

## First minute
1. Extract the ZIP. Open **index.html** in desktop Chrome or Edge with all four JavaScript files beside it. The starting recording is synthetic.
2. The generated input moves through 68° five times with a 625 Hz test tone. Expect about 67.8° excursion, five cycles, 89.1°/s peak relative speed and a 625 Hz peak. These are software fixtures.
3. Click **Pin current**, then **Test a data gap**. Five missing samples force review and hide the measurements. Run **node examples/generate.js** to create synthetic CSV fixtures. Load **examples/steady.csv** to see motion alone.
4. Use **Print bench summary** and choose Save as PDF. It includes provenance, quality, motion estimates and the pinned comparison, but excludes audio and model outputs. Save session preserves both streams and device flags. Audio can include conversations. Save only authorised data. Refreshing the page clears in-memory history.
5. For a real bench capture follow **BUILD.md**. On Windows with Python 3.8 or newer installed, run **Start-Windows.bat** or run **py serve.py**. On macOS/Linux run **python3 serve.py**. Open the printed local address in desktop Chrome or Edge. Stop the server with Ctrl+C.

### Launcher checks
- Run `python serve.py --check` to check the five dashboard files without starting the server. This does not check sensors or the USB connection.
- If the default port is already occupied, run `python serve.py --port 0` and open the address it prints. Add `--no-browser` if you want to open it yourself.
- The live capture button is unavailable when the dashboard is opened as a file. Demo mode, imports and exports still work. Use the local launcher to access the ESP32.
- Maintainers: run `python tests/launcher.py` for a loopback HTTP smoke test.

## What the prototype can establish
- Motion. Calibrated analysis estimates each sensor hinge direction by PCA of a locked-assembly swing, makes the axes parallel by resolving their signs from simultaneous motion, and builds orthonormal frames using gravity. Fixed-Y mode remains explicit for aligned fixture tests. The angle starts at zero. Excursion is the largest relative angle minus the smallest. Speed comes from the difference of the Y gyroscopes after removing initial bias. Timing spans the first departure through the fifth return. This is a threshold-based cycle estimate, not a clinical chair-rise time.
- Sound. The dashboard removes low frequencies with a first-order high-pass filter near 100 Hz. It displays a 10 ms RMS envelope and an average spectrum from successive 512-point Hann windows with 50% overlap. Frequency spacing is 31.25 Hz. Peak search covers 125–4,000 Hz. Levels are digital, not calibrated sound pressure. An air microphone can pick up the room or strap movement. It cannot isolate cartilage or prove joint damage.
- Quality. The first 150 samples establish a quiet reference. The software checks sample continuity, mean rate, time gaps, frozen channels, saturation, baseline stability, relative rotation, packet CRC and microphone quality. Limits are provisional. Minor timing variations are plotted at uniform spacing. Check alignment and visible motion manually. No automatic detection of every strap slip.
- Comparison. Pin one recording and load another under matching conditions. CSV discards audio and hardware metadata, so retain session JSON as the original. CSV with error flags cannot be exported. Loading CSV cannot establish its provenance.
- Modelling. **RESEARCH.md** covers optional Isolation Forest and gradient boosting evaluation. No validated thigh/shin model is included. The application does not diagnose osteoarthritis, direct referrals or estimate clinical risk.

## Source map
| Path | Purpose |
| --- | --- |
| firmware/KneeMotion/KneeMotion.ino | ESP32 acquisition, optional audio, serial watchdog |
| firmware/KneeMotion/Frame.h | Little-endian layout and checksum |
| analysis.js | Parser, fusion, cycles, signal checks and FFT |
| index.html, dashboard.js, serial.js | Layout, dashboard state/exports, serial handshake and capture |
| serve.py | Restricted local server for browser hardware access |
| train.py and screening.js | Fit and load local motion or motion-plus-audio models |
| research.py | Paired model evaluation on independent outcomes |
| tests/ | Repeatable synthetic and interface tests |
| BUILD.md | Components, pinout, assembly, acceptance checks |
| RESEARCH.md | Design evidence, limitations, data format and tests |

## Scope and privacy
Use a mechanical hinge on the bench. The assembly has no patient electrical safety, mounting, cleaning, clinical performance or regulatory clearance. Do not attach a USB-connected development kit to a patient. Human testing would require appropriate safety, consent, ethics, privacy and clinical review. Keep recordings in a protected folder outside the project and outside GitHub. A recording may contain identifiable voice data. Files are plain text without encryption. The local dashboard never uploads them.

## PCA calibration workflow
1. Record a dedicated motion-only calibration (fresh capture, no previous motion). Hold still for two seconds; keep the hinge locked and swing the whole assembly about the horizontal hinge axis together several times. Stop after one second still.
2. Select **Use recording as calibration**. Both sensors must show sufficient planar motion and strongly correlated angular velocity. No calibration is inferred for a stationary thigh.
3. Keep both mounts unchanged. Capture a separate five-cycle run with two seconds still at the start and one second still at the end. PCA results are withheld if quality fails. Recalibrate after any remount. Slippage during capture may go undetected, especially rotation about the hinge axis; the synthetic stress report quantifies this limitation.
4. Fixed-Y fixture mode preserves the original alignment-dependent analysis for existing hinge hold tests. Fixed-Y models remain compatible with hinge5-v1. PCA features use hinge5-pca-v2, which can now be trained and scored separately with matching provenance and model analysis version. See RESEARCH.md. Never mix protocols or re-label a fixed-Y export as PCA.
5. Session JSON and features record capture UTC (unknown for legacy CSV), queried firmware, analysis version, analysis time, threshold snapshot, and calibration transforms. Reopening remains unverified. Do not mistake editable JSON for signed evidence.
6. USB firmware v3 retries initialization and responds to D with both addresses. If diagnostics fail, the dashboard identifies the failing address and blocks capture. Motion-only does not initialize I2S. No physical verification is claimed.

See [stress results](validation/stress-results.md) and [public dataset validation plan](validation/README.md).
