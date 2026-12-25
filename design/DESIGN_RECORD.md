# Strain-wave gear and planetary roller screw

First build. Numbers come from `python -m design_model.run`. Drawings are concept DXFs, not fabrication releases. Money figures are planning allowances, not quotations.

## What gets built first

Three things, in this order:

1. **C0, a lead and pitch comparator.** Both parts fail by pitch error long before they fail by motor size. The comparator is the instrument that tells us whether a tooth or a thread is actually good.
2. **SW-R0, a ring-type strain-wave coupon** at **40:1**, module **0.450 mm**, on the existing rotary-bench centerline (axis Y = 130 mm, Z = 140 mm).
3. **PRS-R0, a planetary roller-screw coupon** at **16.000 mm** screw pitch diameter, lead **5.000 mm**, loaded in a frame. It does not wait for a robot leg.

The 6:1 planetary baseline stays the comparison for backdrive and reflected inertia. This package does not replace that baseline. It builds the two mechanisms we cannot buy as a supply, and the machines those mechanisms require.

## Problem each one has to solve

**Strain-wave.** Put a high ratio in one stage, with many teeth in mesh, inside a joint-sized ring, and make the flexspline, the circular spline, and the wave-generator cam here. The screening duty is the same surrogate already used for the rotary bench: **15 N·m at 60 rpm sustained** and **40 N·m at 60 rpm for one second**. Those are not a product rating.

**Planetary roller screw.** Carry a continuous **5 kN** and a one-second **15 kN** in a screw small enough to grind on a machine we build, over a **100 mm** stroke, at **50 mm/s**. A knee joint at a 15 mm lever only needs about 1000 N continuous and 2667 N peak. A ball screw can do that. The roller screw is justified by the 5 kN class, where the contact patch, not the lever arithmetic, is the limit. The knee force is a second operating point on the same screw, not the reason to build the grinder.

**Machines.** For each critical dimension, the order is: error that moves load or life, then the tolerance, then the measurement uncertainty, then the machine. C0 exists so G0, the thread grinder, has an acceptance test. G0 is not cut until C0 repeats a master.

## Strain-wave coupon SW-R0

| Quantity | Value | Status |
| --- | --- | --- |
| Ratio | 40:1, output reverses | tooth count |
| Teeth | flexspline 80, circular spline 82 | |
| Module | 0.450 mm | first-process floor 0.45 mm |
| Pressure angle | 30°, stub, addendum 0.8 m, dedendum 1.0 m | zero profile shift |
| Pitch diameter | 36.000 mm | undeformed flexspline |
| Wall under the root | 0.450 mm | |
| Face | 8.000 mm | |
| Radial deflection w | 0.450 mm | equals the module, two-tooth difference |
| Ovalization stress | 188 MPa | allowable 280 MPa, fully reversed, screening |
| Peak tooth bending at 40 N·m | 195 MPa | allowable 400 MPa, heavy zone 60%, peak tooth twice the zone average |
| Shear at 40 N·m | 47 MPa | |
| Nearest limit | ovalization | still inside the allowable |
| Assumed forward efficiency | 0.81 | not a measurement |
| Motor torque at 15 N·m / 40 N·m | 0.46 / 1.23 N·m | efficiency in the denominator |
| Motor speed at 60 rpm out | 2400 rpm | |
| Heat in the gear at 15 N·m, 60 rpm | 22 W | from the assumed efficiency |
| Gearset mass, no motor | 30 g | ring, teeth, circular spline |
| Diaphragm | R 18.000 mm, wall 0.500 mm, length 40.000 mm | |
| Torsional stiffness | 32768 N·m/rad | tube formula |
| Twist at 15 N·m | 0.0262 deg | |
| Encoder for 50 counts at 15 N·m | 20 bit | on that twist |

