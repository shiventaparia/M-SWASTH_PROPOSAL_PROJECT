# KneeMotion Windows bench kit

## First run on Windows

Extract the entire ZIP to a short local path such as `C:\KneeMotion`. Double-click **Start-Bench-Windows.bat** inside the extracted folder. For the portable Windows x64 build, Python, pyserial and Node.js are included in `runtime`. Flashing still needs the Arduino tools and your board's USB driver. Keep the microphone disconnected.

| Choose | What you need | What to look for |
| --- | --- | --- |
| **P** | PC only | `REPLAY_COMPLETE` checks the software using synthetic data |
| **U** | Flashed ESP32, with zero, one or two modules | Check both address lines and WHO_AM_I |
| **M** | Two wired modules free to rotate | `MOTION_CONFIRMED` for separate A and B movement |
| **R** | [Mechanical hinge](fixture/README.md), two modules, gauge and two coded operators | Physical acceptance against provisional engineering limits |

Each launch creates a separate local packet. Type **Q** at a prompt to abort. During capture, use **Ctrl+C**. Keep the console visible for the timed cues. Start with **P** before connecting hardware.

## USB sensor check before building the hinge

Use the ESP32-WROOM DevKit and a 3.3 V-compatible MPU6050 breakout with 3.3 V I²C pull-ups. Leave the microphone disconnected. Unplug USB before changing wires.

| ESP32 | First module A | Second module B |
| --- | --- | --- |
| 3V3 | VCC | VCC |
| GND | GND | GND |
| GPIO21 | SDA | SDA |
| GPIO22 | SCL | SCL |
| Address strap | AD0 to GND for 0x68 | AD0 to 3V3 for 0x69 |

1. **One module today.** With soldered male headers on both boards, four female-to-female leads connect power, ground, SDA and SCL. Use a fifth lead from AD0 to a spare GND pin for A. Four suffice if the breakout already straps AD0 low. Test B alone at 0x69 with an available 3V3 connection for AD0. If the only 3V3 pin is occupied, use a proper splitter or wait for the breadboard. Leave INT, XDA and XCL open.
2. **Two modules later.** Use a breadboard and male-ended leads to share the four connections in the table. Set the two AD0 straps separately. Plug USB back in after wiring so the firmware checks both sensors at boot.
3. **Flash once.** Upload this kit's `firmware/KneeMotion/KneeMotion.ino` with Arduino-ESP32 3.1.3 and the ESP32 Dev Module target. Leave Frame.h beside it. Close Serial Monitor. An `IMU_ERROR` at startup is expected with fewer than two readable devices. The idle USB check still works. The same sketch runs full KM2 capture when both are ready.
4. **Run.** Use the portable launcher or install dependencies as described below. In PowerShell from this folder run `.\Start-Bench-Windows.bat --usb`, or double-click the launcher and choose **U**. Enter the detected ESP32 COM port. USB mode needs no Node.js. It sends X to stop streaming, V for the firmware ID and D for one idle probe of each address. It never starts a motion or microphone stream.

