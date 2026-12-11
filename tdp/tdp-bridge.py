#!/usr/bin/env python3
# SPDX-License-Identifier: GPL-2.0-only
import asyncio
from pathlib import Path
import signal
import subprocess
import time

from dbus_next.aio import MessageBus
from dbus_next.constants import BusType, ErrorType, PropertyAccess
from dbus_next.errors import DBusError
from dbus_next.service import ServiceInterface, dbus_property

from power import Limits, PowerError, RyzenAdj


BUS_NAME = "org.ayaneo.Air1sTdp1"
OBJECT_PATH = "/org/ayaneo/Air1sTdp1"
INTERFACE = "com.steampowered.SteamOSManager1.TdpLimit1"
MINIMUM_WATTS = 5
BASE = Path(__file__).resolve().parent
AC_STATE = Path("/sys/class/power_supply/ACAD/online")


def ceiling_watts():
    try:
        return 25 if AC_STATE.read_text().strip() == "1" else 20
    except OSError:
        return 20


def elapsed_in_suspend():
    return time.clock_gettime(time.CLOCK_BOOTTIME) - time.monotonic()


def verify_model_and_driver():
    dmi = Path("/sys/class/dmi/id")
    if (
        (dmi / "sys_vendor").read_text().strip() != "AYANEO"
        or (dmi / "product_name").read_text().strip() != "AIR 1S"
        or "AMD Ryzen 7 7840U" not in Path("/proc/cpuinfo").read_text()
    ):
        raise PowerError("The TDP bridge supports the AYANEO AIR 1S with the Ryzen 7 7840U.")
    if Path("/sys/kernel/ryzen_smu_drv").exists():
        return
    module = BASE / "ryzen_smu.ko"
    kernel = subprocess.check_output(["/usr/bin/uname", "-r"], text=True).strip()
    module_version = subprocess.check_output(
        ["/usr/bin/modinfo", "-F", "vermagic", module], text=True
    ).split()[0]
    if module_version != kernel:
        raise PowerError(f"Ryzen SMU must be rebuilt for the running kernel {kernel}.")
    subprocess.run(["/usr/bin/insmod", module], check=True)
    if not Path("/sys/kernel/ryzen_smu_drv").exists():
        raise PowerError("The Ryzen SMU control interface did not appear.")


def equivalent(left, right):
    return all(abs(a - b) <= 100 for a, b in zip(left.values(), right.values()))


