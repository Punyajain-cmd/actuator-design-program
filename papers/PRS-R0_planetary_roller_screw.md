# PRS-R0: a planetary roller-screw coupon for the 5 kN class

Punya Jain  
Design record date: 25 December 2026  
Status: calculated design. Lead, roller match, and contact pressure have not been measured on a screw made here.

## Abstract

A knee lever of 15 mm needs only about 1 kN continuous. A ball screw can do that. The roller screw is justified by the 5 kN class, where the contact patch, not the lever arithmetic, is the limit. PRS-R0 is a coupon: screw pitch diameter 16 mm, four starts, lead 5 mm, twelve rollers, 100 mm stroke. It is loaded in a frame. It does not wait for a robot leg.

Calculated peak pressure is 1414 MPa at 5 kN and 2054 MPa at 15 kN, against screening limits of 2000 MPa and 3500 MPa. Rollers are not assumed to share load equally. The match tolerance is the axial offset at which one roller would carry 1.5 times its share.

## Screening duty

The linear screening class is 5 kN continuous, 15 kN for 1 s, 50 mm/s, and 100 mm stroke. The knee force is a second operating point on the same screw. It is not the reason to build the grinder.

## Geometry

| Quantity | Value |
| --- | --- |
| Screw pitch diameter | 16.000 mm |
| Roller pitch diameter | 4.000 mm |
| Nut pitch diameter | 24.000 mm |
| Starts | 4 |
| Axial pitch | 1.250 mm |
| Lead | 5.000 mm |
| Rollers | 12 |
| Threads in mesh per roller | 17 |
| Engagement | 21.250 mm |
| Crown radius | 12.000 mm |
| Helix angle | 5.68° |
| Timing gears | roller 16 teeth, ring 96 teeth, module 0.250 mm |

This is the smallest screw whose continuous pressure is at most 1500 MPa, with a gear module of at least 0.25 mm. A 12 mm screw that passes on a perfect part sits near 1800 MPa and then allows only a few micrometres of cumulative lead error. It is not the first article.

The nut helix does not match the roller helix, because the nut is larger and the lead is the same. Timing gears keep the rollers from walking. Prototype gears can be wire-EDM cut.

## Contact, lead, and match

Contact uses the cylinder curvature about a normal tilted 45° from radial, plus the crown. Pressure is elliptical Hertz, checked against the sphere solution in the model self-check. Threads along a roller are a row of one-sided springs. Pitch error enters as an initial gap.

| Quantity | Value | Status |
| --- | --- | --- |
| Peak pressure at 5 kN, even rollers | 1414 MPa | calculated |
| Peak pressure at 15 kN | 2054 MPa | calculated |
| Cumulative lead mismatch over the mesh | 11.58 µm | calculated acceptance basis |
| Roller-to-roller axial match | 1.08 µm | calculated |
| C0 lead uncertainty budget | 2.89 µm | quarter of the cumulative mismatch |
| C0 roller-match uncertainty budget | 0.27 µm | quarter of the match |
| Assumed efficiency at 5 kN | 0.81 | assumption, µ = 0.008 |
| Heat at 5 kN and 50 mm/s | 57 W | from the assumed efficiency |

The comparator acceptance is a quarter of the calculated mismatch, so the instrument is tighter than the part. An unhardened turned set proves lead before any blank is hardened. Efficiency at the 1 kN knee point is not taken from the 5 kN model. Seal and preload friction have to be measured.

## Process

The screw, rollers, and nut are 52100. The planned cycle is austenitize at 830 °C for 30 min, quench in agitated oil at 60 °C and never above 150 °C, then temper immediately at 180 °C for 2 h. The hardness window is 58–62 HRC. Air cooling does not harden 52100. The quench tank is Q0.

A published air-furnace result left 75 µm of decarburization on 52100 at 899 °C for 30 min. That cycle is hotter than 830 °C, so 75 µm is not a measurement of this furnace. Grind stock starts at 150 µm on radius. The first hardened blank is sectioned. Atmosphere is added only if decarburization exceeds the grind stock.

## What would falsify the selection

- An unhardened set whose lead error already exceeds the C0 budget.
- A hardened set whose roller match exceeds 1.08 µm after grind.
- Decarburization deeper than the grind stock on the sectioned blank.
- Measured pressure, heat, or efficiency outside the screening gates at 5 kN.

None of those measurements exists yet.

## Files

The editable model is `CAD/FreeCAD/06_Linear_roller.FCStd`. The comparator is `CAD/FreeCAD/09_C0_comparator.FCStd`. The grinder is `CAD/FreeCAD/12_G0_grinder.FCStd`. STEP files are exported solids. Edit the FreeCAD parameters, then export again.