`NO_RESPONSE` means neither address acknowledged. `SINGLE_ADDRESS` means one address returned the expected identity and a complete motion register block. When two modules are wired, the same address on both, loose jumpers and an unpowered board can give the same observation. Test each alone and check AD0. Both addresses normally report WHO_AM_I **0x68**. `BOTH_READABLE` means you can try the **M** check. A register read alone cannot establish accuracy, motion or independent streams. See the [MPU6050 register map, section 4.32](https://invensense.tdk.com/wp-content/uploads/2015/02/MPU-6000-Register-Map.pdf#page=45).

Each attempt saves a local summary with physical acceptance **NOT_TESTED**. A busy port requires closing other serial apps. For an old or missing firmware reply check the selected port and upload the matching sketch. After unplugging, reconnect and recheck the port number before retrying.

## Check movement without a hinge

Choose **M** or run `.\Start-Bench-Windows.bat --motion`. This automatically checks the firmware and both addresses before the 16-second KM2 motion check. If two boards are fixed to one breadboard, separate them with suitable jumper leads first, with USB unplugged. Use insulated supports, slack leads and one moving module at a time.

1. Rest both modules on the table and press Enter. Wait for the first rotation cue.
2. At 2 seconds, rotate A gently back and forth through roughly 30–45° several times. Leave B on the table. At 7 seconds, put A down.
3. At 9 seconds, rotate B the same way. Leave A still. Put B down at 14 seconds and wait for the result.
4. If the wrong module appears to move, check the labels against AD0. If both move, check whether wires are tugging the other module. Review the printed frame rate, CRC count and gyro spans. Repeat with a new run after correcting any problems.

This check runs the existing dual-IMU acceptance rules. It also checks the middle three seconds of each movement. Relative to the median of the first 1.5 seconds, at least one gyro axis on the moving module must reach 20°/s in at least 15% of window samples. The stationary module may exceed 10°/s in at most 5%. The same quiet rule applies to the starting baseline. These are provisional troubleshooting thresholds. The summary records the measured fractions and physical **NOT_TESTED**. Only **R** evaluates hinge accuracy and remounts.

## Setup and local storage

- **Portable ZIP** uses its bundled runtimes offline. In manual review commands below, substitute `.\runtime\python.exe` for `py -3` and `.\runtime\node.exe` for `node`.
- **Source or small ZIP** requires Python 3.10+ and pyserial 3.5 for USB or motion. For an offline installation with a staged wheel, run `py -3 -m pip install --no-index --find-links .\wheels pyserial==3.5`. Replay and the full bench workflow also require Node.js 18+ on PATH.
- **Hardware** uses the matching [ESP32 sketch](firmware/KneeMotion/KneeMotion.ino) at 921600 baud. If `kneemotion-km2-usb-v2` is already flashed, the same firmware works for U, M and R. Close any other app using the port. Both motion workflows check the selected port and both sensor addresses before capture.
- **Output** goes to `%USERPROFILE%\KneeMotion Bench Runs`. For a different writable local parent, run `.\Start-Bench-Windows.bat --out "D:\Bench Runs"`. Each start creates a fresh UTC timestamp and UUID directory.

## Real bench procedure

- Confirm the [v1 provisional targets](fixture/provisional-targets.md) before proceeding. Enter the rig ID, as-built fixture revision, firmware build ID, two operator codes, instrument model and asset codes, calibration record code and resolution. Check the gauge zero, calibration and installed axis direction. Enter the fixed angle sign from a slow lift, normally `-1`. Use your equipment log to link the flashed build ID to its binary and the fixture revision to its measured configuration.
- During the 10-second acceptance capture, move both mounts gently as prompted. Refit the carriers to the keyed saddles. With the independent gauge referenced to the fixed arm, measure the backlash at 60° by approaching the same mark from below and above. Enter both readings.
- **Before remount**, lock arm A and align A and B at physical zero. Enter the initial gauge readings on both arms. Keep the jig still before the first move cue. Leave A fixed for the whole capture. The reader watches the independent gauge and writes down B's actual reading at each **READ NOW** cue. If needed, reverse the gauge polarity consistently so B's values increase with flexion. The arm remains still through each window. Keep holding until the next cue. Use the zero on return as the final hold.
- After the capture, enter the four readings taken during the cues. If you missed one, moved the fixed arm, or could not settle in time, enter **Q** instead of estimating a reading. Then fully remove both carriers, refit them by hand and confirm the remount. Repeat the zero and hold measurements. The kit records both physical zero readings and subtracts the starting B reading from each B hold reading, which is equivalent to referencing B to the fixed A and taking the change from the starting A–B difference.
- The kit gives move cues at 3, 13, 23 and 33 device seconds and reads one-second windows starting at 9, 19, 29 and 39 seconds for **30°, 60°, 90° and return to 0°**. Both captures run 43 seconds. The kit treats a reference more than 5° from its target, movement over 2° within a hold window, or delayed timing cues as setup faults that require a retry. The angle calculation and quality checks come from the dashboard decoder and fixture angle reader. The paired results use the existing worksheet and comparator.
- A clear complete run is compared with the provisional limits for per-stage MAE, maximum absolute change in paired signed error, absolute return-to-zero error and backlash. A threshold miss after a complete test yields **FAIL**. An interrupted or unusable run yields **ABORTED** or **RETRY**. Subsequent steps remain **NOT_TESTED**. Repeat with a new packet. Follow the fixture guide's additional pairs and swapped roles when assessing repeatability across operators.

## Evidence and replay

`summary.json` is the packet index and result. It contains the run ID and UTC timestamps, provenance and source hashes, firmware marker, physical setup and operator codes, frame-quality counts, gauge readings, window timing and summaries, limits and disposition. `readings.csv` is a completed pair in the fixture worksheet format when available. Run `py -3 fixture/compare.py "<packet>\readings.csv"` to reproduce the paired calculation. A forcibly closed process can leave a checkpoint with `INCOMPLETE` and an in-progress step. Treat that checkpoint as a retry and keep it with the evidence.

Raw evidence is off by default. Type **KEEP** in real mode to save clean CRC-validated motion frames under the packet's `motion` folder. The retained streams use a firmware marker header and contain zero microphone bytes in the audio field. Even with opt-in, a transport-invalid capture contributes diagnostic counts only. Summary JSON contains measurements and provenance only. Never use patient identifiers, names, or recordings. For frame-level review of a retained hold, run `node bench/hold_angles.js --motion "<packet>\motion\before.bin" -1 9 19 29 39` with the packet's recorded sign and the chosen stage file. The stored motion-frame SHA-256 covers those bytes after the header.

Replay always displays **SYNTHETIC REPLAY** and sets the physical result to **NOT_TESTED**. The supplied fixture is generated locally from known nominal holds. Run `.\Start-Bench-Windows.bat --replay`, or generate input files in a new folder with `py -3 -m bench.synthetic D:\SyntheticCapture` from the extracted kit and pass that directory with `--replay D:\SyntheticCapture`. External replay input must have the synthetic firmware marker and the three expected capture names. This lets you exercise short, missing or damaged synthetic inputs safely. Exit code **0** means a readable USB address, MOTION_CONFIRMED, physical PASS or REPLAY_COMPLETE, as identified in the packet. **1** means unsuccessful run and **2** means command usage or launcher setup failure.

## Build the offline ZIP

For portable Windows x64, run the following in the checkout's KneeMotion directory. Only the first command downloads dependencies. The builder checks the staged archives and licences against pinned SHA-256 values. The portable ZIP includes Python 3.13.12, pyserial 3.5 and Node.js 24.14.0.

```powershell
py -3 -m bench.portable ..\stage
py -3 -m bench.package_kit ..\KneeMotion-Windows-x64.zip --portable ..\stage
```

For the smaller build, from the branch's `KneeMotion` directory, run `py -3 -m bench.package_kit ..\KneeMotion-Bench.zip`. Optionally add `--pyserial-wheel "D:\Staged\pyserial-3.5-py2.py3-none-any.whl"` to include the staged wheel. Use `python3` instead of `py -3` on Linux. The command uses an explicit source list, fixed ZIP metadata and text line endings, and includes a SHA-256 manifest. It requires a new ZIP destination. It ships the launcher, bench code, fixture guides and templates, and firmware source. Stage Python, Node.js and the board's Windows driver separately. Existing results and recordings are outside the package source list.

Run the package and launcher checks from a checkout with `py -3 tests/bench_kit.py` or `python3 tests/bench_kit.py` on Linux.

Run `py -3 tests/usb_bringup.py` for simulated serial cases against the packaged entry point. On Windows the tests invoke the batch launcher.

## Windows and physical verification

First run **U** with the ESP32 alone, A alone, B alone and both together, powering down before each change. Check the reported addresses and identity against the table. Confirm the USB packet has no raw files and shows physical NOT_TESTED. Check a busy port, an older sketch and a disconnect during the query, then repeat with the matching sketch and both modules. Check **M** once with correctly timed movements and once moving the wrong module. Expect MOTION_CONFIRMED and RETRY respectively.

1. Extract the built ZIP to a Windows folder with spaces. Disconnect networking and use Explorer to launch it. Run the built-in replay twice. Verify the console stays open, each result says `REPLAY_COMPLETE` and `NOT_TESTED`, and two distinct packet paths exist. Run the external replay with a missing or damaged file and verify `RETRY`.
2. In real mode confirm that no board or an absent COM number yields `RETRY`. Use a second application to hold the correct port open and confirm the kit reports the access failure. Close the other app, re-launch and confirm the USB driver opens the correct port at 921600 baud. Verify the actual flashed firmware marker and both IMUs' motion during acceptance. Move only one sensor on a separate attempt and verify `RETRY`.
3. With the mechanical fixture and two coded operators, complete both stages at the four READ cues, physically remove and refit both carriers, and independently audit the gauge notes and worksheet against the packet. Verify the measured result using the printed limits. Confirm default runs contain no motion folder, then verify a separate KEEP run writes three motion-only streams and reproduces the hold angles. Check the packet's firmware build and fixture revision against the equipment log.
4. On separate attempts unplug USB during acceptance and during a hold capture. Also enter **Q** at a prompt after the first stage. Verify the final packet gives a retry or abort, later checks remain **NOT_TESTED**, and new attempts preserve earlier evidence.
