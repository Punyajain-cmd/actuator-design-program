"""Host-side check of a D0 report line.

A line is D0 <reason> <torque>. Until the dyno writes trip temperatures,
the only accepted report is zero torque with reason UNMEASURED or SENSOR.
"""

from __future__ import annotations

import re


def parse(line: str) -> tuple[str, float]:
    parts = line.strip().split()
    if len(parts) != 3 or parts[0] != "D0":
        raise ValueError(line)
    return parts[1], float(parts[2])


def accept_unmeasured(line: str) -> None:
    reason, torque = parse(line)
    if reason not in {"UNMEASURED", "SENSOR"}:
        raise ValueError(reason)
    if torque != 0.0 or re.fullmatch(r"0+(?:\.0+)?", line.split()[2]) is None:
        raise ValueError(torque)


if __name__ == "__main__":
    accept_unmeasured("D0 UNMEASURED 0.0")
    accept_unmeasured("D0 SENSOR 0.0")
    print("report checks passed")
