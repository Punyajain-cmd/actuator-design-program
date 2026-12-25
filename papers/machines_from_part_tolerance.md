# Machines built backward from part tolerance

Punya Jain  
Design record date: 25 December 2026  
Status: machine designs and planning calculations. No machine in this set has a measured capability study.

## Abstract

The strain-wave coupon and the roller-screw coupon fail by pitch error long before they fail by motor size. Each critical dimension is taken in this order: the error that moves load or life, then the tolerance, then the measurement uncertainty, then the machine. The comparator is built before the grinder. A local process is kept if it can hit the tolerance. A custom machine is built only for the error that process cannot close.

## First build order

1. C0, a lead and pitch comparator. The scale continues on the part axis past the tailstock.
2. SW-R0, the ring strain-wave coupon.
3. PRS-R0, the roller-screw coupon.

The 6:1 planetary baseline remains a comparison for backdrive and reflected inertia. Later 6:1 fixture studies are separate, and they remain on engineering hold.

## Machine set

| Machine | Role | Planning note |
| --- | --- | --- |
| C0 | Lead and pitch comparator | Scale on the part axis. Abbe offset defaults to zero. |
| T0 | Blank lathe | Swing 80 mm, centres 200 mm, no C axis. Fitted motor 550 W. |
| E0 | Wire EDM | X and Y only, 0.25 mm wire. Pitch uncertainty 1.91 µm. |
| H0 | Air furnace | Chamber 200 mm. Age at 482 °C, then 52100 austenitize and temper. Heater start about 2415 W. |
| Q0 | Oil quench | Oil held at 60 °C. Required because air cooling does not harden 52100. |
| G0 | Thread grinder | Single-point tool first. Wheel after lead is measured. |
| P0 | One-layer board cell | 42 mm board. |
| Rotary dyno | Screening torque and temperature | Bench torque sensor is ground truth. |
| Linear bench | Screening force and stroke | Same screening class as PRS-R0. |

Removed from the first set: C-axis lathe, CNC mill, centerless grinder, jig borer, hobber, separate index machine, nut-phasing machine, atmosphere furnace, multilayer board line, winding and potting line, thermal press, liquid jacket, and a separate cam-bore grinder. The first robot unit uses a bought motor.

Purchased references: C0 scale, probe, index encoder, spindle bearings, grinding wheels, EDM wire, and the motor of the first robot unit.

## Process limits that set the machines

18Ni-250 is aged at 482 °C for 3 h. It is not re-annealed. The flexspline and the circular spline are aged together, face down, free of the mandrel.

52100 is austenitized at 830 °C, quenched in Q0, and tempered at 180 °C. The first hardened blank is sectioned.

Wire EDM of the strain-wave teeth uses a rough cut and skim cuts. Guides sit 2 mm from each face. The planning wire bow is 1.00 µm, inside the 1.91 µm pitch budget. The coupon decides whether the bow is real.

T0 roughing on a 50 mm blank is planned at 250 N and 262 W at the cut. A 25 mm spindle with 40 mm overhang deflects 1.39 µm under that force. The flexspline wall is a lighter finishing pass, measured on the wall fixture.

H0 uniformity gate for the first survey is ±10 °C. That is a planning gate, not a measured furnace.

## Money

Rupee figures in the design record are planning allowances. They are not quotes.

## Measurements still owed

Repeat a length master on C0, both directions. Check incoming maraging hardness. Turn three rings and read the wall. Wire-EDM the tooth coupon, section it, and measure the assembled mesh. Measure aging contraction on the delivered heat. Turn an unhardened roller-screw set, measure lead, then harden, quench, temper, section, and grind. Run the screening loads on the rotary dyno and the linear bench.

Until those records exist, the machines remain designs.
