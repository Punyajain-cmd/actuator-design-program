# SW-M0 and PRS-M0 actuator modules

Punya Jain  
Design record date: 28 December 2026  
Status: calculated module design. No module has been built or measured.

## Abstract

SW-M0 and PRS-M0 carry the SW-R0 strain-wave gear and the PRS-R0 planetary roller screw into complete actuator modules. Each module adds a housing, bearings, shafts, a motor, and a drive. The transmissions themselves are unchanged and remain the first articles to build. SW-M0 is 59.8 mm across and 88.2 mm long. PRS-M0 has a 52.4 mm body and uses a 3:1 reduction between the motor and the screw.

## Rotary module

The circular spline sits in an aluminum housing. The output tube sleeves over the flexspline neck and runs in an output bearing. An adapter joins the housing to the motor.

| Item | Value |
| --- | --- |
| Housing outside diameter | 59.1 mm |
| Output tube | 39.10 mm outside, 35.10 mm bore |
| Output bearing envelope | 39.1 x 51.1 x 10 mm |
| Bearing load case | 200 N radial, 2.0 N·m moment |
| Input shaft shear at 40 N·m | 12 MPa |
| Output tube shear at 40 N·m | 10 MPa |
| Flange friction capacity, six M3 | 25 N·m |
| Dowel shear, three 4 mm dowels | 64 MPa |
| Planning mass | 0.78 kg |

The clamp friction of the flange screws is below the 40 N·m peak, so the dowels are sized to carry the full peak torque.

## Linear module

The screw is held by a thrust bearing pair. The nut drives a hollow output rod, and a key keeps the nut from turning.

| Item | Value |
| --- | --- |
| Body tube | 52.4 mm outside, 157 mm long |
| Output rod | 32.4 mm outside, 151 mm long |
| Rod stress at 15 kN | 54 MPa |
| Rod buckling safety | 175 |
| Journal shear at peak | 75 MPa |
| Anti-rotation key force | 659 N |
| Thrust pair static capacity | 22.5 kN |
| Thrust pair dynamic capacity | 16.5 kN for 1000 h |
| Axial stiffness | 145 N/µm |
| Planning mass | 2.65 kg |

## Reduction choice

| Reduction | Motor N·m | Peak N·m | rpm | Housing mm |
| --- | --- | --- | --- | --- |
| 1:1 | 4.88 | 14.65 | 600 | 131.4 |
| 2:1 | 2.57 | 7.71 | 1200 | 106.1 |
| 3:1 | 1.71 | 5.14 | 1800 | 92.6 |
| 4:1 | 1.29 | 3.86 | 2400 | 84.2 |

The 3:1 stage shrinks the planning motor housing from 131 mm to 93 mm and adds about 16 W of loss at an assumed stage efficiency of 0.95.

## Files

`CAD/FreeCAD/37_SW_M0_module.FCStd`, `38_SW_M0_parts.FCStd`, and `39_PRS_M0_module.FCStd`. The calculations are in `design_model/module.py`.
