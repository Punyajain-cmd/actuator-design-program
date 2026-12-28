# Actuator design program

First-principles design of rotary and linear actuators and the machines that make and inspect them.

SW-R0 is a 40:1 ring strain-wave gear and PRS-R0 is a 16 mm planetary roller screw. SW-M0 and PRS-M0 package those transmissions as complete actuator modules. This repository holds the calculated design, 50 editable CAD models, bench analysis and control simulation code, and ten papers. No coupon, motor, or module has been measured.

The first transmissions to build are SW-R0 and PRS-R0. The 6:1 planetary studies are a separate comparison, and the later fixture revisions remain on engineering hold.

## Contents

| Folder | What it holds |
| --- | --- |
| `design_model/` | Sizing, module, motor, drive, thermal, family, sensing, uncertainty, robot, and production models |
| `design/` | Design record, requirements, BOMs, costs, drawings, and the module tables in `design/expansion/` |
| `CAD/` | Editable FreeCAD models and their STEP exports |
| `board/` | D0 thermal-derate board and firmware |
| `bench/` | Measurement analysis for the comparator and benches |
| `control/` | Offline joint and axis simulation |
| `papers/` | Design papers in Markdown and PDF |
| `site/` | Source of the interactive project page |

## Run

```
python -m design_model.run
python -m bench.analyze
python -m control.joint
```

## Papers

- [SW-R0 strain-wave coupon](papers/SW-R0_strain_wave_coupon.md) · [PDF](papers/SW-R0_strain_wave_coupon.pdf)
- [PRS-R0 planetary roller screw](papers/PRS-R0_planetary_roller_screw.md) · [PDF](papers/PRS-R0_planetary_roller_screw.pdf)
- [Machines from part tolerance](papers/machines_from_part_tolerance.md) · [PDF](papers/machines_from_part_tolerance.pdf)
- [D0 thermal-derate board](papers/D0_thermal_derate_board.md) · [PDF](papers/D0_thermal_derate_board.pdf)
- [Motor duty and envelope](papers/motor_duty_and_envelope.md) · [PDF](papers/motor_duty_and_envelope.pdf)
- [SW-M0 and PRS-M0 actuator modules](papers/actuator_modules.md) · [PDF](papers/actuator_modules.pdf)
- [Motors, drives, and heat](papers/motors_drives_and_heat.md) · [PDF](papers/motors_drives_and_heat.pdf)
- [Sensing, uncertainty, and control](papers/sensing_metrology_and_control.md) · [PDF](papers/sensing_metrology_and_control.pdf)
- [Size families and robot integration](papers/families_and_robot_integration.md) · [PDF](papers/families_and_robot_integration.pdf)
- [Production and cost](papers/module_production_and_cost.md) · [PDF](papers/module_production_and_cost.pdf)

## Open the CAD

Open a file in `CAD/FreeCAD` with FreeCAD 1.0. The drivers are in `00 | Parameters`. A STEP file in `CAD/STEP` is the exported solid. Edit the FreeCAD file, then export again.

## Status

Calculated screening values are in `design/DESIGN_RECORD.md`. Money figures are planning allowances, not quotes. The measurements still owed are listed in `HOW_TO_OPEN.txt`.

The complete file archive, including the later fixture studies, is at [Hugging Face](https://huggingface.co/datasets/punyajain/actuator-design-program). The project page is [punyajain-cmd.github.io/actuator-design-program](https://punyajain-cmd.github.io/actuator-design-program/). The portfolio page is [punyajain.vercel.app/actuator-design](https://punyajain.vercel.app/actuator-design/).
