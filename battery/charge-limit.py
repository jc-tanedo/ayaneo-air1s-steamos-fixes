#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
"""Expose SteamOS battery limits using the Air 1S charging-pause control."""
import asyncio
from dataclasses import dataclass
import json
import logging
import os
from pathlib import Path
import re
import signal
import sys
import tempfile

from dbus_next.aio import MessageBus
from dbus_next.constants import BusType, ErrorType, PropertyAccess
from dbus_next.errors import DBusError
from dbus_next.service import ServiceInterface, dbus_property


BUS_NAME = "org.ayaneo.Air1sBattery1"
OBJECT_PATH = "/org/ayaneo/Air1sBattery1"
INTERFACE = "com.steampowered.SteamOSManager1.BatteryChargeLimit1"
BASE = Path(__file__).resolve().parent
BATTERY = Path("/sys/class/power_supply/BAT0")
AC_ONLINE = Path("/sys/class/power_supply/ACAD/online")
AUTO = "auto"
PAUSED = "inhibit-charge"
HYSTERESIS = 2
LOG = logging.getLogger("air1s-charge-limit")


def normalize_limit(value):
    if value in (-1, 0):
        return -1
    if not 1 <= value <= 100:
        raise ValueError("The battery limit must be 1–100%, or -1 to restore default charging.")
    return value


@dataclass(frozen=True)
class State:
    limit: int = -1
    paused_by_service: bool = False


class ChargeController:
    def __init__(self, battery, ac_online, state_path):
        self.battery = battery
        self.ac_online = ac_online
        self.state_path = state_path
        try:
            data = json.loads(state_path.read_text())
        except FileNotFoundError:
            self.state = State()
        else:
            limit = data["limit"]
            owned = data["paused_by_service"]
            if type(limit) is not int or type(owned) is not bool:
                raise ValueError("Invalid saved charge limit settings.")
            self.state = State(normalize_limit(limit), owned)

    def save(self, state):
        if state == self.state:
            return
        fd, temporary = tempfile.mkstemp(dir=self.state_path.parent, prefix=".charge-state-")
        try:
            with os.fdopen(fd, "w") as file:
                json.dump(state.__dict__, file)
                file.write("\n")
                file.flush()
                os.fsync(file.fileno())
            os.replace(temporary, self.state_path)
        finally:
            Path(temporary).unlink(missing_ok=True)
        self.state = state

    def mode(self):
        modes = (self.battery / "charge_behaviour").read_text()
        current = re.search(r"\[([^\]]+)\]", modes)
        if not current or not {AUTO, PAUSED}.issubset(
            modes.replace("[", "").replace("]", "").split()
        ):
            raise ValueError("The kernel charging-pause control is unavailable.")
        return current[1]

    def write_mode(self, expected):
        (self.battery / "charge_behaviour").write_text(f"{expected}\n")
        if self.mode() != expected:
            raise OSError(f"The embedded controller did not confirm {expected}.")
        LOG.info("Battery charging mode changed to %s", expected)

    def release(self):
        if self.state.paused_by_service:
            if self.mode() == PAUSED:
                self.write_mode(AUTO)
            self.save(State(self.state.limit, False))

    def reconcile(self, retain_hold=True):
        limit = self.state.limit
        online = self.ac_online.read_text().strip()
        if online not in ("0", "1"):
            raise ValueError("Unexpected AC power state.")
        if online == "0" or limit in (-1, 100):
            self.release()
            return

        capacity = int((self.battery / "capacity").read_text())
        if not 0 <= capacity <= 100:
            raise ValueError("Unexpected battery percentage.")

        mode = self.mode()
        holding = (
            retain_hold and self.state.paused_by_service and mode == PAUSED
            and capacity > max(0, limit - HYSTERESIS)
        )
        if capacity >= limit or holding:
            if mode == AUTO:
                self.save(State(limit, True))
                self.write_mode(PAUSED)
        else:
            self.release()

    def set_limit(self, value):
        limit = normalize_limit(value)
        previous_limit = self.state.limit
        self.save(State(limit, self.state.paused_by_service))
        try:
            self.reconcile(retain_hold=limit == previous_limit)
        except (OSError, ValueError):
            self.save(State(previous_limit, self.state.paused_by_service))
            try:
                self.reconcile()
            except (OSError, ValueError):
                LOG.exception("Could not reapply the previous charging policy.")
            raise


class ChargeInterface(ServiceInterface):
    def __init__(self, controller):
        super().__init__(INTERFACE)
        self.controller = controller

    @dbus_property(access=PropertyAccess.READ)
    def SuggestedMinimumLimit(self) -> 'i':
        return 10

    @dbus_property(access=PropertyAccess.READWRITE)
    def MaxChargeLevel(self) -> 'i':
        return self.controller.state.limit

    @MaxChargeLevel.setter
    def MaxChargeLevel(self, limit: 'i'):
        try:
            normalized = normalize_limit(limit)
        except ValueError as error:
            raise DBusError(ErrorType.INVALID_ARGS, str(error)) from error
        try:
            self.controller.set_limit(normalized)
        except (OSError, ValueError) as error:
            raise DBusError(ErrorType.FAILED, str(error)) from error
        self.emit_properties_changed({"MaxChargeLevel": self.controller.state.limit})


async def monitor(controller, stopped):
    while not stopped.is_set():
        try:
            await asyncio.wait_for(stopped.wait(), timeout=5)
        except TimeoutError:
            controller.reconcile()


async def serve(controller):
    controller.mode()
    controller.reconcile()
    stopped = asyncio.Event()
    for signum in (signal.SIGINT, signal.SIGTERM):
        asyncio.get_running_loop().add_signal_handler(signum, stopped.set)
    bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
    interface = ChargeInterface(controller)
    bus.export(OBJECT_PATH, interface)
    await bus.request_name(BUS_NAME)

    tasks = (
        asyncio.create_task(stopped.wait()),
        asyncio.create_task(bus.wait_for_disconnect()),
        asyncio.create_task(monitor(controller, stopped)),
    )
    try:
        done, _ = await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    finally:
        for task in tasks:
            task.cancel()
        bus.unexport(OBJECT_PATH, interface)
        await asyncio.gather(*tasks, return_exceptions=True)
        bus.disconnect()


def main():
    dmi = Path("/sys/class/dmi/id")
    if (
        (dmi / "sys_vendor").read_text().strip() != "AYANEO"
        or (dmi / "product_name").read_text().strip() != "AIR 1S"
    ):
        raise ValueError("This charge limit supports the AYANEO AIR 1S.")
    controller = ChargeController(BATTERY, AC_ONLINE, BASE / "charge-state.json")
    if sys.argv[1:] == ["--release"]:
        controller.release()
        return
    try:
        asyncio.run(serve(controller))
    finally:
        controller.release()


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    try:
        main()
    except (OSError, ValueError, KeyError) as error:
        raise SystemExit(f"Air 1S battery charge limit: {error}")
