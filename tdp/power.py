# SPDX-License-Identifier: GPL-2.0-only
"""Read and write the three RyzenAdj package power limits in milliwatts."""
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
import subprocess


class PowerError(RuntimeError):
    pass


@dataclass(frozen=True)
class Limits:
    sustained: int
    fast: int
    slow: int

    def values(self):
        return (self.sustained, self.fast, self.slow)


class RyzenAdj:
    def __init__(self, binary, prefix=()):
        self.command = (*prefix, str(binary))

    def run(self, *arguments):
        try:
            result = subprocess.run(
                (*self.command, *arguments), capture_output=True, text=True, timeout=12
            )
        except (OSError, subprocess.TimeoutExpired) as error:
            raise PowerError(str(error)) from error
        output = result.stdout + result.stderr
        if result.returncode:
            raise PowerError(output.strip() or f"RyzenAdj exited with {result.returncode}")
        return output

    def read(self):
        output = self.run("--info")
        power = {}
        for line in output.splitlines():
            fields = line.split("|")
            if len(fields) >= 4:
                power[fields[1].strip()] = fields[2].strip()
        try:
            values = tuple(
                int(Decimal(power[name]) * 1000)
                for name in ("STAPM LIMIT", "PPT LIMIT FAST", "PPT LIMIT SLOW")
            )
        except (KeyError, InvalidOperation, OverflowError, ValueError) as error:
            raise PowerError(output.strip() or "RyzenAdj returned no readable limit table") from error
        if not all(1000 <= value <= 100_000 for value in values):
            raise PowerError(f"Power limits are outside the expected telemetry range: {values}")
        return Limits(*values)

    def write(self, limits):
        self.run(
            f"--stapm-limit={limits.sustained}",
            f"--fast-limit={limits.fast}",
            f"--slow-limit={limits.slow}",
        )
