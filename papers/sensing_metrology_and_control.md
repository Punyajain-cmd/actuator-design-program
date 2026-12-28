# Sensing, measurement uncertainty, and joint control

Punya Jain  
Design record date: 28 December 2026  
Status: calculated study and offline simulation. No measurement has been taken.

## Abstract

SW-R1 would estimate output torque from two encoders. This note sizes that estimate, allocates measurement uncertainty for the comparator, the wire EDM, the thread grinder, and both benches, and simulates a joint controller offline. The bench torque sensor remains the ground truth.

## Dual-encoder resolution

| Element | Output bits | N·m per count | Counts at 15 N·m |
| --- | --- | --- | --- |
| R0 diaphragm | 16 | 3.14 | 5 |
| R0 diaphragm | 18 | 0.79 | 19 |
| R0 diaphragm | 20 | 0.20 | 76 |
| R0 diaphragm | 22 | 0.05 | 306 |
| softer element | 16 | 1.26 | 12 |
| softer element | 18 | 0.31 | 48 |
| softer element | 20 | 0.08 | 191 |
| softer element | 22 | 0.02 | 764 |

The R0 diaphragm is 0.50 mm thick and 40 mm long. The softer element is 0.30 mm thick and 60 mm long. A transmission error as large as the 7.64 µm spacing gate appears as 13.9 N·m on the R0 diaphragm, so SW-R1 needs a measured transmission-error map.

## Uncertainty budgets

| Budget | Expanded k=2 | Target | Largest term |
| --- | --- | --- | --- |
| C0 lead | 0.706 um | 2.894 um | Linear scale after compensation |
| C0 roller match | 0.254 um | 0.270 um | Seat repeatability |
| E0 tooth spacing | 1.308 um | 1.911 um | Table positioning |
| G0 lead | 1.825 um | 11.577 um | Electronic gearbox following error |
| R2 torque | 0.071 N.m | 0.150 N.m | Sensor 0.1 percent of 50 N.m |
| L2 force | 30.553 N | 50.000 N | Force cell 0.1 percent of 20 kN |

## Bench analysis

`python -m bench.analyze` reads ten measurement files in `bench/data/`. It reports comparator repeatability, wall thickness, tooth spacing, lead mismatch, the best matched roller set, hardness, efficiency, temperature rise, lost motion, and torque-sensor calibration. An empty file stays OPEN.

## Offline joint control

| Case | Overshoot % | Final error mrad | Settle s | Peak spring N·m |
| --- | --- | --- | --- | --- |
| kp 30 kd 1.5 | 14.1 | -0.97 | 0.312 | 16.4 |
| kp 60 kd 2.5 | 9.3 | -0.20 | 0.221 | 32.3 |
| kp 120 kd 4.0 | 5.8 | -0.01 | 0.157 | 44.4 |
| kp 200 kd 6.0 | 2.0 | -0.00 | 0.075 | 44.4 |
| kp 60 kd 2.5 with 5 N.m load | 0.0 | 102.54 | 0.599 | 34.4 |

The stiffer gains push the spring torque above the 40 N·m command limit because the rotor inertia rings against the transmission stiffness. A run gated by the current D0 report commands zero torque. `python -m control.joint` reruns the simulation.