The ratio is the lightest design that passes the stress limits **and** the wire-EDM floor (module and wall at least 0.45 mm). A higher ratio would shrink the motor and multiply reflected inertia by the square of the ratio. That trade is not taken on the first article. The selected wall is the 0.45 mm floor. The first three rings are a turning test of that wall. If the wall cannot be held round and uniform, the next row of `design/sw_sweep.csv` is a thicker wall at a higher stress, not a new theory.

A 50:1 first-process alternative is module 0.450 mm, wall 0.450 mm, face 8.000 mm, pitch diameter 45.000 mm, gearset 37 g, motor 0.38 N·m at 3000 rpm, ovalization 119 MPa. It is heavier than the selected ratio and reflects more rotor inertia, so it is not the first article.

The lightest design with no module floor is ratio 50:1, module 0.300 mm, wall 0.300 mm, gearset 23 g, ovalization 119 MPa. That module is below the wire-EDM floor. It is the justification for a tooth grinder later, not the first coupon.

Ovalization stress is `E * 3 * t * w / (2 R^2)` for an inextensional two-lobe deflection `w cos 2φ`. Every point sees two fully reversed cycles per input turn. At 2400 rpm that is 80 stress cycles per second. The coupon gate is 10 million input revolutions at this deflection, then a crack check. Idling spends that life too, because the wave generator ovalizes the ring even at no torque.

Tooth load is not split evenly. One mesh zone is given 60% of the tangential force, and the peak tooth inside that zone is twice the zone average. About a third of the teeth are taken as in contact in each zone. The rim factor uses the wall under a 0.810 mm whole depth.

### Against the 6:1 planetary baseline

The baseline, carried forward from the rotary program at an assumed 90% gearbox efficiency:

| | 6:1 planetary | SW-R0 40:1 |
| --- | --- | --- |
| Motor torque at 15 N·m | 2.78 N·m | 0.46 N·m |
| Motor torque at 40 N·m | 7.41 N·m | 1.23 N·m |
| Motor speed at 60 rpm out | 360 rpm | 2400 rpm |
| Heat at 94 W out | 10 W | 22 W |
| Inertia multiplier, rotor to joint | 36 | 1600 |

Reflected inertia at the joint is rotor inertia times the square of the ratio. For the two inertias to match, the strain-wave rotor has to be at most **2.25%** of the 6:1 rotor. With the placeholder rotors 8.0e-06 kg·m² and 1.2e-04 kg·m², the joint sees 0.0128 kg·m² from the strain-wave motor and 0.0043 kg·m² from the planetary motor. Those two rotor values are assumptions waiting on a real motor drawing. The multiplier is not an assumption.

The proportional-loss reverse efficiency at the assumed forward value is 0.77. That is not a backdrive measurement. The bench has to measure torque at the output with the motor leads open, at several speeds, before anyone claims the joint can be backdriven.

Major-axis mesh gap from the DXF profiles (distance from the deflected flexspline outline to the circular-spline space outline): minimum 0.0076 mm, median 0.1703 mm. Expanding every radius by w while keeping polar angle stretches tooth arc length by about w/R = 2.5%. An inextensional ring does not stretch the neutral line that way. The difference is a profile correction owed after the first pair is measured, not a reason to delay the coupon. The tooth we cut is a 30° stub involute with zero shift. It is not a copied commercial profile. A freedom-to-operate review is still required before this is sold; the basic strain-wave principle (Musser) is long expired, and specific modern profiles are not assumed to be.

### How SW-R0 is made

Ring, not a cup. A cup is the better production flexspline and the worse first fixture. The ring can be turned, clocked, and wire-EDM'd.

Material is 18Ni-250 maraging so the thin wall is aged, not quenched. Sequence: machine leaving a measured wall, cut the teeth, age the rings free on the age plate, then measure the same wall and the same tooth spaces. The expanding mandrel stays out of the furnace. A support that grows differently from the ring will yield the 0.450 mm wall. The published 18Ni-250 starting cycle is 482 °C for 3 h. Confirm it with the treater. It is not a result from our furnace.

The ring's own weight on its face is 0.63 kPa. That load is not the distortion. The distortion is residual stress from turning and from the wire cut, relieved at temperature.

