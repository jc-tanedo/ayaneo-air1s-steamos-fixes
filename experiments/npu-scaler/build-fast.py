from pathlib import Path

import aie.iron as iron
import numpy as np
from aie.iron import ExternalFunction, In, ObjectFifo, Out, Program, Runtime, Worker
from aie.iron.device import NPU1Col1


@iron.jit
def scale(source: In, display: Out):
    line_pair = np.ndarray[(2 * 1280,), np.dtype[np.uint32]]
    line_triple = np.ndarray[(3 * 1920,), np.dtype[np.uint32]]
    fn = ExternalFunction("scale_pair", source_file=str(Path(__file__).with_name("scale.cc").resolve()),
                          arg_types=[line_pair, line_triple])
    input_rows = ObjectFifo(line_pair, name="input_rows", depth=2)
    output_rows = ObjectFifo(line_triple, name="output_rows", depth=1)

    def core(input_fifo, output_fifo, scale_pair):
        src = input_fifo.acquire(1)
        dst = output_fifo.acquire(1)
        scale_pair(src, dst)
        output_fifo.release(1)
        input_fifo.release(1)

    def stream(src, dst, reader, writer):
        reader.fill(src)
        writer.drain(dst, wait=True)

    worker = Worker(core, [input_rows.cons(), output_rows.prod(), fn])
    input_type = np.ndarray[(720*1280,), np.dtype[np.uint32]]
    output_type = np.ndarray[(1080*1920,), np.dtype[np.uint32]]
    runtime = Runtime(stream, [input_type, output_type, input_rows.prod(), output_rows.cons()])
    return Program(iron.get_current_device(), runtime, workers=[worker]).resolve_program()


if __name__ == "__main__":
    iron.set_current_device(NPU1Col1())
    scale.compile(xclbin_path=Path("fast.xclbin"), inst_path=Path("fast.insts"))
