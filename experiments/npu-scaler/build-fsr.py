"""Stream a three-row EASU stencil across six Phoenix AIE2 tiles."""
from pathlib import Path

import aie.iron as iron
import numpy as np
from aie.iron import ExternalFunction, In, ObjectFifo, Out, Program, Runtime, Worker
from aie.iron.device import NPU1Col3, Tile
from aie.iron.runtime import TaskGroup
from aie.helpers.taplib import TensorAccessPattern
from aie.iron.controlflow import range_


COLUMNS = 3
TILES_PER_COLUMN = 2
BANDS = COLUMNS * TILES_PER_COLUMN
ROWS = 720 // BANDS


@iron.jit
def edges(source: In, guide: Out):
    row = np.ndarray[(1280,), np.dtype[np.uint32]]
    edge_row = np.ndarray[(1280 * 4,), np.dtype[np.uint16]]
    kernel = ExternalFunction("edge_row", source_file=str(Path(__file__).with_name("fsr.cc").resolve()),
                              arg_types=[row, row, row, edge_row])
    # Each tile reads one band with the neighboring rows required by the stencil.
    # Disjoint output ranges can DMA back concurrently, without host-side tiling.
    workers, endpoints = [], []
    for band in range(BANDS):
        inputs = ObjectFifo(row, name=f"scanlines{band}", depth=4)
        outputs = ObjectFifo(edge_row, name=f"edges{band}", depth=2)
        first, last = band == 0, band == BANDS - 1

        def core(reader, writer, edge, first=first, last=last):
            def emit(above, center, below):
                output = writer.acquire(1)
                edge(above, center, below, output)
                writer.release(1)

            if first:
                top = reader.acquire(2)
                emit(top[0], top[0], top[1])
            for _ in range_(ROWS - int(first) - int(last)):
                rows = reader.acquire(3)
                emit(rows[0], rows[1], rows[2])
                reader.release(1)
            if last:
                bottom = reader.acquire(2)
                emit(bottom[0], bottom[1], bottom[1])
            reader.release(2)

        column, offset = divmod(band, TILES_PER_COLUMN)
        tile = Tile(column, 2 + offset)
        shim = Tile(column, 0)
        workers.append(Worker(core, [inputs.cons(), outputs.prod(), kernel], tile=tile))
        endpoints.extend((inputs.prod(tile=shim), outputs.cons(tile=shim)))

    def transfer(row, count, width):
        return TensorAccessPattern((720, width), row * width, [1, 1, count, width], [0, 0, width, 1])

    def stream(src, dst, *links):
        group = TaskGroup()
        for band in range(BANDS):
            start = band * ROWS
            input_rows = ROWS + int(band > 0) + int(band < BANDS - 1)
            links[2 * band].fill(src, tap=transfer(max(start - 1, 0), input_rows, 1280), group=group)
            links[2 * band + 1].drain(dst, tap=transfer(start, ROWS, 5120), wait=True, group=group)
        group.finish()

    image = np.ndarray[(720 * 1280,), np.dtype[np.uint32]]
    edges_image = np.ndarray[(720 * 1280 * 4,), np.dtype[np.uint16]]
    runtime = Runtime(stream, [image, edges_image, *endpoints])
    return Program(iron.get_current_device(), runtime, workers=workers).resolve_program()


if __name__ == "__main__":
    iron.set_current_device(NPU1Col3())
    edges.compile(xclbin_path=Path("fsr.xclbin"), inst_path=Path("fsr.insts"))
