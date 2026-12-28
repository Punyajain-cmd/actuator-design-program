"""Driving dimensions for a FreeCAD rebuild. Units are millimetres and degrees.

The file you edit day to day is the VarSet inside each FCStd. Change a value
here only when you want the next rebuild to start from a new default.

These defaults are the SW-R0 and PRS-R0 selections in design/DESIGN_RECORD.md.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass
class StrainWave:
    """Ring-type strain-wave gear, as manufactured (undeformed), plus the deflected mesh."""

    module_mm: float = 0.45
    z_flex: int = 80
    tooth_difference: int = 2
    pressure_angle_deg: float = 30.0
    addendum_coef: float = 0.80
    dedendum_coef: float = 1.00
    wall_mm: float = 0.45
    face_mm: float = 8.0
    # Root fillet. The generator clamps this so it cannot swallow the root land.
    root_fillet_mm: float = 0.08
    flank_points: int = 10

    # None: pilot the diaphragm into the flexspline bore. Set a number to override.
    diaphragm_mean_radius_mm: float | None = None
    diaphragm_wall_mm: float = 0.50
    diaphragm_length_mm: float = 40.0
    diaphragm_flange_mm: float = 1.5
    diaphragm_bolt_count: int = 6
    diaphragm_bolt_dia_mm: float = 2.0

    # Round bearing as purchased. The cam is the ellipse that ovalizes it by w.
    bearing_section_mm: float = 2.0
    bearing_width_mm: float = 6.0

    cam_length_mm: float = 7.0
    shaft_diameter_mm: float = 8.0
    shaft_length_mm: float = 36.0
    shaft_shoulder_diameter_mm: float = 12.0
    shaft_shoulder_length_mm: float = 3.0

    # Circular-spline rim outside the tooth root, then a bolt flange.
    spline_rim_mm: float = 3.0
    flange_extra_mm: float = 8.0
    flange_thickness_mm: float = 4.0
    bolt_count: int = 6
    bolt_dia_mm: float = 5.0
    bolt_head_dia_mm: float = 8.5
    bolt_head_height_mm: float = 5.0
    bolt_length_mm: float = 12.0

    housing_wall_mm: float = 4.0
    housing_length_mm: float = 28.0
    adapter_thickness_mm: float = 8.0
    explode_gap_mm: float = 18.0

    # Dual-disk wave generator, alternate to the elliptical cam.
    disk_thickness_mm: float = 3.0
    disk_count: int = 2

    @property
    def z_circ(self) -> int:
        return self.z_flex + self.tooth_difference

    @property
    def ratio(self) -> float:
        return self.z_flex / self.tooth_difference

    @property
    def radial_deflection_mm(self) -> float:
        """Pitch-line radial deflection. Equals the module when two teeth differ."""
        return self.module_mm * self.tooth_difference / 2.0

    def pitch_radius(self, teeth: int) -> float:
        return self.module_mm * teeth / 2.0

    @property
    def flex_pitch_radius(self) -> float:
        return self.pitch_radius(self.z_flex)

    @property
    def circ_pitch_radius(self) -> float:
        return self.pitch_radius(self.z_circ)

    @property
    def flex_root_radius(self) -> float:
        return self.flex_pitch_radius - self.dedendum_coef * self.module_mm

    @property
    def flex_tip_radius(self) -> float:
        return self.flex_pitch_radius + self.addendum_coef * self.module_mm

    @property
    def flex_bore_radius(self) -> float:
        return self.flex_root_radius - self.wall_mm

    @property
    def circ_tip_radius(self) -> float:
        """Innermost radius of the internal teeth (the addendum)."""
        return self.circ_pitch_radius - self.addendum_coef * self.module_mm

    @property
    def circ_root_radius(self) -> float:
        return self.circ_pitch_radius + self.dedendum_coef * self.module_mm

    @property
    def circ_outer_radius(self) -> float:
        return self.circ_root_radius + self.spline_rim_mm

    @property
    def flange_outer_radius(self) -> float:
        return self.circ_outer_radius + self.flange_extra_mm

    @property
    def bolt_pcd_radius(self) -> float:
        return (self.circ_outer_radius + self.flange_outer_radius) / 2.0

    @property
    def diaphragm_radius(self) -> float:
        if self.diaphragm_mean_radius_mm is not None:
            return self.diaphragm_mean_radius_mm
        return self.flex_bore_radius - self.diaphragm_wall_mm / 2.0

    @property
    def bearing_outer_radius(self) -> float:
        """Free (round) bearing. Its mean sits on the undeflected flexspline bore."""
        return self.flex_bore_radius

    @property
    def bearing_inner_radius(self) -> float:
        return self.bearing_outer_radius - self.bearing_section_mm

    @property
    def cam_major_radius(self) -> float:
        return self.bearing_inner_radius + self.radial_deflection_mm

    @property
    def cam_minor_radius(self) -> float:
        return self.bearing_inner_radius - self.radial_deflection_mm


@dataclass
class RollerScrew:
    """Gear-timed planetary roller screw. 90 degree thread, flanks at 45 degrees."""

    screw_pitch_diameter_mm: float = 16.0
    starts: int = 4
    pitch_mm: float = 1.25
    # How much of the sharp 45-degree height is cut off to leave a crest flat.
    truncation: float = 0.30
    # Flank radius in the axial plane. Large values are nearly straight flanks.
    crown_radius_mm: float = 12.0
    engagement_mm: float = 21.25
    stroke_mm: float = 100.0
    journal_diameter_mm: float = 10.0
    journal_length_mm: float = 12.0
    # None: thread the stroke plus the engagement, so the nut can travel.
    threaded_length_mm: float | None = None
    helix_sections_per_turn: int = 12
    turns_per_loft: int = 2

    roller_gear_teeth: int = 16
    gear_module_mm: float = 0.25
    gear_pressure_angle_deg: float = 20.0
    gear_face_mm: float = 3.0
    gear_addendum_coef: float = 1.0
    gear_dedendum_coef: float = 1.25

    nut_wall_mm: float = 4.0
    nut_flange_thickness_mm: float = 4.0
    nut_flange_extra_mm: float = 6.0
    carrier_thickness_mm: float = 3.0
    carrier_journal_clearance_mm: float = 0.05
    roller_end_journal_mm: float = 3.0
    roller_gap_fraction: float = 0.20

    @property
    def lead_mm(self) -> float:
        return self.starts * self.pitch_mm

    @property
    def roller_pitch_diameter_mm(self) -> float:
        return self.screw_pitch_diameter_mm / self.starts

    @property
    def nut_pitch_diameter_mm(self) -> float:
        return self.screw_pitch_diameter_mm + 2.0 * self.roller_pitch_diameter_mm

    @property
    def orbit_radius_mm(self) -> float:
        return (self.screw_pitch_diameter_mm + self.roller_pitch_diameter_mm) / 2.0

    @property
    def thread_half_depth_mm(self) -> float:
        """Radial distance from the pitch cylinder to the crest flat.

        A sharp 90-degree tooth has a half-depth of pitch/4. Truncation
        shortens that and leaves a flat.
        """
        return (self.pitch_mm / 4.0) * (1.0 - self.truncation)

    @property
    def screw_major_diameter_mm(self) -> float:
        return self.screw_pitch_diameter_mm + 2.0 * self.thread_half_depth_mm

    @property
    def screw_minor_diameter_mm(self) -> float:
        return self.screw_pitch_diameter_mm - 2.0 * self.thread_half_depth_mm

    @property
    def threaded_length(self) -> float:
        if self.threaded_length_mm is not None:
            return self.threaded_length_mm
        return self.stroke_mm + self.engagement_mm

    @property
    def n_rollers(self) -> int:
        d_s = self.screw_pitch_diameter_mm
        d_r = self.roller_pitch_diameter_mm
        need = d_r * (1.0 + self.roller_gap_fraction)
        have = d_s + d_r
        if need >= have:
            return 0
        return int(math.floor(math.pi / math.asin(need / have)))

    @property
    def ring_gear_teeth(self) -> int:
        return self.roller_gear_teeth * (self.starts + 2)

    @property
    def roller_gear_pitch_diameter_mm(self) -> float:
        return self.gear_module_mm * self.roller_gear_teeth

    @property
    def ring_gear_pitch_diameter_mm(self) -> float:
        return self.gear_module_mm * self.ring_gear_teeth

    @property
    def nut_outer_radius_mm(self) -> float:
        return self.nut_pitch_diameter_mm / 2.0 + self.thread_half_depth_mm + self.nut_wall_mm


@dataclass
class Machines:
    """C0 lead comparator and G0 thread grinder. Concept machines, real solids."""

    # C0. The scale continues on the part axis, past the tailstock.
    # A sideways offset or a lift off that axis is an Abbe arm: slide angle
    # times the arm becomes lead error. Both defaults are zero.
    c0_base_length_mm: float = 560.0
    c0_base_width_mm: float = 180.0
    c0_base_thickness_mm: float = 80.0
    c0_axis_height_mm: float = 140.0
    c0_travel_mm: float = 150.0
    c0_headstock_width_mm: float = 36.0
    c0_center_diameter_mm: float = 8.0
    c0_part_diameter_mm: float = 16.0
    c0_part_length_mm: float = 145.0
    c0_probe_diameter_mm: float = 8.0
    c0_scale_section_mm: float = 12.0
    c0_scale_abbe_offset_mm: float = 0.0
    c0_abbe_lift_mm: float = 0.0
    c0_carriage_length_mm: float = 40.0
    c0_carriage_station_mm: float = 70.0
    c0_part_start_mm: float = 80.0

    # G0
    g0_bed_length_mm: float = 520.0
    g0_bed_width_mm: float = 220.0
    g0_bed_thickness_mm: float = 70.0
    g0_table_travel_mm: float = 180.0
    g0_center_height_mm: float = 110.0
    g0_wheel_diameter_mm: float = 56.0
    g0_wheel_width_mm: float = 8.0
    g0_wheel_spindle_diameter_mm: float = 20.0
    g0_part_diameter_mm: float = 16.0
    g0_part_length_mm: float = 145.0
    # Frozen from PRS-R0. Confirm on C0 with an unhardened set before the spindle is bought.
    g0_lead_mm: float = 5.0
    g0_axial_pitch_mm: float = 1.25
    g0_starts: int = 4
    g0_lead_mismatch_mm: float = 0.01158
    g0_roller_match_mm: float = 0.00108


@dataclass
class Modules:
    """SW-M0 and PRS-M0 module geometry. Matches design_model/module.py."""

    housing_wall_mm: float = 4.0
    adapter_mm: float = 6.0
    output_tube_length_mm: float = 16.0
    output_tube_wall_mm: float = 2.0
    output_bearing_section_mm: float = 6.0
    output_bearing_width_mm: float = 10.0
    output_flange_mm: float = 5.0
    sw_motor_diameter_mm: float = 59.79
    sw_motor_length_mm: float = 53.22

    tube_wall_mm: float = 3.0
    rod_wall_mm: float = 3.0
    thrust_width_mm: float = 20.0
    thrust_od_mm: float = 42.0
    end_cap_mm: float = 8.0
    key_width_mm: float = 6.0
    key_length_mm: float = 16.0
    reduction_length_mm: float = 20.0
    prs_motor_diameter_mm: float = 92.65
    prs_motor_length_mm: float = 71.47

    arm_link_mm: float = 300.0
    knee_lever_mm: float = 40.0
    knee_anchor_mm: float = 250.0


@dataclass
class Model:
    sw: StrainWave = field(default_factory=StrainWave)
    prs: RollerScrew = field(default_factory=RollerScrew)
    machines: Machines = field(default_factory=Machines)
    modules: Modules = field(default_factory=Modules)


# The model the build uses. Edit the defaults above, or replace this instance.
model = Model()
