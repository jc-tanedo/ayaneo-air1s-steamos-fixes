#!/usr/bin/env python3
"""Exercise the 720p NPU path on a private 60 Hz display on the handheld."""
import argparse
import fcntl
import math
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile


BASE = Path(__file__).resolve().parent
UNIT = "air1s-npu-pacing-worker.service"
PRESENTED = re.compile(r"wp_presentation_feedback[#@]\d+\.presented\(0, (\d+), (\d+),")
COVERAGE = re.compile(r"Air 1S NPU (?:Nearest|FSR): frames from NPU (\d+) of (\d+) eligible, (\d+) basic stretches")


def measure(binary, mode, socket):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        # KWin owns a uniquely named private socket on the user runtime dir.
        # Children use a private bus and config. Keep the host display unset.
        extra = {key: str(root / key) for key in ("XDG_CONFIG_HOME", "XDG_STATE_HOME", "XDG_CACHE_HOME")}
        for value in extra.values():
            Path(value).mkdir()
        env = {**os.environ, **extra, "AIR1S_NPU_SOCKET": str(socket)}
        for key in ("DISPLAY", "WAYLAND_DISPLAY", "GAMESCOPE_WAYLAND_DISPLAY", "ENABLE_GAMESCOPE_WSI"):
            env.pop(key, None)
        game = root / "game"
        # Gamescope starts the client on its private Xwayland server. Exercise
        # the same root-window property as Decky and keep Steam's filter set.
        prelude = ""
        if mode not in ("stock", "stock-fsr", "stock-sharp"):
            prelude = (
                'xprop -root GAMESCOPE_AIR1S_NPU_SUPPORTED | grep -q "= 1$"\n'
                'xprop -root -f GAMESCOPE_AIR1S_NPU_SELECTED 32c '
                f'-set GAMESCOPE_AIR1S_NPU_SELECTED {2 if "fsr" in mode else 1}\n'
            )
        game.write_text("#!/bin/sh\nset -eu\n" + prelude + "exec timeout 14s glxgears -geometry 1280x720\n")
        game.chmod(0o700)
        stock_filter = {"stock-fsr": "fsr", "stock-sharp": "sgsr"}.get(mode, "nearest")
        child = ["env", "WAYLAND_DEBUG=client", str(binary), "--backend", "wayland",
                 "-W", "1920", "-H", "1080", "-w", "1280", "-h", "720", "-F", stock_filter, "--",
                 "env", "-u", "WAYLAND_DEBUG", str(game)]
        launcher = root / "launch"
        launcher.write_text("#!/bin/sh\nexec " + shlex.join(child) + "\n")
        launcher.chmod(0o700)
        command = ["timeout", "-k", "2s", "32s", "dbus-run-session", "--", "kwin_wayland",
                   "--virtual", "--width", "1920", "--height", "1080", "--socket", f"air1s-pace-{os.getpid()}",
                   "--no-global-shortcuts", "--no-lockscreen", "--no-kactivities",
                   "--exit-with-session", str(launcher)]
        with tempfile.TemporaryFile(mode="w+") as log:
            proc = subprocess.run(command, stdout=log, stderr=subprocess.STDOUT, env=env)
            if proc.returncode in (124, 137):
                raise RuntimeError(f"{mode}: virtual display timed out")
            log.seek(0)
            timestamps = set()
            counters = []
            for line in log:
                if event := PRESENTED.search(line):
                    timestamps.add(int(event[1]) * 10**9 + int(event[2]))
                if count := COVERAGE.search(line):
                    counters.append(tuple(map(int, count.groups())))
        times = sorted(timestamps)[60:]  # omit startup and shader compilation
        if len(times) < 200:
            raise RuntimeError(f"{mode}: insufficient virtual display feedback")
        intervals = sorted((b - a) / 10**6 for a, b in zip(times, times[1:]))
        p95 = intervals[math.ceil(.95 * len(intervals)) - 1]
        missed = sum(ms > 25 for ms in intervals) / len(intervals)
        print(f"{mode}: {len(intervals)} presentation intervals, p95 {p95:.2f} ms, {missed:.1%} over 25 ms",
              flush=True)
        if mode not in ("stock", "stock-fsr", "stock-sharp"):
            if not counters or counters[-1][1] < 600:
                raise RuntimeError(f"{mode}: insufficient compositor coverage counters")
            hits, eligible, stretches = counters[-1]
            if hits + stretches != eligible:
                raise RuntimeError(f"{mode}: some eligible frames were unaccounted for")
            print(f"{mode}: NPU results used on {hits}/{eligible} eligible presentations, {stretches} basic stretches", flush=True)
            if (mode in ("npu", "fsr") and hits < eligible / 2) or ("offline" in mode and hits):
                raise RuntimeError(f"{mode}: unexpected NPU coverage")
        return missed


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, default=BASE / "gamescope-npu")
    parser.add_argument("--fsr", action="store_true", help="compare GPU FSR 1 with NPU-assisted FSR and its offline fallback")
    args = parser.parse_args()
    binary = args.binary.resolve(strict=True)
    runtime = Path(os.environ["XDG_RUNTIME_DIR"])
    with (runtime / "air1s-npu-pacing.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        existed = subprocess.run(["systemctl", "--user", "is-active", "--quiet", UNIT]).returncode == 0
        try:
            subprocess.run([str(BASE / "start-worker.sh"), "--pacing-test"], check=True)
            socket = runtime / "air1s-npu-pacing/scaler.sock"
            if args.fsr:
                measure(binary, "stock-sharp", socket)
            stock = measure(binary, "stock-fsr" if args.fsr else "stock", socket)
            active = measure(binary, "fsr" if args.fsr else "npu", socket)
            with tempfile.TemporaryDirectory() as empty:
                offline = measure(binary, "fsr-offline" if args.fsr else "offline", Path(empty) / "offline.sock")
            if stock >= .05:
                raise RuntimeError("Reference run missed too many refreshes to compare")
            if max(active, offline) >= .05:
                raise RuntimeError("Scaler missed the 60 Hz pacing target")
        finally:
            if not existed:
                subprocess.run(["systemctl", "--user", "stop", UNIT], check=False)


if __name__ == "__main__":
    main()