After the age, the wall still has to keep ovalization at or below 280 MPa at the design deflection. That is a wall no thicker than 0.669 mm, and added ovality no larger than 219.40 µm on top of the cam deflection. The pitch-line arc of a tooth space may change by at most 7.64 µm. That number is the calculated mesh gap, not a lost-motion rating. Lost motion stays a measurement. If the arc moves by more than that gap, the drawn clearance is gone and the teeth are finish-cut after aging. The same arc at the pitch radius is 1.46 arcmin at the output. A uniform radial growth of 97.34 µm would use up the same gap.

Electropolish or a light hone has to take the EDM recast off before the fatigue run. A recast layer left in the root makes the 280 MPa allowable meaningless.

The circular spline is the internal tooth. It is 18Ni-250 as well, and it is aged in the same furnace load as the flexspline. A ring that does not shrink with the flexspline closes the mesh gap. The wave generator on the drawing is the bore ellipse. A purchased thin-section bearing sits between a smaller cam and that bore. If that bearing is the thing we cannot get, SW-R0-006 is the fallback: two eccentric disks and ordinary bearings, eccentricity equal to w.

The first smart function on this hardware is thermal derating: the drive reports the torque it will allow right now, lowers that number as temperature rises, and logs the reason. Dual-encoder torque, using the diaphragm twist, needs a 20-bit encoder to get 50 counts at 15 N·m with the tube as drawn. That encoder is SW-R1. The bench torque sensor remains the ground truth that calibrates both.

## Planetary roller screw PRS-R0

| Quantity | Value | Status |
| --- | --- | --- |
| Screw pitch diameter | 16.000 mm | |
| Roller pitch diameter | 4.000 mm | screw diameter / starts, so the helices match |
| Nut pitch diameter | 24.000 mm | |
| Starts | 4 | |
| Axial pitch | 1.250 mm | |
| Lead | 5.000 mm | advance per screw turn |
| Rollers | 12 | largest count with 20% diameter gap |
| Threads in mesh per roller | 17 | |
| Engagement | 21.250 mm | |
| Crown radius | 12.000 mm | on the roller flank |
| Helix angle | 5.68° | |
| Peak pressure, 5 kN, even rollers | 1414 MPa | screening limit 2000 |
| Peak pressure, 15 kN | 2054 MPa | screening limit 3500 |
| Contact major semi-axis at 15 kN | 249.92 µm | usable flank 0.619 mm |
| Nearest limit | flank patch | still inside the allowable |
| Assumed efficiency at 5 kN | 0.81 | μ = 0.008, both flanks |
| Heat at 5 kN, 50 mm/s | 57 W | |
| Ideal screw torque at 5 kN | 3.98 N·m | |
| Screw speed at 50 mm/s | 600 rpm | critical speed 180213 rpm |
| Buckling safety at 15 kN, 100 mm, pinned | 32.1 | gate was 3 |
| Per-thread pitch error limit | 0.68 µm | past this, 5 kN pressure or load ratio leaves the gate |
| Cumulative lead mismatch over the mesh | 11.58 µm | |
| Roller-to-roller axial match | 1.08 µm | about half the elastic approach |
| Elastic approach at the mean contact | 1.98 µm | the scale the tolerance is compared to |
| Timing gears | roller 16 teeth, ring 96, module 0.250 mm | ratio = starts + 2 |

This is the smallest screw whose continuous pressure is at most 1500 MPa, with a gear module of at least 0.25 mm. The 12 mm screws that pass on a perfect part sit near 1800 MPa and then allow only a few micrometres of cumulative lead error. They are not the first article, because the grinder would be sized by a sliver of margin instead of by the contact.

Contact radii use the cylinder curvature about a normal tilted 45° from radial, plus the crown. Pressure is elliptical Hertz (Brewe–Hamrock), checked against the exact sphere solution in the self-check. Rollers are not assumed to share equally: the match tolerance is the axial offset at which one roller would carry 1.5 times its share. Threads along a roller are a row of one-sided springs on elastic screw and nut sections, with pitch error as an initial gap.

