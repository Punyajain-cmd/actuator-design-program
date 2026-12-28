# Motors, drives, and heat in the actuator modules

Punya Jain  
Design record date: 28 December 2026  
Status: calculated study with assumed coefficients. No motor has been measured.

## Abstract

Four motor types are compared at the continuous duty of each module. A first-cut ferrite winding and the drive current on a 48 V bus follow. A one-node thermal model shows that neither module can shed its continuous loss from its own surface in still air. The D0 trip temperatures remain unset until the dyno measures them.

## Motor candidates

| Module | Type | Shear kPa | Rotor mm | Housing mm | Loss W |
| --- | --- | --- | --- | --- | --- |
| SW-M0 | Induction | 8 | 33.2 | 59.8 | 39 |
| SW-M0 | Ferrite PM | 10 | 30.8 | 55.5 | 20 |
| SW-M0 | Switched reluctance | 9 | 31.9 | 57.5 | 29 |
| SW-M0 | Rare-earth PM reference | 20 | 24.5 | 44.1 | 13 |
| PRS-M0 | Induction | 8 | 51.5 | 92.7 | 108 |
| PRS-M0 | Ferrite PM | 10 | 47.8 | 86.0 | 57 |
| PRS-M0 | Switched reluctance | 9 | 49.5 | 89.1 | 81 |
| PRS-M0 | Rare-earth PM reference | 20 | 37.9 | 68.3 | 36 |

## Ferrite winding

Twelve slots and eight poles, with an assumed 0.35 T air-gap flux density and 6 A/mm² in the copper.

| Module | Turns per coil | Wire mm | Phase A | Phase ohm | Copper W |
| --- | --- | --- | --- | --- | --- |
| SW-M0 | 77 | 0.78 | 2.9 | 0.943 | 23.7 |
| PRS-M0 | 42 | 1.31 | 8.1 | 0.286 | 55.9 |

## Drive duty

| Module | Input W | Peak W | Bus A | Peak A | Drive loss W |
| --- | --- | --- | --- | --- | --- |
| SW-M0 | 152 | 406 | 3.2 | 8.5 | 8 |
| PRS-M0 | 425 | 1275 | 8.9 | 26.6 | 21 |

## Thermal sensitivity

SW-M0 loses 50 W and PRS-M0 loses 154 W at the continuous point. The 50 K rise is only a point of comparison.

| Module | h W/m²K | Rise K | Time constant min | Duty share |
| --- | --- | --- | --- | --- |
| SW-M0 | 5 | 504 | 65 | 10% |
| SW-M0 | 10 | 252 | 32 | 20% |
| SW-M0 | 20 | 126 | 16 | 40% |
| SW-M0 | 40 | 63 | 8 | 79% |
| PRS-M0 | 5 | 575 | 83 | 9% |
| PRS-M0 | 10 | 288 | 41 | 17% |
| PRS-M0 | 20 | 144 | 21 | 35% |
| PRS-M0 | 40 | 72 | 10 | 70% |

Conduction into the robot structure, fins, or forced air will lower these rises. The bench run has to measure the real rise before any continuous rating is claimed.

## Files

`design_model/electromech.py`, `CAD/FreeCAD/41_SW_ferrite_motor.FCStd`, `42_PRS_ferrite_motor.FCStd`, and `43_Drive_enclosure.FCStd`.
