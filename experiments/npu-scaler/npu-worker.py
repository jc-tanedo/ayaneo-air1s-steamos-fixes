"""Serve packed SDR frames over a private local Unix socket."""
import array
import fcntl
import importlib.util
import mmap
import os
from pathlib import Path
import select
import socket
import stat
import sys
import time

import numpy as np

base = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("frame_trial", base / "frame-trial.py")
trial = importlib.util.module_from_spec(spec)
spec.loader.exec_module(trial)
input_shape = (720, 1280, 4)
output_shape = (1080, 1920, 4)
input_bytes = 720 * 1280 * 4
total_bytes = input_bytes + 1080 * 1920 * 4


def next_command(connection):
    # Gamescope holds the socket between games. Return from serve_direct to
    # release XRT's context and device when no frames have been requested.
    if os.environ.get("AIR1S_NPU_AUTOSUSPEND") == "1":
        if not select.select([connection], [], [], 10)[0]:
            return b""
    return connection.recv(1)


def process_frames(connection, mapped=None, planes=None, device=None):
    direct = planes is not None
    shared = None
    if not direct:
        src = np.ndarray(input_shape, np.uint8, mapped)
        dst = np.ndarray(output_shape, np.uint8, mapped, offset=input_bytes)
        guide = np.ndarray((720, 1280, 8), np.uint8, mapped, offset=input_bytes)
    active_command = None
    dispatch = None
    frames = 0
    try:
        while command := next_command(connection):
            slot = 0
            if direct:
                if command in (b"A", b"B", b"C"):
                    slot, command = command[0] - ord("A"), b"F"
                elif command in (b"a", b"b", b"c"):
                    slot, command = command[0] - ord("a"), b"S"
                else:
                    break
            if command not in (b"S", b"F"):
                break
            if command != active_command:
                # The FSR partition uses all three available columns. Release
                # the previous mode before reserving tiles for the new one.
                dispatch = None
                name = "fsr" if command == b"F" else "fast"
                shape = (720, 1280, 8) if command == b"F" else output_shape
                if not direct:
                    shared = (src, guide if command == b"F" else dst)
                _, dispatch = trial.bind_kernel(
                    name, input_shape, shape, device=device, slots=planes, shared=shared
                )
                active_command = command
            start = time.monotonic()
            dispatch(slot)
            connection.sendall(b"D")
            frames += 1
            if frames == 1 or frames % 600 == 0:
                print(f"Phoenix NPU completed {command.decode()} frame {frames}, {(time.monotonic()-start)*1000:.2f} ms", flush=True)
    finally:
        # Free XRT's references to these pages before the client mapping closes.
        dispatch = None


def serve_direct(connection):
    import air1s_buffers
    import pyxrt as xrt

    device = trial.phoenix_device()
    # Each slot holds a packed 720p source and either a 720p edge guide or
    # packed 1080p output. Round allocations up to the next MiB for GPU import.
    planes = [
        (xrt.bo(device, 4 << 20, xrt.bo.host_only, 0),
         xrt.bo(device, 8 << 20, xrt.bo.host_only, 0))
        for _ in range(3)
    ]
    fds = array.array("i")
    try:
        for source, output in planes:
            fds.append(air1s_buffers.export_plane(source))
            fds.append(air1s_buffers.export_plane(output))
        connection.sendmsg([b"4"], [(socket.SOL_SOCKET, socket.SCM_RIGHTS, fds)])
    finally:
        for fd in fds:
            os.close(fd)
    process_frames(connection, planes=planes, device=device)


def serve(connection):
    if os.environ.get("AIR1S_DIRECT_FRAMES") == "1":
        serve_direct(connection)
        return
    fd = os.memfd_create("air1s-frames", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
    try:
        length = total_bytes
        os.ftruncate(fd, length)
        fcntl.fcntl(fd, fcntl.F_ADD_SEALS, fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_GROW | fcntl.F_SEAL_SEAL)
        with mmap.mmap(fd, length) as mapped:
            connection.sendmsg([b"2"], [(socket.SOL_SOCKET, socket.SCM_RIGHTS, array.array("i", [fd]))])
            process_frames(connection, mapped)
    finally:
        os.close(fd)


def main():
    socket_path = Path(sys.argv[1])
    if socket_path.exists():
        if not stat.S_ISSOCK(socket_path.lstat().st_mode):
            raise RuntimeError("Unexpected file at worker socket path")
        socket_path.unlink()
    with socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET) as listener:
        listener.bind(str(socket_path))
        os.chmod(socket_path, 0o600)
        listener.listen(2)
        print("Phoenix scaler ready", flush=True)
        while True:
            connection, _ = listener.accept()
            with connection:
                try:
                    serve(connection)
                except (BrokenPipeError, ConnectionResetError):
                    pass


if __name__ == "__main__":
    main()