At the knee-lever point (1000 N, 94 mm/s at a perpendicular 15 mm arm) the same efficiency model gives about 21 W of heat. The model’s efficiency does not change with load because the friction coefficient is taken as Coulomb. A real screw gets less efficient at light load when seal and preload friction stay constant. Measure that. Do not use the 5 kN efficiency at 1 kN.

The nut helix does not match the roller helix, because the nut is larger and the lead is the same. Timing gears are what keep the rollers from walking. Prototype gears can be wire-EDM'd. A hob is a later cost question, not a new principle.

## Heat treatment and tooth finish

The bar arrives solution-annealed, about 30 HRC. We do not anneal it again. A second anneal moves the size, and that movement is anisotropic. Incoming hardness is checked before the wall is turned.

Aging is 482 °C for 3 h, then air cool. That is the NASA cycle, 900 °F. ATI publishes 480 to 510 °C for 3 to 6 h, and says temperature matters more than time. Aged hardness is about 51 HRC. Maraging is essentially carbon-free, so the age needs no protective atmosphere. The rings sit free on the age plate.

Aging shrinks 18Ni-250. NASA measured about 0.05 percent. US mill sheets for this grade give about 0.09 percent. On the 18.000 mm pitch radius that is 9.00 to 16.20 µm of radius. The mesh gap is 7.64 µm. A flexspline that shrinks while a circular spline of another steel does not will close that gap. The first-article circular spline is therefore 18Ni-250 as well, and the two rings are aged together. Both then shrink, and the pitch arc changes by only 0.71 to 1.27 µm, inside the 7.64 µm gate. The contraction of the delivered heat is measured on a coupon before the rings are cut to size.

52100 is austenitized at 830 °C for 30 min, quenched in agitated oil at 60 C, never above 150 C, and tempered at once at 180 °C for 2 h. The hardness window is 58 to 62 HRC. Air cooling does not harden 52100. The quench tank is Q0. H0 holds the austenitize and the temper. Oil at 60 °C is a conventional hot-oil quench. Martempering oils run hotter, from about 95 °C, and they are not the first tank.

One published air-furnace cycle, 899 °C for 30 min, left 75 µm of decarb on 52100. Our austenitize is cooler, so that depth is not our measurement. Grind stock starts at 150.00 µm on radius. The first hardened blank is sectioned. A neutral atmosphere is added only if the measured decarb is deeper than the grind stock.

A rough wire-EDM cut leaves a recast layer published at up to 30 µm. Skim cuts bring that toward 5 µm. The mesh gap is smaller than the rough-cut layer, so the tooth path is a rough cut plus skim cuts. The first coupon is sectioned. If recast remains, 10 µm is taken off the flank by electropolish or the finishing cell, and the section is repeated.

H0 heater power starts at 2415 W. That is twice a planning heat loss of 1208 W through 40 mm of ceramic fibre at 830 °C. The first survey gate is plus or minus 10 °C in the work zone, the AMS 2750 class 4 band. It is not a measured furnace, and it is not a certificate.

## From raw material to the robot

The first robot unit uses a bought motor. Everything that carries the screening load is made here.

**Incoming.** 18Ni-250 arrives solution-annealed. Check hardness before the wall is turned. 52100 arrives spheroidize-annealed. 4140 arrives for the cam, the carriers, and the timing gears. 6082 arrives for the housing. The thin-section bearing, the output bearings, the fasteners, the motor, and the board parts are purchased.

**Strain-wave rings.** Saw the bar. Turn the blank on T0 and leave a measured wall. Map the wall on the wall fixture. Cut the teeth on E0: a rough cut, then skim cuts. Section the EDM coupon. Age the flexspline and the circular spline together, face down on the age plate, in H0. Air cool. Remeasure the wall and the tooth spacing on C0. If the coupon section still shows recast, take 10 µm off the flank and section again. Fit the bought wave bearing, the cam, the housing, and the bought motor. Run the rotary dyno.

