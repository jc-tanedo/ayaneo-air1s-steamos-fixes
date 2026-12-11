#!/usr/bin/env python3
"""Check that a missed NPU result fills 1080p and matches Gamescope's ordinary stretch."""
import argparse
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tempfile
import time


BASE = Path(__file__).resolve().parent
CORNERS = ((192, 32, 32), (32, 192, 32), (32, 32, 192), (192, 192, 32))


def pattern(path):
    # Colored corners expose black bars. Single-pixel stripes distinguish a
    # basic stretch from nearest or edge-adaptive reconstruction in the interior.
    with path.open("wb") as image:
        image.write(b"P6\n1280 720\n255\n")
        for y in range(720):
            row = bytearray()
            for x in range(1280):
                if 64 <= x < 1216 and 64 <= y < 656:
                    value = 48 + 160 * ((x + y // 3) % 2)
                    row.extend((value, value, value))
                else:
                    row.extend(CORNERS[(y >= 360) * 2 + (x >= 640)])
            image.write(row)


def capture(name):
    # The X11 screen-buffer request writes this fixed path. The parent gives
    # the test its own /tmp mount so a live session's screenshots stay private.
    path = Path("/tmp/gamescope.png")
    path.unlink(missing_ok=True)
    subprocess.run(["xprop", "-root", "-f", "GAMESCOPECTRL_REQUEST_SCREENSHOT", "32c", "-set",
                    "GAMESCOPECTRL_REQUEST_SCREENSHOT", "4"], check=True, timeout=5)
    deadline = time.monotonic() + 5
    while time.monotonic() < deadline:
        if path.exists() and path.read_bytes().endswith(b"IEND\xaeB`\x82"):
            break
        time.sleep(.05)
    else:
        raise RuntimeError(f"{name}: Gamescope did not write a complete screenshot")
    return subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(path), "-f", "rawvideo",
                                    "-pix_fmt", "rgb24", "-threads", "1", "-"], timeout=10)


def check_on_display(root):
    if not (root / "private-tmp").samefile("/tmp/air1s-test-private-tmp"):
        raise RuntimeError("Run the fullscreen check through its private display launcher")
    proc = subprocess.Popen(["ffplay", "-loglevel", "error", "-nostats", "-an", "-fs",
                             "-f", "image2", "-framerate", "30", "-loop", "1", "-i", str(root / "pattern.ppm")],
                            env={**os.environ, "SDL_VIDEODRIVER": "x11"})
    try:
        time.sleep(2)
        # Force the Vulkan path so the full-composition capture also exercises
        # the ordinary GPU blit when the backend cannot use a display plane.
        subprocess.run(["gamescopectl", "composite_force", "1"], check=True, timeout=5)
        baseline = capture("linear")
        if len(baseline) != 1920 * 1080 * 3:
            raise RuntimeError("Unexpected output dimensions")
        for (x, y), expected in zip(((4, 4), (1915, 4), (4, 1075), (1915, 1075)), CORNERS):
            i = (1920*y + x)*3
            if max(abs(a-b) for a, b in zip(baseline[i:i+3], expected)) > 18:
                raise RuntimeError(f"Test pattern does not fill display at ({x}, {y})")
        for mode, name in ((2, "fsr"), (1, "nearest")):
            subprocess.run(["xprop", "-root", "-f", "GAMESCOPE_AIR1S_NPU_SELECTED", "32c", "-set",
                            "GAMESCOPE_AIR1S_NPU_SELECTED", str(mode)], check=True, timeout=5)
            time.sleep(1)
            if capture(name) != baseline:
                raise RuntimeError(f"{name}: displayed image differs from stock linear")
        (root / "passed").touch()
    finally:
        proc.terminate()
        proc.wait(timeout=5)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, default=BASE / "gamescope-npu")
    parser.add_argument("--client", type=Path, help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.client:
        check_on_display(args.client)
        return
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "private-tmp").touch()
        pattern(root / "pattern.ppm")
        env = {**os.environ, "AIR1S_NPU_SOCKET": str(root / "offline.sock")}
        for key in ("DISPLAY", "WAYLAND_DISPLAY", "GAMESCOPE_WAYLAND_DISPLAY", "ENABLE_GAMESCOPE_WSI"):
            env.pop(key, None)
        for key in ("XDG_CONFIG_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME"):
            (root / key).mkdir()
            env[key] = str(root / key)
        shutil.copy2(args.binary.resolve(strict=True), root / "gamescope")
        shutil.copyfile(__file__, root / "client.py")
        child = [str(root / "gamescope"), "--backend", "wayland", "-W", "1920", "-H", "1080",
                 "-w", "1280", "-h", "720", "-F", "linear", "--", sys.executable, str(root / "client.py"),
                 "--client", str(root)]
        launcher = root / "launch"
        launcher.write_text("#!/bin/sh\nexec " + shlex.join(child) + "\n")
        launcher.chmod(0o700)
        run = subprocess.run(["timeout", "-k", "2", "40", "bwrap", "--dev-bind", "/", "/", "--tmpfs", "/tmp",
                              "--bind", str(root), str(root), "--ro-bind", str(root / "private-tmp"),
                              "/tmp/air1s-test-private-tmp", "--chdir", str(root), "dbus-run-session", "--", "kwin_wayland", "--virtual",
                              "--width", "1920", "--height", "1080", "--socket", f"air1s-stretch-{os.getpid()}",
                              "--no-global-shortcuts", "--no-lockscreen", "--no-kactivities",
                              "--exit-with-session", str(launcher)], env=env, stdout=subprocess.PIPE,
                             stderr=subprocess.STDOUT, text=True, errors="replace")
        if not (root / "passed").exists() or not all(
                f"Air 1S NPU {name}: frames from NPU 0 of 1 eligible, 1 basic stretches" in run.stdout
                for name in ("FSR", "Nearest")):
            raise RuntimeError(run.stdout[-7000:])
        print("Both offline NPU modes filled all four corners and matched the stock linear 1920×1080 image pixel for pixel.")


if __name__ == "__main__":
    main()
