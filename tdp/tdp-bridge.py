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
MAXIMUM_WATTS = 20
BASE = Path(__file__).resolve().parent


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


def capped(limits):
    return Limits(*(min(value, MAXIMUM_WATTS * 1000) for value in limits.values()))


class TdpBridge(ServiceInterface):
    def __init__(self, backend, original):
        super().__init__(INTERFACE)
        self.backend = backend
        self.original = original
        self.actual = original
        self.last_applied = None
        self.requested = None
        self.lock = asyncio.Lock()

    @dbus_property(access=PropertyAccess.READ)
    def TdpLimitMin(self) -> 'u':
        return MINIMUM_WATTS

    @dbus_property(access=PropertyAccess.READ)
    def TdpLimitMax(self) -> 'u':
        return MAXIMUM_WATTS

    @dbus_property(access=PropertyAccess.READWRITE)
    def TdpLimit(self) -> 'u':
        return self.displayed_limit()

    def displayed_limit(self):
        return max(MINIMUM_WATTS, min(MAXIMUM_WATTS, round(min(self.actual.values()) / 1000)))

    @TdpLimit.setter
    async def TdpLimit(self, watts: 'u'):
        async with self.lock:
            if not MINIMUM_WATTS <= watts <= MAXIMUM_WATTS:
                raise DBusError(
                    ErrorType.INVALID_ARGS,
                    f"Choose a limit from {MINIMUM_WATTS} to {MAXIMUM_WATTS} W.",
                )
            try:
                await self.apply(watts)
            except PowerError as error:
                raise DBusError(ErrorType.FAILED, str(error)) from error
            self.requested = watts
            self.emit_properties_changed({"TdpLimit": self.displayed_limit()})

    async def apply(self, watts):
        previous = await asyncio.to_thread(self.backend.read)
        if watts is None:
            # Keep firmware defaults unless an individual limit exceeds the ceiling.
            target = capped(previous)
        else:
            milliwatts = watts * 1000
            target = Limits(milliwatts, milliwatts, milliwatts)
        if equivalent(previous, target) and previous == capped(previous):
            self.actual = previous
            return
        try:
            await asyncio.to_thread(self.backend.write, target)
            actual = await asyncio.to_thread(self.backend.read)
            if not equivalent(actual, target) or actual != capped(actual):
                raise PowerError(f"Ryzen SMU read back {actual.values()} mW after requesting {target.values()} mW.")
        except PowerError:
            await asyncio.to_thread(self.backend.write, capped(previous))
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
                new_suspend_time = elapsed_in_suspend()
                resumed = new_suspend_time - suspend_time > 0.5
                suspend_time = new_suspend_time
                iterations += 1
                if not resumed and iterations < 5:
                    continue
                iterations = 0
                previous = self.displayed_limit()
                await self.apply(self.requested)
                if self.displayed_limit() != previous:
                    self.emit_properties_changed({"TdpLimit": self.displayed_limit()})

    async def restore(self):
        async with self.lock:
            if self.last_applied is None:
                return
            current = await asyncio.to_thread(self.backend.read)
            if not equivalent(current, self.last_applied):
                return
            target = capped(self.original)
            if current != target:
                await asyncio.to_thread(self.backend.write, target)
                actual = await asyncio.to_thread(self.backend.read)
                if not equivalent(actual, target) or actual != capped(actual):
                    raise PowerError("Firmware did not accept the capped original limits during shutdown.")


async def serve():
    verify_model_and_driver()
    backend = RyzenAdj(BASE / "ryzenadj")
    bridge = TdpBridge(backend, await asyncio.to_thread(backend.read))
    await bridge.apply(None)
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