**Roller screw.** Turn the screw, the rollers, and the nut on T0, with grind stock on the flanks. Cut the unhardened thread on G0 with a single-point tool. Measure lead and roller match on C0. Austenitize in H0. Quench in Q0. Temper at once in H0. Section one blank. Grind the hardened flanks on G0. Measure again on C0. Wire-EDM the timing gears and the carriers on E0 and T0. Assemble with an indicator setting the nut angle. Run the linear bench.

**Board and robot.** Expose, etch, drill, place by hand, and reflow the one-layer board on P0. Mount the bought motor, the aged gearset or the ground screw, and the board. The screening loads are run on the dyno and the linear bench before the unit is called a robot actuator.

## Machine design

Each machine is sized from the error it has to close. The numbers below are planning calculations. They are not measurements of a built machine.

**T0.** One roughing pass, 1.0 mm deep at 0.10 mm/rev, on a 50 mm diameter at 400 rpm, with a planning specific cutting force of 2500 N/mm², needs 250 N and 262 W at the cut. With belt loss and a 1.25 margin the demand is 385 W. The motor fitted is 550 W. A 25 mm spindle, 40 mm overhang, deflects 1.39 µm under that roughing force. The wall is a lighter finishing pass, and the wall fixture measures it. Swing stays 80 mm and centres stay 200 mm.

**E0.** Dielectric is deionized water at 15 to 25 µS/cm. Wire tension for 0.25 mm brass is 8 to 30 N. Flush is 3 to 6 bar, and the guides sit 2 mm from each face, so the free span is 12 mm. A planning side force of 0.010 N at 30 N tension bows the wire by 1.00 µm. The pitch budget is 1.91 µm. The coupon decides whether that bow is real. Skim cuts run at the low end of the flush, because flush pressure is what bends the wire.

**H0.** Chamber 200 mm long, 120 mm wide, 80 mm high, inside 40 mm of ceramic fibre. Heaters on both side walls. One thermocouple controls. A second thermocouple surveys the far end of the hearth. The age plate sits on the hearth.

**Q0.** One screw, 12 rollers, and the nut weigh about 0.33 kg. The planning oil charge is 2.7 L. The tank holds 3.6 L. Agitation aims at 0.75 m/s past the parts. A 36 mm impeller at that planning flow runs near 1326 rpm. A heater holds the oil at 60 °C before the quench. The part goes from H0 into the oil, then back to H0 for the temper.

**G0, C0, P0, the dyno, and the linear bench** stay as already specified. G0 cuts the unhardened lead first. C0 is the acceptance instrument. P0 makes one board. The dyno and the linear bench apply the screening loads.

## Machines

### C0 comparator

Build this first. Functional layout: `design/dxf/C0_comparator.dxf`.

The scale sits on the part axis. An offset h and a slide angle ε become a lead error h·ε. At h = 50 mm, holding 0.3 µm already demands about 1 arcsecond of slide pitch. Putting the scale on the axis spends money on the scale once, instead of spending it forever on a perfect slide.

Two acceptance numbers, each one quarter of the part tolerance, ten repeats, both directions. Cumulative lead over the engagement: expanded uncertainty **2.89 µm**. Roller-to-roller match: expanded uncertainty **0.27 µm**. The match is the harder measurement. It is a comparison of short parts measured together, so it does not inherit the thermal growth of a long bar. A steel master 100 mm long moves 0.23 µm in 0.2 K, and that term belongs to any lead check over a long stroke. The room, or a master of the same material measured with the part, has to be in that budget.

C0 also measures circular pitch of the strain-wave teeth, with a rotary index instead of the long travel. Same instrument, second fixture.

Planning allowance for C0: **₹425,000**. Not a quote. The scale and the probe are purchased length references. The machine around them is ours.

### G0 thread grinder

Spec now, build after C0 has passed its master test. Layout: `design/dxf/G0_grinder.dxf`.

