# D0: a one-layer board that reports thermal derating

Punya Jain  
Design date: 26 December 2026  
Status: calculated board and control law. No board of this layout has been etched, and no trip temperature has been measured.

## Abstract

The first smart function on the strain-wave actuator is thermal derating. The drive reports the torque it will allow right now, lowers that number as temperature rises, and logs the reason. D0 is the board that does that report. It is 42 mm across, one copper layer, and made on P0. The screening torque it may hold is 15 N·m. That figure is a bench load, not a product rating.

Until the rotary dyno measures the temperature at which that load can be held, the board reports zero available torque and the reason UNMEASURED. A missing or shorted thermistor reports zero and the reason SENSOR. The bench torque sensor remains the ground truth.

## Why the trip cannot be frozen yet

At the screening load the strain-wave gear dissipates 22 W if the assumed forward efficiency of 0.81 is right. That efficiency is not a measurement. The bought motor adds its own heat, and that heat is unknown until the motor is on the bench.

A planning rise is heat times thermal resistance. At an assumed 4 K/W from the housing to air, 22 W alone is an 88 K rise. That resistance is an assumption used to show the scale. It is not a setpoint. The measured map from housing temperature to the torque that holds that temperature is written into the board after the dyno run.

## Board

| Item | Value |
| --- | --- |
| Diameter | 42 mm |
| Copper | One layer |
| Controller | ATtiny85 |
| Sensors | Two 10 k thermistors, gear housing and motor |
| Report | UART transmit, and a PWM torque limit |
| Copper clearance | 0.60 mm minimum on this layout |
| Jumpers | Four insulated links, because one layer cannot cross |
| Release | HOLD |

The artwork is `board/D0/D0_artwork.dxf`. Pads, tracks, and the bill are beside it. The control law is `board/derate.py` and `board/d0.c`. Both keep the trip temperatures unset.

## What would falsify the board

- A thermistor curve that was assumed rather than measured will report the wrong temperature.
- A dyno run that finds the housing still rising at 15 N·m means the screening load is above the continuous torque, and the board must report the lower measured value.
- An open thermistor that does not force the report to zero fails the sensor gate.

## Files

`board/D0/checks.json` is the copper check. `design/travelers/SW-R0.csv` holds the blank derate row. P0, the board cell, is `CAD/FreeCAD/30_P0_board.FCStd`.
