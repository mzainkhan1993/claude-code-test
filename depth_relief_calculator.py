"""
Depth Relief Calculator
-----------------------
Calculates hydrostatic pressure and diving-related metrics at a given depth.

Supports:
  - Absolute and gauge pressure in multiple units (atm, bar, psi, kPa)
  - Freshwater and saltwater environments
  - Partial pressures of O2 and N2 for air and nitrox mixes
  - No-decompression limit (NDL) estimates via the simplified Bühlmann table
  - Equivalent Air Depth (EAD) for nitrox dives

Usage:
  python depth_relief_calculator.py                  # interactive mode
  python depth_relief_calculator.py 30               # 30 m, saltwater, air
  python depth_relief_calculator.py 30 --fresh       # freshwater
  python depth_relief_calculator.py 30 --o2 32       # 32 % nitrox (EAN32)
"""

import argparse
import math

# ---------------------------------------------------------------------------
# Physical constants
# ---------------------------------------------------------------------------
GRAVITY = 9.80665          # m/s²
DENSITY_SALT = 1025.0      # kg/m³  (ocean water)
DENSITY_FRESH = 1000.0     # kg/m³  (pure water)
ATM_PASCALS = 101325.0     # Pa  (1 atmosphere at sea level)

# Fraction of O2 and N2 in normal air
AIR_FO2 = 0.2095
AIR_FN2 = 0.7809           # N2 + Ar treated as N2 for simplicity

# Maximum partial pressures (conservative recreational limits)
PPO2_MAX = 1.4             # bar  (working limit)
PPO2_MAX_DECO = 1.6        # bar  (short-term deco limit)

# ---------------------------------------------------------------------------
# Simplified no-decompression limits (NDL) in minutes
# Source: PADI/NAUI recreational dive tables (air, no prior dives)
# ---------------------------------------------------------------------------
NDL_TABLE = [
    (10, 219),
    (12, 147),
    (14, 98),
    (16, 72),
    (18, 56),
    (20, 45),
    (22, 37),
    (25, 29),
    (30, 20),
    (35, 14),
    (40, 9),
    (50, 6),
    (60, 5),
]


def ndl_for_depth(depth_m: float) -> int | None:
    """
    Return the recreational NDL (minutes) for a given depth in metres.
    Uses the conservative recreational table for a single no-prior-dive.
    Returns None if depth is shallower than the shallowest table entry.
    """
    for table_depth, minutes in NDL_TABLE:
        if depth_m <= table_depth:
            return minutes
    # Deeper than 60 m — beyond recreational limits
    return None


# ---------------------------------------------------------------------------
# Core pressure calculations
# ---------------------------------------------------------------------------

def absolute_pressure_bar(depth_m: float, saltwater: bool = True) -> float:
    """Return absolute pressure in bar at a given depth."""
    density = DENSITY_SALT if saltwater else DENSITY_FRESH
    gauge_pa = density * GRAVITY * depth_m
    abs_pa = ATM_PASCALS + gauge_pa
    return abs_pa / 1e5


def gauge_pressure_bar(depth_m: float, saltwater: bool = True) -> float:
    """Return gauge (relative) pressure in bar (excludes surface atmosphere)."""
    density = DENSITY_SALT if saltwater else DENSITY_FRESH
    return (density * GRAVITY * depth_m) / 1e5


# Unit conversions from bar
def bar_to_atm(bar: float) -> float:
    return bar / 1.01325

def bar_to_psi(bar: float) -> float:
    return bar * 14.5038

def bar_to_kpa(bar: float) -> float:
    return bar * 100.0


# ---------------------------------------------------------------------------
# Gas partial pressures
# ---------------------------------------------------------------------------

def partial_pressures(abs_pressure_bar: float, fO2: float):
    """
    Return (ppO2, ppN2) in bar for a given gas mix fraction of O2.
    N2 fraction is computed as (1 - fO2) assuming a simple O2/N2 mix.
    """
    fN2 = 1.0 - fO2
    ppO2 = abs_pressure_bar * fO2
    ppN2 = abs_pressure_bar * fN2
    return ppO2, ppN2