The table position and the workhead angle are geared electronically: table advance = lead × θ / 2π. Encoder resolution is not the hard part. A 0.001° error on a 5.000 mm lead is 0.00001 mm, far under the tolerance. Thermal drift, wheel wear, and a scale that was never checked on C0 are the hard part.

The part tolerance the grinder has to hold on a matched screw, roller, and nut:

- cumulative lead mismatch over the mesh ≤ **11.58 µm**
- roller diameter and axial match ≤ **1.08 µm** (at 45°, a radius error and an axial gap are the same size)
- crown radius 12.000 mm, and the contact patch must stay on the flank (already a constraint in the sizing)

Internal nut: bore about 22.750 mm, grinding wheel about 13.650 mm, 25 m/s surface speed, spindle about **34,979 rpm**. The spindle housing, the preload, and the mount are built here. The bearings and the wheel are the purchased elements.

Planning allowance for G0: **₹1,350,000**. That allowance assumed purchased spindles. The spindles are now built here, so the allowance is an upper planning figure, not a quote.

G0 cuts the first threads with a single-point tool, unhardened, and C0 measures that lead. The grinding wheel goes on after the lead is the lead we think it is. Hardened 52100 and a ground flank are required before the 5 kN test. Hertz pressure on a turned surface is not a life test.

### Machines built from the tolerances

No toolroom is assumed. Nine machines are built. A further process is added only when one of these misses its number.

| Machine | What it closes |
| --- | --- |
| C0 comparator | Lead uncertainty 2.89 µm, roller-match uncertainty 0.27 µm, and tooth spacing on the index plate |
| T0 lathe | Swing 80.000 mm, centres 200.000 mm. Clears the circular spline at 43.800 mm and the housing at 50.000 mm |
| E0 wire EDM | Travel 80.000 mm, wire 0.250 mm, X and Y only. Pitch uncertainty 1.91 µm, a quarter of the spacing gate |
| H0 air furnace | Chamber 200.000 mm, longer than the 145.000 mm screw blank. Age at 482 °C, austenitize 52100 at 830 °C, temper at 180 °C |
| Q0 oil quench | Agitated oil at or below 150 °C. 52100 goes from H0 into this tank, then back to H0 for the temper |
| G0 thread machine | Lead, crown, and the roller-diameter match. Internal spindle about 34,979 rpm |
| P0 board cell | One board, 42.000 mm across, one copper layer |
| Rotary dyno | 15 N·m and 40 N·m. The torque arm is a weight on a known radius |
| Linear bench | 5 kN and 15 kN |

Purchased, because they are the references or the wear elements: the C0 scale, the probe, the index encoder, the spindle bearings, the grinding wheels, the EDM wire, and the motor of the first robot unit.

Removed from the path, and why:

- **C-axis lathe.** G0 cuts the unhardened thread with a single-point tool.
- **CNC mill.** The housing is turned and drilled. The cam ellipse is wire-EDM.
- **Centerless grinder.** G0 grinds the roller diameters between centers.
- **Jig borer.** Carrier holes are drilled on T0 against the index plate.
- **Hobber.** Timing gears stay on E0 until cycle time is the limit.
- **Separate index machine.** The index plate mounts on C0.
- **Nut-phasing machine.** An indicator sets the nut angle during assembly.
- **Atmosphere furnace.** Air first. Add atmosphere only if decarb on a sectioned blank exceeds the grind stock.
- **Multilayer board and pick-and-place.** The first board is one layer, placed by hand.
- **Winding, potting, balancing.** The first robot unit uses a bought motor.
- **Thermal press, liquid jacket, calibration stand.** They do not close a tolerance on the path to a working actuator.
- **Separate cam-bore grinder.** T0 turns the cam bore.

Grind stock on the thread starts at 150.00 µm on radius. One hardened blank is sectioned. An atmosphere goes on H0 only if the decarb is deeper than that stock.

The cost table still prices wire EDM as a purchased hour. That allowance is the old toolroom price. It is not the cost of E0.

### Tooth process

