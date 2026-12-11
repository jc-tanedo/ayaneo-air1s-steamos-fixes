"""Verify every exported GPU/NPU slot, including mode changes and reconnects."""
import array
from contextlib import ExitStack
import importlib.util
import mmap
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import time

import cv2
import numpy as np

BASE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("fsr_test", BASE / "test-fsr.py")
fsr_test = importlib.util.module_from_spec(spec)
spec.loader.exec_module(fsr_test)


def check_connection(path, sequence):
    with ExitStack() as stack:
        client = stack.enter_context(socket.socket(socket.AF_UNIX, socket.SOCK_SEQPACKET))
        client.settimeout(5)
        client.connect(str(path))
        fds = array.array("i")
        version, rights, flags, _ = client.recvmsg(1, socket.CMSG_SPACE(6 * fds.itemsize))
        for level, kind, data in rights:
            if (level, kind) == (socket.SOL_SOCKET, socket.SCM_RIGHTS):
                fds.frombytes(data)
        for fd in fds:
            stack.callback(os.close, fd)
        if version != b"4" or len(fds) != 6 or flags & socket.MSG_CTRUNC:
            raise RuntimeError("Expected three pairs of DMA-BUF descriptors")
        planes = [stack.enter_context(mmap.mmap(fd, os.fstat(fd).st_size)) for fd in fds]
        rng = np.random.default_rng(sequence[0])
        for command in sequence:
            token = bytes([command])
            slot = token.upper()[0] - ord("A")
            image = np.ndarray((720, 1280, 4), np.uint8, planes[2 * slot])
            image[:] = rng.integers(0, 256, image.shape, dtype=np.uint8)
            if token.isupper():
                expected = fsr_test.reference(image)
            else:
                expected = cv2.resize(image, (1920, 1080), interpolation=cv2.INTER_NEAREST)
            output = np.ndarray(expected.shape, expected.dtype, planes[2 * slot + 1])
            output.fill(222)
            client.sendall(token)
            if client.recv(1) != b"D":
                raise RuntimeError("Worker did not complete the frame")
            np.testing.assert_array_equal(output, expected)


def main():
    with tempfile.TemporaryDirectory() as root:
        path = Path(root) / "scaler.sock"
        worker = subprocess.Popen([sys.executable, str(BASE / "npu-worker.py"), str(path)],
                                  env={**os.environ, "AIR1S_DIRECT_FRAMES": "1"})
        try:
            deadline = time.monotonic() + 5
            while not path.is_socket():
                if worker.poll() is not None or time.monotonic() >= deadline:
                    raise RuntimeError("Worker failed to start")
                time.sleep(.03)
            for sequence in (b"ABCcbaBAC", b"abcCBAbac"):
                check_connection(path, sequence)
        finally:
            worker.terminate()
            worker.wait(timeout=5)
    print("All three slots matched the reference at every pixel across mode changes and reconnects.")


if __name__ == "__main__":
    main()