class TdpBridge(ServiceInterface):
    def __init__(self, backend, original, get_ceiling=ceiling_watts):
        super().__init__(INTERFACE)
        self.backend = backend
        self.original = original
        self.actual = original
        self.last_applied = None
        self.requested = None
        self.get_ceiling = get_ceiling
        self.maximum = get_ceiling()
        self.lock = asyncio.Lock()

    @dbus_property(access=PropertyAccess.READ)
    def TdpLimitMin(self) -> 'u':
        return MINIMUM_WATTS

    @dbus_property(access=PropertyAccess.READ)
    def TdpLimitMax(self) -> 'u':
        return self.maximum

    @dbus_property(access=PropertyAccess.READWRITE)
    def TdpLimit(self) -> 'u':
        return self.displayed_limit()

    def displayed_limit(self):
        return max(MINIMUM_WATTS, min(self.maximum, round(min(self.actual.values()) / 1000)))

    @TdpLimit.setter
    async def TdpLimit(self, watts: 'u'):
        async with self.lock:
            maximum = self.get_ceiling()
            if not MINIMUM_WATTS <= watts <= maximum:
                raise DBusError(ErrorType.INVALID_ARGS, f"Choose a limit from {MINIMUM_WATTS} to {maximum} W.")
            try:
                await self.apply(watts)
            except PowerError as error:
                raise DBusError(ErrorType.FAILED, str(error)) from error
            self.requested = watts
            changed = {"TdpLimit": self.displayed_limit()}
            if self.maximum != maximum:
                self.maximum = maximum
                changed = {"TdpLimitMax": maximum, "TdpLimit": self.displayed_limit()}
            self.emit_properties_changed(changed)

    async def apply(self, watts):
        previous = await asyncio.to_thread(self.backend.read)
        milliwatts = min(watts, self.get_ceiling()) * 1000
        target = Limits(milliwatts, milliwatts, milliwatts)
        if equivalent(previous, target):
            self.actual = previous
            return
        try:
            await asyncio.to_thread(self.backend.write, target)
            actual = await asyncio.to_thread(self.backend.read)
            if not equivalent(actual, target):
                raise PowerError(f"Ryzen SMU read back {actual.values()} mW after requesting {watts} W.")
        except PowerError:
            # If AC disappeared during a partial write, restore within the battery ceiling.
            limit = self.get_ceiling() * 1000
            restore = Limits(*(min(value, limit) for value in previous.values()))
            await asyncio.to_thread(self.backend.write, restore)
            self.actual = await asyncio.to_thread(self.backend.read)
            raise
        self.actual = actual
        self.last_applied = actual

    async def monitor(self, stop):
        suspend_time = elapsed_in_suspend()
        iterations = 0
        while not stop.is_set():
            try:
                await asyncio.wait_for(stop.wait(), timeout=1)
                break
            except TimeoutError:
                pass
            async with self.lock:
                ceiling = self.get_ceiling()
                new_suspend_time = elapsed_in_suspend()
                resumed = new_suspend_time - suspend_time > 0.5
                suspend_time = new_suspend_time
                changed_ceiling = self.maximum != ceiling
                iterations += 1
                if not (changed_ceiling or resumed or (self.requested is not None and iterations >= 5)):
                    continue
                iterations = 0
                if self.requested is not None:
                    # apply() reads the actual limit and only writes if firmware has changed it.
                    await self.apply(min(self.requested, ceiling))
                else:
                    self.actual = await asyncio.to_thread(self.backend.read)
                self.maximum = ceiling
                changed = {"TdpLimit": self.displayed_limit()}
                if changed_ceiling:
                    changed["TdpLimitMax"] = ceiling
                self.emit_properties_changed(changed)

    async def restore(self):
        async with self.lock:
            if self.last_applied is None:
                return
            current = await asyncio.to_thread(self.backend.read)
            if not equivalent(current, self.last_applied):
                return
            ceiling = self.get_ceiling() * 1000
            target = Limits(*(min(value, ceiling) for value in self.original.values()))
            await asyncio.to_thread(self.backend.write, target)
            if not equivalent(await asyncio.to_thread(self.backend.read), target):
                raise PowerError("Firmware did not accept the original limits during shutdown.")


async def serve():
    verify_model_and_driver()
    backend = RyzenAdj(BASE / "ryzenadj")
    bridge = TdpBridge(backend, await asyncio.to_thread(backend.read))
    bus = await MessageBus(bus_type=BusType.SYSTEM).connect()
    bus.export(OBJECT_PATH, bridge)
    await bus.request_name(BUS_NAME)

    stop = asyncio.Event()
    for signum in (signal.SIGINT, signal.SIGTERM):
        asyncio.get_running_loop().add_signal_handler(signum, stop.set)

    monitor = asyncio.create_task(bridge.monitor(stop))
    disconnect = asyncio.create_task(bus.wait_for_disconnect())
    shutdown = asyncio.create_task(stop.wait())
    try:
        done, _ = await asyncio.wait((monitor, disconnect, shutdown), return_when=asyncio.FIRST_COMPLETED)
        for task in done:
            task.result()
    finally:
        bus.unexport(OBJECT_PATH, bridge)
        stop.set()
        disconnect.cancel()
        await asyncio.gather(monitor, disconnect, shutdown, return_exceptions=True)
        try:
            await bridge.restore()
        finally:
            bus.disconnect()


if __name__ == "__main__":
    try:
        asyncio.run(serve())
    except (OSError, subprocess.SubprocessError, PowerError) as error:
        raise SystemExit(f"Air 1S TDP bridge: {error}")