Wire EDM on E0 is the tooth process. Module 0.450 mm is in reach of a 0.250 mm wire if the root fillet is left at about 0.15 mm. A hobber or a tooth grinder is built only if the EDM coupons miss spacing, or the recast survives finishing, or the cycle time dominates the unit cost at 100 pieces.

## Cost per accepted unit

Planning allowances. The grinder allowance is not loaded onto the first ten screws.

| Volume | Strain-wave gearset, ₹ | Roller screw, ₹, grinder excluded | Roller screw, ₹, grinder included |
| --- | --- | --- | --- |
| 10 | 45,087 | 40,574 | 175,574 |
| 100 | 30,058 | 23,185 | 36,685 |
| 1000 | 25,048 | 19,094 | 20,444 |

At 1000 screws the larger of process and grinder amortization is: **yielded grind and material**. Yield is the first cost to attack on the strain-wave part, because a scrapped flexspline throws away the EDM time and the maraging. The attack is the aging-distortion coupon, not a redesign of the ratio. On the roller screw, once the grinder exists, the cost to attack is grind cycle time and the scrap of a roller that misses the match tolerance, since one bad roller scraps the set.

These figures omit the motor, the drive, and the test labor of a full actuator. They are the make-here transmission parts only.

## What is still assumed

- Forward efficiency of the strain-wave gear, anchored at 0.85 at 30:1 down to 0.55 at 160:1.
- Rolling coefficient 0.008 on the roller screw.
- Fatigue allowables 280 MPa reversed and 400 MPa at the tooth, for maraging with an EDM finish. No coupon of ours sits behind those numbers yet.
- Hertz screening limits 2000 MPa continuous and 3500 MPa peak.
- One mesh zone carries 60% of the torque. A third of the teeth are in that zone. The peak tooth carries twice the zone average.
- Rotor inertias used only in the numerical example.
- Every rupee figure.

Measured next, in order: C0 repeatability on a master, tooth spacing and wall thickness of three rings, lead and roller match of one screw set, then torque, heat, and lost motion on the rotary bench.

## Files

- `design/dxf/` coupon and machine layouts, including the wire path, the age plate, T0, E0, H0, Q0, and P0
- `design/bom_sw_r0.csv`, `design/bom_prs_r0.csv`, `design/bom_machines.csv`, `design/machine_set.csv`
- `design/requirements.csv`
- `design/cost_rollup.csv`
- `design/sw_sweep.csv`, `design/prs_sweep.csv` the designs that passed, lightest first
- `design_model/` the calculations. Change a limit there and rerun; do not edit this record by hand.
- `CAD/FreeCAD/` the editable solids and drawings. Open a file in FreeCAD 1.0, change `00 | Parameters`, and the bodies and the first sheet recompute.
- `CAD/STEP/` the solids exported from those models. Edit the FCStd, then export again.

## Next actions

The models for these steps are in the package. What is left is the measurement.

1. Build C0, T0, E0, H0, and Q0. Buy the C0 scale, the probe, and the index encoder. Repeat a master ten times, both directions.
2. Check incoming hardness of the maraging bar. Turn three rings on T0, on the wall fixture, and read the wall before any tooth is cut. A ring thicker than the stress wall fails the ovalization screen.
3. Wire-EDM the flexspline tooth and the circular-spline space from the wire-path DXF, with skim cuts. Section the coupon. Assemble the tooth, the space, and the turned ellipse, and measure ratio, lost motion, and temperature at 15 N·m.
4. Measure the aging contraction on a coupon from the delivered heat. Age the flexspline and the circular spline together, face down on the age plate. Remeasure the wall and the tooth spacing.
5. Turn the unhardened PRS-R0 set. Measure its lead on C0. Then austenitize, quench in Q0, temper, section one blank, and grind. The grinder carries the lead, the cumulative mismatch, and the roller match as the acceptance to confirm before the spindle is bought.
6. Build P0, the rotary dyno, and the linear bench. Run the screening loads before the unit is treated as a robot actuator.
