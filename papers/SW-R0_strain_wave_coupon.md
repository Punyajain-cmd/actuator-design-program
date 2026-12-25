# SW-R0: a ring strain-wave coupon sized from stress, mesh gap, and process floor

Punya Jain  
Design record date: 25 December 2026  
Status: calculated design. No coupon of this geometry has been measured.

## Abstract

A strain-wave stage is the first rotary transmission in this program because a purchased drive of the required class was not available as a supply. SW-R0 is a ring, not a cup. The circular spline is fixed, the wave generator is the input, and the flexspline is the output. The output reverses. The selected first article is 40:1, module 0.450 mm, 80 and 82 teeth, pitch diameter 36 mm, wall 0.450 mm, and face 8 mm. The binding calculated limit is ovalization, 188 MPa against a 280 MPa screening allowable. Peak tooth bending at the 40 N·m screening torque is 195 MPa against 400 MPa. These allowables are assumptions. They are not backed by a coupon of this heat.

The tooth form is a 30° stub involute with zero profile shift. It is a first cut. It is not a commercial Harmonic Drive profile, and commercial sale still needs a freedom-to-operate review.

## Duty used for screening

The screening duty is 15 N·m at 60 rpm sustained and 40 N·m at 60 rpm for 1 s. Those figures are surrogate loads for the rotary bench. They are not a product rating. The bench axis is Y = 130 mm, Z = 140 mm.

## Geometry

| Quantity | Value |
| --- | --- |
| Ratio | 40:1, output reverses |
| Flexspline teeth | 80 |
| Circular-spline teeth | 82 |
| Module | 0.450 mm |
| Pressure angle | 30°, stub, addendum 0.8 m, dedendum 1.0 m |
| Pitch diameter | 36.000 mm |
| Wall under the root | 0.450 mm |
| Face | 8.000 mm |
| Radial deflection | 0.450 mm |
| Neutral radius | 17.325 mm |
| Flexspline bore radius | 17.10 mm |
| Circular-spline blank outer radius | 21.9 mm |

The ratio is the lightest design that passes the stress screens and the wire-EDM floor: module and wall at least 0.45 mm. A 50:1 alternative at the same floor is heavier and reflects more rotor inertia, so it is not the first article. A 0.300 mm module design is below the wire-EDM floor.

## Stress and mesh

Ovalization stress is taken as `E * 3 * t * w / (2 R^2)` for an inextensional two-lobe deflection. With E = 186 GPa, t = 0.450 mm, w = 0.450 mm, and the neutral radius, the calculated stress is 188 MPa. Every point sees two fully reversed cycles per input turn. At 2400 rpm input that is 80 cycles per second. The coupon gate is 10 million input revolutions at this deflection, then a crack check. Idling spends that life too, because the wave generator ovalizes the ring at no torque.

Tooth load is not split equally. One mesh zone is given 60% of the tangential force, and the peak tooth in that zone is twice the zone average. On that assumption the peak tooth bending at 40 N·m is 195 MPa.

The calculated minimum mesh gap is 7.64 µm. The median gap is about 0.17 mm. After aging, the spacing gate is that mesh gap. Lost motion remains a separate requirement and is unmeasured.

## Heat treatment and the mesh gap

The flexspline material is 18Ni-250, supplied solution-annealed. It is aged, not quenched. The aging cycle used here is 482 °C for 3 h, then air cool. The steel is not re-annealed.

Aging shrinks the part. Published bands used for planning are 0.05% to 0.09%. On the 18 mm pitch radius that is 9.0 µm to 16.2 µm radial. Either figure is larger than the 7.64 µm mesh gap. A flexspline that shrinks while a circular spline of another steel does not will close the gap. The first-article circular spline is therefore 18Ni-250 as well, aged with the flexspline. The pitch-arc change then falls to about 0.71 µm to 1.27 µm, inside the mesh-gap gate. The delivered heat still has to be measured on a coupon. The shrink band stays open until that measurement.

## What would falsify the selection

- A turned ring thicker than 0.669 mm fails the ovalization screen at 280 MPa.
- An aging contraction outside the planned band can close the mesh gap even when both splines are aged together.
- A rough wire-EDM recast, planned at up to about 30 µm, is larger than the mesh gap. The tooth path is a rough cut plus skim cuts. The first coupon is sectioned.
- Lost motion, ratio, and temperature at 15 N·m are measured on the assembled coupon. None of those measurements exists yet.

## Files

The editable model is `CAD/FreeCAD/02_Precision_wrist_SW40.FCStd`. Drivers are in `00 | Parameters`. `CAD/STEP/02_Precision_wrist_SW40.step` is the exported solid. The calculations are in `design_model/`. The generated record is `design/DESIGN_RECORD.md`.