def max_operating_depth(fO2: float, ppo2_limit: float = PPO2_MAX,
                        saltwater: bool = True) -> float:
    """
    Return the Maximum Operating Depth (MOD) in metres for a nitrox mix.
    MOD = ((ppo2_limit / fO2) - 1) * 10  [simplified for 10 m / bar]
    Exact version uses density-based calculation.
    """
    density = DENSITY_SALT if saltwater else DENSITY_FRESH
    abs_at_mod = (ppo2_limit / fO2) * 1e5   # Pa
    gauge_pa = abs_at_mod - ATM_PASCALS
    if gauge_pa <= 0:
        return 0.0
    return gauge_pa / (density * GRAVITY)


def equivalent_air_depth(depth_m: float, fO2: float,
                         saltwater: bool = True) -> float:
    """
    Equivalent Air Depth (EAD) — the depth on air that gives the same N2
    partial pressure as the nitrox mix at the given depth.
    EAD = (fN2_mix / fN2_air) * (depth + 10) - 10   [10 m approximation]
    Exact formula uses absolute pressures.
    """
    fN2_mix = 1.0 - fO2
    abs_p = absolute_pressure_bar(depth_m, saltwater)
    ppN2_mix = abs_p * fN2_mix
    # Depth on air with the same ppN2
    # ppN2_air = abs_p_ead * AIR_FN2  =>  abs_p_ead = ppN2_mix / AIR_FN2
    abs_p_ead = ppN2_mix / AIR_FN2
    density = DENSITY_SALT if saltwater else DENSITY_FRESH
    gauge_pa_ead = (abs_p_ead * 1e5) - ATM_PASCALS
    if gauge_pa_ead <= 0:
        return 0.0
    return gauge_pa_ead / (density * GRAVITY)


# ---------------------------------------------------------------------------
# Report formatting
# ---------------------------------------------------------------------------

def o2_warning(ppO2: float) -> str:
    if ppO2 > PPO2_MAX_DECO:
        return "  *** DANGER: ppO2 exceeds 1.6 bar — CNS toxicity risk ***"
    if ppO2 > PPO2_MAX:
        return "  ** WARNING: ppO2 exceeds working limit of 1.4 bar **"
    return ""


