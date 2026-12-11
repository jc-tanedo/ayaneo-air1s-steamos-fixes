import asyncio
import os
import pwd
import re
from pathlib import Path


def runtime_dir():
    uid = os.getuid() or pwd.getpwnam("deck").pw_uid
    return Path(f"/run/user/{uid}")


def display_name():
    try:
        lines = (runtime_dir() / "gamescope-environment").read_text().splitlines()
    except OSError:
        return ":0"
    return next((s[8:] for s in lines if re.fullmatch(r"DISPLAY=:[0-9]+", s)), ":0")


async def xprop(*args):
    process = await asyncio.create_subprocess_exec(
        "/usr/bin/xprop", "-display", display_name(), "-root", *args,
        stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE,
    )
    try:
        out, err = await asyncio.wait_for(process.communicate(), timeout=2)
    except TimeoutError:
        process.kill()
        await process.wait()
        raise RuntimeError("Gamescope did not respond")
    if process.returncode:
        raise RuntimeError(err.decode(errors="replace").strip() or "Could not reach Gamescope")
    return out.decode()


class Plugin:
    async def get_state(self):
        try:
            text = await xprop("GAMESCOPE_AIR1S_NPU_SUPPORTED", "GAMESCOPE_AIR1S_NPU_FSR_SUPPORTED", "GAMESCOPE_AIR1S_NPU_SELECTED")
        except (OSError, RuntimeError):
            text = ""
        runtime = runtime_dir()
        match = re.search(r"GAMESCOPE_AIR1S_NPU_SELECTED\(CARDINAL\) = ([12])$", text, re.M)
        mode = int(match[1]) if match else 0
        return {
            "supported": "GAMESCOPE_AIR1S_NPU_SUPPORTED(CARDINAL) = 1" in text,
            "selected": mode != 0,
            "mode": mode,
            "fsr_supported": "GAMESCOPE_AIR1S_NPU_FSR_SUPPORTED(CARDINAL) = 1" in text,
            "ready": (runtime / "air1s-npu-trial/scaler.sock").is_socket(),
        }

    async def set_selected(self, enabled: bool):
        return await self.set_mode(1 if enabled else 0)

    async def set_mode(self, mode: int):
        state = await self.get_state()
        if mode not in (0, 1, 2) or (mode == 2 and not state["fsr_supported"]):
            raise ValueError("This Gamescope session does not support the selected filter.")
        if not state["supported"] or (mode and not state["ready"]):
            raise RuntimeError("Start the Air 1S NPU Gaming Mode trial first.")
        await xprop("-f", "GAMESCOPE_AIR1S_NPU_SELECTED", "32c", "-set",
                    "GAMESCOPE_AIR1S_NPU_SELECTED", str(mode))
        return await self.get_state()

    async def _unload(self):
        if (await self.get_state())["selected"]:
            await self.set_selected(False)
