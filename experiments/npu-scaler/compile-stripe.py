from pathlib import Path

from aie.iron import set_current_device
from aie.iron.device import NPU1Col1
from resize_linear_design import resize_rows


set_current_device(NPU1Col1())
design = resize_rows.specialize(
    sizes=((720, 164, 1080, 246),), in_bytes=512, out_bytes=768, full_elf=False
)
design.compile(xclbin_path=Path("stripe.xclbin"), inst_path=Path("stripe.insts"))
