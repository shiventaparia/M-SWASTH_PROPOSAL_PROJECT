# Bench build and verification

Before building the hinge, run `.\Start-Bench-Windows.bat --usb` for the [one- or two-module wiring and USB check](BENCH-KIT.md#usb-sensor-check-before-building-the-hinge).

## Parts for one rig
| Quantity | Part | Selection detail |
| --- | --- | --- |
| 1 | ESP32 DevKit V1, ESP32-WROOM-32 | Original ESP32 with GPIO 21, 22, 25, 26 and 33 exposed. USB serial bridge capable of 921600 baud. |
| 2 | MPU6050 breakout | 3.3 V-compatible boards with accessible AD0 and I²C pull-ups to 3.3 V. Check the module schematic for supply requirements. |
| 1 optional | INMP441 I²S microphone breakout | Air microphone. Choose a board with L/R exposed. A raw piezo disc or analogue mic is not interchangeable. |
| 1 each | USB data cable, insulated prototyping board, short flexible leads, strain relief | No battery circuit needed on the bench. |
| 2 | Rigid sensor mounts | Mark the positive X and Y directions. |
| 1 | Hinged test jig with angular scale | Use known stops and an independently read protractor. |
| 1 | Laptop with desktop Chrome or Edge | For firmware upload and offline recording. |

## Wiring
Disconnect power while wiring. Check the actual pin labels. Never apply 5 V to the ESP32 signal pins. Use a common ground and short leads. Verify that parallel breakout pull-ups do not load the bus excessively.

| ESP32 | Thigh MPU6050 | Shin MPU6050 | INMP441 |
| --- | --- | --- | --- |
| 3V3 | VCC | VCC and AD0 | VDD |
| GND | GND and AD0 | GND | GND and L/R |
| 21 | SDA | SDA | — |
| 22 | SCL | SCL | — |
| 26 | — | — | SCK / BCLK |
| 25 | — | — | WS / LRCLK |
| 33 | — | — | SD / DOUT |

Addresses must be 0x68 and 0x69. Leave MPU INT, XDA and XCL unused. L/R low selects the left I²S slot. Check for local supply decoupling per the module datasheet. Mount the mic near the hinge with its port clear and wiring immobilised. Use the motion-only mode if absent. No force or pressure sensor is used.

## Flash and record
1. In Arduino IDE install **esp32 by Espressif Systems 3.1.3**. Select **ESP32 Dev Module** and the correct USB port. Open firmware/KneeMotion/KneeMotion.ino with Frame.h in the same folder. The sketch uses the core Wire and ESP-IDF I²S drivers.
2. Verify and upload. Alternatively, with Arduino CLI and Espressif's board index already configured, run the following from the project directory.

       arduino-cli core install esp32:esp32@3.1.3
       arduino-cli compile --fqbn esp32:esp32:esp32 firmware/KneeMotion
       arduino-cli upload -p COM5 --fqbn esp32:esp32:esp32 firmware/KneeMotion

   Replace COM5 with the board port. On reset the board prints KM_READY or IMU_ERROR at 921600 baud. Close the serial monitor before opening the dashboard.
3. Start with both boards flat, Z up, their positive X arrows pointing the same way along the jig. Place the Y axes parallel to the hinge pin. Rotation must be about Y. The sensor faces must remain in the same orientation convention. Secure all cables. Keep the microphone disabled for the first run.
4. Run the local server described in README.md. For the original aligned mechanical fixture protocol, explicitly select **Fixed-Y fixture mode**; otherwise follow the separate locked-hinge PCA calibration in README.md before capture. Expand **Record from ESP32**, choose **Connect & record**, then select the board. Wait for the sample timer, keep still for 2 seconds, then move the hinge slowly through five full excursions and return. Hold still for at least one second. Press **Stop**. Analysis runs after capture ends. A motion-only run requires no microphone. Maximum 12,000 frames.
5. Inspect the graph and save the JSON. Repeat with microphone enabled in a quiet, authorised setting. An INMP441 may capture speech. The board only enables its audio clock after the A command. Close the recording explicitly. A missing keepalive stops capture after about three seconds.

## Windows bench kit

Double-click [Start-Bench-Windows.bat](Start-Bench-Windows.bat) for the guided, offline mechanical-hinge test. The [bench kit guide](BENCH-KIT.md) covers the offline ZIP, installation, physical and replay modes, and local test packets.

## Windows hardware acceptance

From the KneeMotion directory, install the pinned ESP32 core and compile the full sketch. Use Arduino CLI 1.2.2 and Python 3 on PATH.

```powershell
$boardIndex = 'https://espressif.github.io/arduino-esp32/package_esp32_index.json'
arduino-cli core update-index --additional-urls $boardIndex
arduino-cli core install esp32:esp32@3.1.3 --additional-urls $boardIndex
arduino-cli compile --fqbn esp32:esp32:esp32 firmware/KneeMotion
arduino-cli upload -p COM5 --fqbn esp32:esp32:esp32 firmware/KneeMotion
py -3 -m pip install pyserial==3.5
py -3 -m serial.tools.list_ports
py -3 accept_hardware.py --port COM5 --seconds 10
```

Replace COM5 with your board's port. Close Arduino Serial Monitor and the dashboard connection first. Mount both sensors on a mechanical hinge for the same leg. Start with the microphone disconnected or inactive. During the capture window, gently rotate **each** sensor mount so both gyroscopes show movement. Rotate the base of the jig as well as the hinge if the thigh mount would otherwise remain still.

The command writes a dated JSON report in the local `acceptance-reports` folder. Exit code 0 means PASS and code 1 means RETRY. The report contains only transport and sensor summaries. It stores no raw samples and sends nothing over the network. Use bench fixtures without patient data. The optional idle `V` command reports a firmware identifier; older firmware can still capture motion with a null identifier.

PASS requires the requested device time, 95–105 verified frames/s, no missing sequence numbers, CRC failures, unexpected status flags or reset evidence, and a maximum timestamp gap of 30 ms. Both sensors must report changing values and at least 20°/s of peak-to-peak change on one gyro axis. A motionless mount or a clipped sample calls for a retry. The dropped-frame estimate uses sequence gaps, so a bad-CRC candidate may already be counted in missing sequence frames. The counters must not be added. Trailing bytes are recorded separately because the host can stop between frames.

Replay uses the same parser and checks. Run `py -3 tests/hardware_acceptance.py` to exercise generated synthetic fixtures without serial hardware or pyserial. To assess a local KM2 byte stream made on a bench, run `py -3 accept_hardware.py --replay path/to/bench.bin --seconds 5`. Replay assessments are explicitly labelled in the reports.

### Live checks still required

Flash the compiled sketch onto the actual ESP32 and run the command on a Windows USB connection at 921600 baud. Save a report from a full run, repeat after refitting both sensors, and unplug the cable during a run to verify that the actual serial driver returns RETRY. Then compare the hinge measurements against known angles and repeat the test across remounts. A packet-level pass establishes bench communication and sensor activity only. The next product gap is repeatable angle accuracy after sensor remounting, which requires measured error against a physical reference jig.

## Reference hinge and remount test

Use the [printable single-leg hinge and keyed sensor mounts](fixture/README.md) to compare the saved session angle trace with independent angle readings before and after removing both sensors. The guide includes the editable board geometry, a two-operator procedure and offline error calculations.

## Acceptance checklist
| Test | What to record | What to do with a failure |
| --- | --- | --- |
| Two-minute stationary capture | Rate, index continuity, relative drift in exported raw data. A low-motion warning is expected. | Inspect supply, orientation, wiring and USB bridge. |
| 0°, 30°, 60°, 90° hinge stops | Five repeats per angle, measured excursion, signed difference and mean absolute error. Start flat each time. | Inspect Y alignment, bias and rotation speed. |
| Refit | Remove and reattach both sensors between runs. Record the spread. | Improve locating features on the mounts. |
| Five unloaded hinge cycles | Compare counts and time against independent video or timer using the same threshold definition. | Inspect partial returns, bouncing and movement outside the plane. |
| Known 1 kHz tone | Look for a dominant bin near 1 kHz. Try silence and deliberate room noise. | Check mic power, L/R, SD, clipping and mounting. |
| Repeated mechanical tap on jig | Measure time offset between acceleration and audio peaks from JSON. Repeat across runs. | Do not infer event timing until lag and jitter are characterised. |
| Packet loss | Generate fixtures with node examples/generate.js, then import examples/gap.csv. | Expect withheld motion outputs. |

Proposed engineering targets for discussion are 95–105 Hz, no missing rows, excursion MAE at most 5° and five-cycle timing error at most 1 s. They are not measured results. Timing and acoustic alignment require separate checks.

## Data transport
The board sends 360-byte frames at approximately 100 Hz. The serial line uses 921600 baud, 8N1. Each frame carries 160 mono PCM samples when enabled. I²S uses two 32-bit slots at 16 kHz, retaining the high 16 bits of the left slot. Audio represents a preceding block. The device timestamps the subsequent, sequential IMU reads. The two IMUs and the mic are not sample-synchronous.

| Offset | Encoding |
| --- | --- |
| 0 | Four ASCII bytes KM2! |
| 4, 8 | uint32 sequence and micros() timestamp, little endian |
| 12 | uint16 flags. Bits 0 and 1 indicate IMU read errors, bit 2 audio overflow, bit 3 motion-only mode. Host bit 4 indicates decoder loss. |
| 14 | 12 signed int16 values, thigh then shin, each ax ay az gx gy gz. Divide by 8192 for g and 65.5 for degrees/s. |
| 38 | 160 signed int16 audio samples, zero when disabled |
| 358 | CRC-16/CCITT-FALSE over the preceding 358 bytes, seed 0xffff, polynomial 0x1021 |

ASCII host controls are M for motion, A for motion with audio, K for keepalive, X for stop and V for firmware identification while idle. The host converts accelerations to m/s². Older Stage 1 text firmware is compatible through CSV import only. It cannot stream into this new binary decoder. For existing recordings use the correct axis orientation and quiet start.

## Troubleshooting
- No port available. Use a USB data cable, check the bridge driver and close programs holding the port. Open the 127.0.0.1 URL printed by the launcher in desktop Chrome or Edge.
- IMU_ERROR. Verify AD0 straps and 3.3 V pull-ups. Confirm both addresses before resetting.
- Repeated rate errors. Check the USB bridge and cable at 921600. Avoid long jumper wires and background serial readers.
- Flat or inverted readings. A negative direction is allowed. Verify relative motion around Y and that both boards share the same orientation. A stationary thigh alone is acceptable.
- Sound follows the cable. Stabilise wiring, compare with ambient noise and repeat placement. Reject contaminated data.
