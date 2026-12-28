"""Motor candidates, drive duty, and thermal sensitivity for both modules.

Every coefficient here is a planning assumption. The results size parts and
show which measurement matters. None of them sets the D0 trip temperatures.
"""

from __future__ import annotations

import math

from design_model import motor

# Planning air-gap shear and efficiency for small machines. Assumptions.
MOTOR_TYPES = (
    ("Induction", 8.0e3, 0.75, "No magnets. Rotor cage loss heats the shaft."),
    ("Ferrite PM", 10.0e3, 0.85, "Low-cost magnets. Check demagnetization at the peak current."),
    ("Switched reluctance", 9.0e3, 0.80, "No magnets and no rotor winding. Torque ripple and noise need control."),
    ("Rare-earth PM reference", 20.0e3, 0.90, "Reference only. This is the magnet supply the program wants to avoid."),
)

BUS_V = 48.0
DRIVE_ETA = 0.95
AMBIENT_C = 25.0
# Convection coefficients for a small finned or bare housing, W/m2K.
CONVECTION = (5.0, 10.0, 20.0, 40.0)
# A comparison rise, used only to compare cases. It is not a trip temperature.
COMPARE_RISE_K = 50.0
COPPER_RHO = 1.72e-8
CURRENT_DENSITY = 6.0e6


def motor_candidates(torque_nm: float, rpm: float) -> list[dict]:
    power = motor.shaft_power_w(torque_nm, rpm)
    rows = []
    for name, shear, eta, note in MOTOR_TYPES:
        rotor = motor.rotor_diameter_m(torque_nm, shear)
        rows.append({
            "type": name,
            "shear_kpa": shear / 1e3,
            "eta_assumed": eta,
            "rotor_mm": rotor * 1e3,
            "housing_mm": rotor * motor.HOUSING_OVER_ROTOR * 1e3,
            "loss_w": power * (1.0 / eta - 1.0),
            "note": note,
        })
    return rows


def winding(torque_nm: float, rpm: float, bus_v: float = BUS_V, poles: int = 8, slots: int = 12) -> dict:
    """First-cut three-phase winding for a ferrite PM machine on the planning bus."""
    shear = 10.0e3
    rotor = motor.rotor_diameter_m(torque_nm, shear)
    stack = rotor
    b_gap = 0.35  # ferrite, assumed air-gap flux density
    pole_pairs = poles // 2
    pole_pitch = math.pi * rotor / poles
    flux_pole = 2.0 / math.pi * b_gap * pole_pitch * stack
    f_e = rpm / 60.0 * pole_pairs
    # Leave 20 percent of the bus for resistance and control headroom.
    v_phase_peak = 0.8 * bus_v / math.sqrt(3.0)
    k_w = 0.866
    turns_phase = v_phase_peak / (2.0 * math.pi * f_e * k_w * flux_pole)
    power = motor.shaft_power_w(torque_nm, rpm)
    i_phase_rms = power / 0.85 / (3.0 * v_phase_peak / math.sqrt(2.0))
    wire_area = i_phase_rms / CURRENT_DENSITY
    coils_phase = slots // 3
    turns_coil = max(1, round(turns_phase / coils_phase))
    mean_turn = 2.0 * stack + 2.0 * (math.pi * rotor / slots) * 1.5
    length_phase = turns_coil * coils_phase * mean_turn
    r_phase = COPPER_RHO * length_phase / wire_area
    copper_loss = 3.0 * i_phase_rms**2 * r_phase
    return {
        "poles": poles,
        "slots": slots,
        "rotor_m": rotor,
        "b_gap_t": b_gap,
        "f_e_hz": f_e,
        "turns_coil": turns_coil,
        "i_phase_rms_a": i_phase_rms,
        "wire_d_m": math.sqrt(4.0 * wire_area / math.pi),
        "r_phase_ohm": r_phase,
        "copper_loss_w": copper_loss,
        "kt_nm_per_a": torque_nm / i_phase_rms,
        "copper_mass_kg": 3.0 * length_phase * wire_area * 8960.0,
    }


def drive(torque_cont: float, torque_peak: float, rpm: float, motor_eta: float = 0.80) -> dict:
    p_cont = motor.shaft_power_w(torque_cont, rpm)
    p_peak = motor.shaft_power_w(torque_peak, rpm)
    in_cont = p_cont / motor_eta / DRIVE_ETA
    in_peak = p_peak / motor_eta / DRIVE_ETA
    i_cont = in_cont / BUS_V
    i_peak = in_peak / BUS_V
    # Bus capacitance that holds a 2 V ripple over one 20 kHz PWM period.
    f_pwm = 20e3
    c_bus = i_peak / (f_pwm * 2.0)
    return {
        "bus_v": BUS_V,
        "motor_eta": motor_eta,
        "shaft_cont_w": p_cont,
        "shaft_peak_w": p_peak,
        "input_cont_w": in_cont,
        "input_peak_w": in_peak,
        "bus_cont_a": i_cont,
        "bus_peak_a": i_peak,
        "drive_loss_w": in_cont * (1.0 - DRIVE_ETA),
        "c_bus_f": c_bus,
        "pwm_hz": f_pwm,
        "switch_rating_v": 80.0,
        "switch_rating_a": 1.5 * i_peak,
    }


def thermal(heat_w: float, surface_m2: float, mass_kg: float, cp: float = 500.0) -> list[dict]:
    """One-node housing. Steady rise, time constant, and the duty share that holds the comparison rise."""
    rows = []
    for h in CONVECTION:
        g = h * surface_m2
        rise = heat_w / g
        tau = mass_kg * cp / g
        share = min(1.0, COMPARE_RISE_K / rise) if rise > 0 else 1.0
        # Time from ambient to the comparison rise at full continuous heat.
        if rise > COMPARE_RISE_K:
            t_reach = -tau * math.log(1.0 - COMPARE_RISE_K / rise)
        else:
            t_reach = math.inf
        rows.append({
            "h_w_m2k": h,
            "conductance_w_k": g,
            "rise_k": rise,
            "tau_s": tau,
            "duty_share": share,
            "time_to_compare_s": t_reach,
        })
    return rows


def fins_for(heat_w: float, surface_m2: float, h: float = 10.0) -> float:
    """Extra surface needed to hold the comparison rise at full continuous heat."""
    need = heat_w / (h * COMPARE_RISE_K)
    return max(0.0, need - surface_m2)


def self_check() -> None:
    rows = thermal(50.0, 0.1, 1.0)
    assert abs(rows[1]["rise_k"] - 50.0) < 1e-9
    assert rows[0]["duty_share"] < 1.0
    w = winding(0.46, 2400.0)
    assert w["turns_coil"] > 0 and w["r_phase_ohm"] > 0
    d = drive(0.46, 1.23, 2400.0)
    assert d["bus_peak_a"] > d["bus_cont_a"] > 0
