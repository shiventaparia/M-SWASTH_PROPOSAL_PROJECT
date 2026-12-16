# Single-leg reference hinge

Use this fixture to measure angle error on a bench before and after removing and refitting both MPU6050 carriers. A is the fixed thigh sensor at I²C address 0x68. B is the moving shin sensor at 0x69. Run motion-only. The microphone can stay disconnected.

## Print or regenerate

Print these single-page A4 templates at **Actual size / 100%**. Measure both sides of the 100 × 30 mm box. Use the PDF files for printing and the SVG files for editing or rendering.

| Template | Use |
| --- | --- |
| [arms.pdf](printable/arms.pdf) | Cut and drill both wooden arms |
| [scale.pdf](printable/scale.pdf) | Locate nominal 0°, 30°, 60° and 90° holds |
| [mount-A.pdf](printable/mount-A.pdf) | Fixed arm carrier and saddle |
| [mount-B.pdf](printable/mount-B.pdf) | Moving arm carrier and saddle |

Before drilling, measure each PCB outline, mounting hole centres and hole diameters, connector and standoff clearance, and sensor-axis orientation. Edit [dimensions.json](dimensions.json) for A and B separately. The bundled 36 × 26 mm pattern is a drafting example. It does not specify an MPU6050 breakout standard. All coordinates are millimetres in the top view of the carrier, from its upper-left corner. Preserve the configured saddle so both plates seat flat. The generator checks fit within the template, hole clearance and distinct key patterns. Measure physical fasteners and check their fit on scrap.

From the KneeMotion directory:

```powershell
py -3 fixture/generate.py
inkscape fixture/printable/mount-A.svg --export-filename=fixture/printable/mount-A.pdf
```

Repeat the Inkscape command for each regenerated SVG you plan to print. Check its ruler box before cutting or drilling.

## Build the jig

- Cut two straight wood or plastic bars and two pairs of rigid carrier and saddle plates. Use the dimensions in the printouts. For the default layout the bars are 155 × 30 × 24 mm and the plates are 70 × 50 mm. Use plates thick enough to hold dowels and a threaded insert without protruding hardware. Use only rigid, flat seating faces.
- Mount A horizontally to a rigid upright bench backplate with a square and two clamps or screws. Its pivot end points right. Mount B on the same horizontal M6 shoulder bolt or smooth-shank bolt, extending to the right at zero. Build the fixed backplate bracket around the actual bolt and spacers. Stack washers or bushings to keep the arms from scraping and tighten a locknut to remove side play while allowing free motion. Check that the hinge rotates up through 90° and stays clear of all mounts, fasteners and cables. Add a removable block or light clamp to hold each angle during capture. Keep the hinge still while you read it.
- Screw each saddle to the broadest practical flat surface on the **top edge** of its bar at zero. Transfer the side template's saddle centre using a square and centre the plate across the bar depth. The two flush saddle screws run along the arm. Seat the board carrier on the saddle with its two unlike locating pins (default Ø3 mm and Ø4 mm), then tighten a hand screw into the saddle insert. Fix the pins in the saddle and give the matching carrier holes a close sliding fit. Seat the carrier fully with no rocking. The shifted small pin on B makes the patterns different. Confirm that the plates cannot seat swapped or reversed. Use the hand screw only to clamp, never to force the key.
- At zero, orient both IMU axes to the same global direction. Mark **+X to the right**, **+Z up** and **+Y along the pivot away from the observer** on both carriers with the front scale facing the observer. For A, +X points toward the pivot. For B, +X points away. Check the actual PCB axes and rotate the board pattern if needed. Verify flat baseline readings and rotate B slowly to establish the single sign used by the angle reader. In the expected orientation its raw pitch decreases as B lifts.
- Mount the PCB with insulating standoffs and leave clearance for solder joints. Tie the insulated leads to the carrier through the strain-relief holes. Anchor a second tie to each arm and leave a loose service loop near the pivot. Keep leads away from the moving joint. Leave enough slack to lift both carriers off before and after refitting. Check that cable tension does not lift a carrier or move the pointer.
- Fix the paper scale to the **stationary backplate** parallel to the movement plane. Align its centre to the bolt and its zero ray to the fixed arm's horizontal line extended right. Fix a thin radial pointer to B so it reaches the printed scale with a small clear gap. View straight on to minimise parallax. Use the marks to position the arm. Use a separate digital angle gauge or mechanical inclinometer placed on a straight datum along each arm to record the actual relative angle at each hold. Check its zero and stated resolution. Do not enter nominal marks as reference readings. Check and record backlash by approaching a mark from both directions before running the protocol.

## Two-operator remount measurement

Use the [hardware acceptance command](../BUILD.md#windows-hardware-acceptance) first. Both mounts must move during that check. Then lock A and record the reference hinge test in the local dashboard with audio disabled.

1. Assign a rig ID and pair ID. Operator 1 fits the sensor carriers and moves the jig. Operator 2 records the independent angle and time of each hold without using the device angle to set the reference. Record the reference instrument, its resolution, build revision and firmware ID in a local lab note. Use short operator codes.
2. At the horizontal zero position, note the gauge reading on A and on B. Define the starting difference as the reference zero for this capture. Start recording, hold still for at least three seconds, then move B to the 30°, 60° and 90° marks in order. Return to the zero mark. At each mark hold for at least five seconds, log a one-second window start using the dashboard's capture timer after the arm settles, and record the gauge difference relative to the starting reference zero. Read the reference within that same window. Use the same lift direction and one fixed sign for all captures. Leave at least one second after the last window before pressing Stop.
3. Click **Save session** and keep the JSON outside the repository. Use Node.js 18+ to calculate the median device angle in each timed window. This uses the dashboard's existing angle algorithm and quality checks. Use the measured sign in place of `-1` and the four actual times in place of the example times.

       node fixture/read_angles.js C:/Bench/before.json -1 5 11 17 23

   Inspect the returned angle span and revisit windows that include movement. Transfer the median to the device column in a local copy of [readings-template.csv](readings-template.csv). The times map to targets 30, 60, 90, 0 in that order. The zero reading is taken on return and measures closure relative to the starting pose.
4. Operator 1 removes both carriers completely and refits them by hand. Leave the saddles, scale and hinge fixed. Begin a new recording and repeat the same procedure and zero step as `after`. Use the same ID pair, operator codes and independent reference instrument. The test measures repeatability after the normal session zeroing step. Preserve the physical zero readings in the lab note to identify differences before software zeroing.
5. Swap roles and repeat with a new pair ID. Run at least two full pairs per mounting operator for an initial engineering check. Repeat any interrupted session and retain the reason in the lab note. Save the report locally using Python 3. The comparator rejects missing or duplicate before/after targets and operator switches within a pair.

       py -3 fixture/compare.py C:/Bench/readings.csv --out C:/Bench/angle-summary.json

Signed error is device angle minus actual reference angle. MAE is the average absolute signed error, reported separately before and after remount. The paired error change subtracts the before error from the after error at the same target, accounting for changes in the independently measured reference angle. The report also keeps both raw angle readings and both angle changes.

The comparator applies **no performance thresholds**. See [provisional targets](provisional-targets.md) separately. The only populated CSV in this folder is [synthetic-readings.csv](synthetic-readings.csv), an arithmetic fixture with no bench or patient data. Keep physical recordings, manual readings and reports outside Git.
