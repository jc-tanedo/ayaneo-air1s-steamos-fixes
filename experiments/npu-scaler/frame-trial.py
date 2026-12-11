"""Compare a Phoenix bilinear scale from 720p to 1080p with full-frame OpenCV."""

import argparse
from pathlib import Path
import time

import cv2
import numpy as np


HEIGHT, WIDTH = 720, 1280
OUT_HEIGHT, OUT_WIDTH = 1080, 1920
STRIP = 160
# Two extra source columns on each side preserve the sample phase at a 3:2 ratio.
HALO = 2
IN_WIDTH = STRIP + 2 * HALO
TILE_WIDTH = IN_WIDTH * 3 // 2
IN_PITCH = 512
OUT_PITCH = 768


def opencv_tile(tile):
    return cv2.resize(tile, (TILE_WIDTH, OUT_HEIGHT), interpolation=cv2.INTER_LINEAR)


def phoenix_device():
    import pyxrt as xrt

    devices = [
        p for p in Path("/sys/bus/pci/devices").iterdir()
        if (p / "vendor").read_text().strip() == "0x1022"
        and (p / "device").read_text().strip() == "0x1502"
        and (p / "driver").resolve().name == "amdxdna"
    ]
    if len(devices) != 1:
        raise RuntimeError("Expected one bound AMD Phoenix NPU")
    return xrt.device(devices[0].name)


def bind_kernel(name, input_shape, output_shape, shared=None, slots=None, device=None):
    import pyxrt as xrt

    base = Path(__file__).resolve().parent
    if device is None:
        device = phoenix_device()
    program = xrt.xclbin(str(base / f"{name}.xclbin"))
    device.register_xclbin(program)
    context = xrt.hw_context(device, program.get_uuid())
    definition, = program.get_kernels()
    kernel = xrt.kernel(context, definition.get_name())
    instructions = (base / f"{name}.insts").read_bytes()
    to_device = xrt.xclBOSyncDirection.XCL_BO_SYNC_BO_TO_DEVICE
    to_host = xrt.xclBOSyncDirection.XCL_BO_SYNC_BO_FROM_DEVICE
    commands = xrt.bo(device, len(instructions), xrt.bo.cacheable, kernel.group_id(1))
    np.frombuffer(commands.map(), np.uint8)[:] = np.frombuffer(instructions, np.uint8)
    commands.sync(to_device)
    if slots is not None:
        buffers = [(src, dst, None) for src, dst in slots]
        packed = None
    elif shared is None:
        source = xrt.bo(device, int(np.prod(input_shape)), xrt.bo.host_only, kernel.group_id(3))
        output = xrt.bo(device, int(np.prod(output_shape)), xrt.bo.host_only, kernel.group_id(4))
        packed = np.frombuffer(source.map(), np.uint8).reshape(input_shape)
        rows = np.frombuffer(output.map(), np.uint8).reshape(output_shape)
        packed.fill(0)
        buffers = [(source, output, rows)]
    else:
        import air1s_buffers
        packed, rows = shared
        source = air1s_buffers.register_buffer(device, memoryview(packed), kernel.group_id(3))
        output = air1s_buffers.register_buffer(device, memoryview(rows), kernel.group_id(4))
        buffers = [(source, output, rows)]

    def dispatch(slot=0):
        source, output, rows = buffers[slot]
        source.sync(to_device)
        if shared is not None or slots is not None:
            # Return ownership of the shared output to the device before it writes.
            output.sync(to_device)
        run = kernel(3, commands, len(instructions), source, output)
        status = run.wait(5000)
        if status != xrt.ert_cmd_state.ERT_CMD_STATE_COMPLETED:
            raise RuntimeError(f"Phoenix NPU returned {status}")
        output.sync(to_host)
        return rows

    return packed, dispatch


def make_npu_tile():
    packed, dispatch = bind_kernel("stripe", (HEIGHT, IN_PITCH), (OUT_HEIGHT, OUT_PITCH))

    def npu_tile(tile):
        packed[:, :3 * IN_WIDTH] = tile.reshape(HEIGHT, -1)
        return dispatch()[:, :3 * TILE_WIDTH].reshape(OUT_HEIGHT, TILE_WIDTH, 3)

    return npu_tile


def resize_frame(frame, resize_tile):
    padded = np.pad(frame, ((0, 0), (HALO, HALO), (0, 0)), mode="edge")
    output = np.empty((OUT_HEIGHT, OUT_WIDTH, 3), dtype=np.uint8)
    for left in range(0, WIDTH, STRIP):
        tile = np.ascontiguousarray(padded[:, left:left + IN_WIDTH])
        result = resize_tile(tile)
        start = left * 3 // 2
        output[:, start:start + STRIP * 3 // 2] = result[:, 3:-3]
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check-tiling", action="store_true",
                        help="check stripe boundaries with OpenCV on the CPU")
    parser.add_argument("--frames", type=int, default=20)
    parser.add_argument("--packed", action="store_true", help="test one packed 32-bit nearest-neighbor dispatch per frame")
    options = parser.parse_args()
    if options.frames < 1:
        parser.error("--frames must be positive")
    cv2.setUseOptimized(False)
    cv2.setNumThreads(1)
    if options.packed and options.check_tiling:
        parser.error("The tiling check applies to the bilinear test")
    if options.packed:
        pixels, dispatch = bind_kernel("fast", (HEIGHT, WIDTH, 4), (OUT_HEIGHT, OUT_WIDTH, 4))

        def process(frame):
            pixels[:] = frame
            return dispatch().copy()
    else:
        tile = opencv_tile if options.check_tiling else make_npu_tile()

        def process(frame):
            return resize_frame(frame, tile)
    rng = np.random.default_rng(37)
    elapsed = []
    for i in range(options.frames + 1):
        frame = rng.integers(0, 256, size=(HEIGHT, WIDTH, 4 if options.packed else 3), dtype=np.uint8)
        interpolation = cv2.INTER_NEAREST if options.packed else cv2.INTER_LINEAR
        reference = cv2.resize(frame, (OUT_WIDTH, OUT_HEIGHT), interpolation=interpolation)
        start = time.perf_counter()
        result = process(frame)
        duration_ms = (time.perf_counter() - start) * 1000
        np.testing.assert_array_equal(result, reference)
        if i:
            elapsed.append(duration_ms)
    if options.check_tiling:
        print("CPU reference passed at all tile boundaries and edges (1280x720 to 1920x1080).")
    else:
        median, p95 = np.percentile(elapsed, [50, 95])
        print(f"All {options.frames} measured NPU frames matched the reference pixel for pixel.")
        print(f"Host image to host image: median {median:.2f} ms, p95 {p95:.2f} ms.")
        print("Vulkan frame export, format conversion and presentation are outside this measurement.")


if __name__ == "__main__":
    main()
