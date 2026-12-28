# Actuator size families and robot integration

Punya Jain  
Design record date: 28 December 2026  
Status: calculated candidates. They wait on measurements of SW-R0 and PRS-R0.

## Abstract

The SW-R0 and PRS-R0 sizing models are rerun across a range of loads. The resulting candidates share every assumption of the first articles. Two integration cases, a two-joint arm and a knee linkage, show how the modules would be used.

## Rotary candidates

| N·m | Ratio | Module | Wall | Face | Pitch Ø | Mass g | Motor N·m |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 5.0 | 40:1 | 0.45 | 0.45 | 8.0 | 36.0 | 30.2 | 0.154 |
| 10.0 | 40:1 | 0.45 | 0.45 | 8.0 | 36.0 | 30.2 | 0.307 |
| 15.0 | 40:1 | 0.45 | 0.45 | 8.0 | 36.0 | 30.2 | 0.461 |
| 20.0 | 40:1 | 0.45 | 0.45 | 8.0 | 36.0 | 30.2 | 0.614 |
| 30.0 | 40:1 | 0.45 | 0.45 | 8.0 | 36.0 | 30.2 | 0.921 |
| 45.0 | 40:1 | 0.5 | 0.5 | 10.0 | 40.0 | 43.2 | 1.382 |

The model checks ovalization, tooth bending, and shear. Tooth contact is not checked, so the larger candidates need that check before they are built.

## Linear candidates

| kN | Screw Ø | Lead | Rollers | MPa | Lead limit µm | Match µm |
| --- | --- | --- | --- | --- | --- | --- |
| 1.0 | 12.0 | 4.0 | 12 | 945 | 4.38 | 0.4 |
| 2.5 | 12.0 | 4.0 | 12 | 1429 | 8.14 | 0.8 |
| 5.0 | 16.0 | 5.0 | 12 | 1414 | 11.58 | 1.08 |
| 10.0 | 25.0 | 8.0 | 12 | 1301 | 15.98 | 1.46 |
| 20.0 | 32.0 | 8.0 | 12 | 1369 | 19.8 | 1.88 |

## Two-joint arm

With 300 mm links and a 1 kg payload held horizontally, the shoulder carries 10.3 N·m and the elbow 3.5 N·m. The shoulder reaches 15 N·m at 1.80 kg of payload.

## Knee linkage

A 40 mm lever over 90 degrees needs 56 mm of stroke. The joint load is 60 N·m continuous and 160 N·m peak.

| Lever mm | Stroke mm | Force N | Peak N | Speed mm/s |
| --- | --- | --- | --- | --- |
| 15 | 21.2 | 5902 | 15738 | 30.0 |
| 20 | 28.2 | 4489 | 11971 | 40.0 |
| 25 | 35.3 | 3642 | 9712 | 50.0 |
| 30 | 42.3 | 3078 | 8207 | 60.0 |
| 40 | 56.2 | 2373 | 6329 | 80.0 |
| 50 | 70.0 | 1952 | 5205 | 100.0 |
| 60 | 83.6 | 1672 | 4457 | 120.0 |

## Files

`design_model/family.py`, `design_model/robot.py`, and `CAD/FreeCAD/44_Two_joint_arm.FCStd` through `47_PRS_family.FCStd`.
