"""Validate all EASU guide channels, including clamp-to-edge borders, on Phoenix."""
import importlib.util
import mmap
from pathlib import Path
import time

import numpy as np


def reference(image):
    rgb = image[:, :, :3].astype(np.int32)
    p = np.pad(rgb[:, :, 0] + 2 * rgb[:, :, 1] + rgb[:, :, 2], 1, mode="edge")
    c, l, r = p[1:-1, 1:-1], p[1:-1, :-2], p[1:-1, 2:]
    t, b = p[:-2, 1:-1], p[2:, 1:-1]
    return np.stack((r-l+1020, b-t+1020, np.maximum(abs(r-c), abs(c-l)),
                     np.maximum(abs(b-c), abs(c-t))), axis=-1).astype(np.uint16)


def main():
    spec = importlib.util.spec_from_file_location("frame_trial", Path(__file__).with_name("frame-trial.py"))
    trial = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(trial)
    image_bytes = 720 * 1280 * 4
    with mmap.mmap(-1, 3 * image_bytes) as shared:
        pixels = np.ndarray((720, 1280, 4), np.uint8, shared)
        result = np.ndarray((720, 1280, 8), np.uint8, shared, offset=image_bytes)
        _, dispatch = trial.bind_kernel("fsr", pixels.shape, result.shape, shared=(pixels, result))
        rng = np.random.default_rng(71)
        elapsed = []
        try:
            for i in range(21):
                pixels[:] = rng.integers(0, 256, pixels.shape, np.uint8)
                pixels[:32] = 0
                pixels[:32, 32:] = 255
                expected = reference(pixels)
                result.fill(234)
                start = time.perf_counter()
                dispatch()
                if i:
                    elapsed.append((time.perf_counter() - start) * 1000)
                np.testing.assert_array_equal(result.view(np.uint16), expected)
        finally:
            del dispatch
    print("All four EASU edge channels matched on 21 complete 720p frames.")
    print("Shared-buffer guide latency: median %.2f ms, p95 %.2f ms" % tuple(np.percentile(elapsed, [50, 95])))


if __name__ == "__main__":
    main()
