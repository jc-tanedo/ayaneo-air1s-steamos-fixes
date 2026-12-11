FROM docker.io/library/ubuntu:24.04@sha256:168a88cc61bdd95c8f871e3903d4e0a525e340c2b28a70dadd6d1503ecc7c391 AS runtime
ARG DEBIAN_FRONTEND=noninteractive
RUN apt-get update && apt-get install -y --no-install-recommends ca-certificates python3-venv && rm -rf /var/lib/apt/lists/*
COPY amd-xrt.asc /usr/share/keyrings/amd-xrt.asc
RUN echo 'deb [signed-by=/usr/share/keyrings/amd-xrt.asc] https://ppa.launchpadcontent.net/amd-team/xrt/ubuntu noble main' > /etc/apt/sources.list.d/amd-xrt.list && apt-get update && apt-get install -y --no-install-recommends libxrt-utils-npu python3-xrt && rm -rf /var/lib/apt/lists/*
RUN python3 -m venv --system-site-packages /opt/trial && /opt/trial/bin/pip --disable-pip-version-check install --no-cache-dir numpy opencv-python-headless
ENV PATH=/opt/trial/bin:$PATH
RUN python -c 'import pyxrt, numpy, cv2'

# The Ubuntu compiler's DRM headers predate Phoenix. Reuse the kernel UAPI
# header shipped by the same pinned Arch base as the Gamescope SDK.
FROM docker.io/library/archlinux:base-devel@sha256:4ae23828f35c51930f5c86bb48832100e371907cd9762bd1a1ff5dcee6dae062 AS linux-uapi

FROM runtime AS compiler
RUN apt-get update && apt-get install -y --no-install-recommends clang lld llvm uuid-dev binutils g++ python3-dev pybind11-dev libxrt-dev && rm -rf /var/lib/apt/lists/*
COPY --from=linux-uapi /usr/include/drm/amdxdna_accel.h /usr/include/drm/amdxdna_accel.h
COPY wheels/ /wheels/
RUN pip install --no-cache-dir /wheels/*.whl cloudpickle ml_dtypes
ENV MLIR_AIE_INSTALL_DIR=/opt/trial/lib/python3.12/site-packages/mlir_aie
ENV PEANO_INSTALL_DIR=/opt/trial/lib/python3.12/site-packages/llvm-aie
ENV PATH=${MLIR_AIE_INSTALL_DIR}/bin:${PATH}
ENV PYTHONPATH=${MLIR_AIE_INSTALL_DIR}/python
ENV LD_LIBRARY_PATH=${MLIR_AIE_INSTALL_DIR}/lib
RUN python -c 'import aie.iron; from aie.iron.kernels.vision import resize_linear' && command -v xclbinutil
