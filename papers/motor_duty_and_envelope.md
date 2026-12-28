# Motor duty for SW-R0 and PRS-R0

Punya Jain  
Design record date: 27 December 2026  
Status: calculated duty and a planning envelope. No motor has been measured.

## Abstract

The first robot unit uses a bought motor. The strain-wave motor must deliver 0.46 N·m at 2400 rpm continuously and 1.23 N·m for 1 s. The roller-screw motor must deliver 4.88 N·m at 600 rpm continuously and 14.65 N·m for 1 s. Those torques use the assumed transmission efficiencies. They are not measurements, and no catalog motor is adopted here.

A later motor made in this program is rare-earth-free. The planning envelope is an induction rotor at 8 kPa air-gap shear, with stack equal to the rotor diameter. That shear is an assumption. The SW-R0 envelope is a 33.22 mm rotor in a 59.79 mm housing. The PRS-R0 envelope is a 72.98 mm rotor in a 131.36 mm housing.

## Acceptance

A bought motor is accepted only after the dyno records the continuous torque, the one-second peak, the speed, and the delivered housing. The blank rows are in `design/travelers/MOTOR.csv`.

## Files

The editable envelopes are `CAD/FreeCAD/33_SW_motor_envelope.FCStd` and `CAD/FreeCAD/34_PRS_motor_envelope.FCStd`. The first-article layouts are `CAD/FreeCAD/35_SW_R0_first_article.FCStd` and `CAD/FreeCAD/36_PRS_R0_first_article.FCStd`. The D0 board model is `CAD/FreeCAD/32_D0_board.FCStd`.