def build_report(depth_m: float, saltwater: bool = True,
                 fO2: float = AIR_FO2) -> str:
    water = "Saltwater" if saltwater else "Freshwater"
    mix_label = "Air" if math.isclose(fO2, AIR_FO2, rel_tol=1e-3) else f"EAN{round(fO2*100)}"

    abs_p = absolute_pressure_bar(depth_m, saltwater)
    gauge_p = gauge_pressure_bar(depth_m, saltwater)
    ppO2, ppN2 = partial_pressures(abs_p, fO2)
    warning = o2_warning(ppO2)

    lines = [
        "",
        f"  Depth Relief Calculator — {depth_m:.1f} m | {water} | {mix_label}",
        "  " + "─" * 54,
        "",
        "  PRESSURE",
        f"    Absolute pressure : {abs_p:.4f} bar  |  {bar_to_atm(abs_p):.4f} atm"
        f"  |  {bar_to_psi(abs_p):.2f} psi  |  {bar_to_kpa(abs_p):.2f} kPa",
        f"    Gauge pressure    : {gauge_p:.4f} bar  |  {bar_to_atm(gauge_p):.4f} atm"
        f"  |  {bar_to_psi(gauge_p):.2f} psi  |  {bar_to_kpa(gauge_p):.2f} kPa",
        "",
        "  BREATHING GAS PARTIAL PRESSURES",
        f"    ppO2 ({fO2*100:.1f}% O2)  : {ppO2:.3f} bar",
        f"    ppN2 ({(1-fO2)*100:.1f}% N2)  : {ppN2:.3f} bar",
    ]

    if warning:
        lines.append(warning)

    # MOD
    mod = max_operating_depth(fO2, PPO2_MAX, saltwater)
    mod_deco = max_operating_depth(fO2, PPO2_MAX_DECO, saltwater)
    lines += [
        "",
        "  MAXIMUM OPERATING DEPTH",
        f"    MOD (ppO2 ≤ 1.4 bar) : {mod:.1f} m",
        f"    MOD (ppO2 ≤ 1.6 bar) : {mod_deco:.1f} m",
    ]

    # EAD (only meaningful for non-air mixes)
    if not math.isclose(fO2, AIR_FO2, rel_tol=1e-3):
        ead = equivalent_air_depth(depth_m, fO2, saltwater)
        lines += [
            "",
            "  EQUIVALENT AIR DEPTH (EAD)",
            f"    EAD : {ead:.1f} m",
            f"    (Same N2 loading as {ead:.1f} m on air)",
        ]

    # NDL — use EAD depth for nitrox, actual depth for air
    ndl_depth = equivalent_air_depth(depth_m, fO2, saltwater) if not math.isclose(fO2, AIR_FO2, rel_tol=1e-3) else depth_m
    ndl = ndl_for_depth(ndl_depth)
    lines += ["", "  NO-DECOMPRESSION LIMIT (single dive, no prior exposure)"]
    if ndl is not None:
        lines.append(f"    NDL : {ndl} min")
    else:
        lines.append("    NDL : depth exceeds recreational limits (> 40 m equivalent)")

    lines += ["", "  " + "─" * 54, ""]
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def interactive_mode():
    print("\n  === Depth Relief Calculator (interactive) ===")
    try:
        depth_input = input("  Depth (metres): ").strip()
        depth_m = float(depth_input)
        if depth_m < 0:
            raise ValueError("Depth must be non-negative.")

        water_input = input("  Water type — [s]altwater / [f]reshwater (default: s): ").strip().lower()
        saltwater = water_input != "f"

        o2_input = input("  O2 percentage (default: 20.95 for air): ").strip()
        fO2 = float(o2_input) / 100 if o2_input else AIR_FO2
        if not 0.16 <= fO2 <= 1.0:
            raise ValueError("O2 fraction must be between 16 % and 100 %.")

        print(build_report(depth_m, saltwater, fO2))
    except (ValueError, KeyboardInterrupt) as e:
        print(f"\n  Error: {e}\n")


def main():
    parser = argparse.ArgumentParser(
        description="Depth Relief Calculator — hydrostatic pressure & diving metrics"
    )
    parser.add_argument("depth", nargs="?", type=float,
                        help="Depth in metres (omit for interactive mode)")
    parser.add_argument("--fresh", action="store_true",
                        help="Use freshwater density (default: saltwater)")
    parser.add_argument("--o2", type=float, default=AIR_FO2 * 100,
                        metavar="PCT",
                        help="O2 percentage in breathing mix (default: 20.95)")
    args = parser.parse_args()

    if args.depth is None:
        interactive_mode()
        return

    if args.depth < 0:
        parser.error("Depth must be non-negative.")

    fO2 = args.o2 / 100
    if not 0.16 <= fO2 <= 1.0:
        parser.error("O2 percentage must be between 16 and 100.")

    print(build_report(args.depth, saltwater=not args.fresh, fO2=fO2))


# ---------------------------------------------------------------------------
# Quick demo when run directly
# ---------------------------------------------------------------------------

def demo():
    cases = [
        (0,   True,  AIR_FO2),    # surface
        (10,  True,  AIR_FO2),    # 10 m saltwater, air
        (18,  False, AIR_FO2),    # 18 m freshwater, air
        (30,  True,  AIR_FO2),    # 30 m saltwater, air
        (30,  True,  0.32),       # 30 m saltwater, EAN32 nitrox
        (40,  True,  0.36),       # 40 m saltwater, EAN36 (over MOD — should warn)
    ]
    for depth, salt, fo2 in cases:
        print(build_report(depth, salt, fo2))


if __name__ == "__main__":
    import sys
    if len(sys.argv) == 1:
        # No args — show demo output or enter interactive mode
        if sys.stdin.isatty():
            print("  Running demo. Pass a depth (e.g. `python depth_relief_calculator.py 30`) "
                  "or `--help` for options.\n")
        demo()
    else:
        main()
