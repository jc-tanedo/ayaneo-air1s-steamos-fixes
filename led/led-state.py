#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Remember the selected Steam joystick light settings independently of the charge override."""

import json
from pathlib import Path
import os
import signal
import sys
import tempfile
from threading import Event

LED = Path("/sys/class/leds/go_s:rgb:joystick_rings")
STATE_PATH = Path(__file__).resolve().with_name("settings.json")


def read_state():
    return {
        "enabled": int((LED / "enabled").read_text()),
        "brightness": int((LED / "brightness").read_text()),
        "color": [int(channel) for channel in (LED / "multi_intensity").read_text().split()],
    }


def restore():
    try:
        state = json.loads(STATE_PATH.read_text())
        enabled = state["enabled"]
        brightness = state["brightness"]
        color = state["color"]
        if (type(enabled) is not int or enabled not in (0, 1)
            or type(brightness) is not int or not 0 <= brightness <= 255
            or not isinstance(color, list) or len(color) != 3
            or any(type(value) is not int or not 0 <= value <= 255 for value in color)):
            raise ValueError("invalid light setting")
    except FileNotFoundError:
        return
    except (KeyError, TypeError, ValueError) as error:
        print(f"Ignoring saved Air 1S light settings: {error}", file=sys.stderr)
        return
    (LED / "enabled").write_text("0\n")
    (LED / "multi_intensity").write_text(" ".join(map(str, color)) + "\n")
    (LED / "brightness").write_text(f"{brightness}\n")
    (LED / "enabled").write_text(f"{enabled}\n")


def save(state):
    fd, temporary = tempfile.mkstemp(dir=STATE_PATH.parent, prefix=".settings-")
    try:
        with os.fdopen(fd, "w") as file:
            json.dump(state, file)
            file.write("\n")
            file.flush()
            os.fsync(file.fileno())
        os.replace(temporary, STATE_PATH)
    finally:
        Path(temporary).unlink(missing_ok=True)


def monitor():
    stopped = Event()
    for signum in (signal.SIGINT, signal.SIGTERM):
        signal.signal(signum, lambda _signum, _frame: stopped.set())
    try:
        saved = json.loads(STATE_PATH.read_text())
    except (FileNotFoundError, ValueError):
        saved = None
    while True:
        if (LED / "ec_control").read_text().strip() == "0":
            current = read_state()
            if current != saved:
                save(current)
                saved = current
        if stopped.wait(2):
            break
    if (LED / "ec_control").read_text().strip() == "0":
        current = read_state()
        if current != saved:
            save(current)


if __name__ == "__main__":
    if sys.argv[1:] == ["restore"]:
        restore()
    elif sys.argv[1:] == ["monitor"]:
        monitor()
    else:
        sys.exit("Usage: led-state.py restore|monitor")
