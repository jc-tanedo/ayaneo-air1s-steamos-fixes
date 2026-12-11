#!/usr/bin/env bash
set -euo pipefail
if [[ $# != 1 ]]; then echo "Usage: $0 OUTPUT_DIRECTORY" >&2; exit 2; fi
engine=${AIR1S_BUILD_ENGINE:-docker}
user_args=(--user "$(id -u):$(id -g)")
if [[ $engine == podman ]]; then user_args+=(--userns=keep-id); fi
src=$(cd -- "$(dirname -- "$0")" && pwd)
mkdir -p -- "$1"
out=$(cd -- "$1" && pwd)
if [[ $out == "$src" ]]; then echo "Choose a separate output directory." >&2; exit 2; fi
mkdir -p "$out/toolchain/wheels"
build=$out/toolchain

fetch() {
    local url=$1 file=$2 digest=$3
    if ! echo "$digest  $file" | sha256sum --check --status; then
        curl --fail --location --retry 2 "$url" -o "$file.part"
        echo "$digest  $file.part" | sha256sum --check --status
        mv -- "$file.part" "$file"
    fi
}
aie_source=https://raw.githubusercontent.com/Xilinx/mlir-aie/c0d1d98a97cc87e7571b0a931c118074e19410ed
fetch "$aie_source/test/python/npu/resize_linear_design.py" "$out/resize_linear_design.py" f2f77fd5b7df73223ac4a501d0654cfde763c1b2d0a33d167551dec0fcfabb6a
fetch "$aie_source/LICENSE" "$out/LICENSE-mlir-aie" a12f12d8de982f1a526f96b46d03abd5cf3a3fe2d0935a847f0aeb11fe980e85
fetch https://raw.githubusercontent.com/Xilinx/VTD/0d095547c3e4c78a11668e521c53e23c1dfb92fc/archive/phx/xrt_smi_phx.a "$out/xrt_smi_phx.a" 4ee9886599d9d906068a59e71386a8cba62132bfb52e55a695bbc382297ef067
mlir=mlir_aie-1.5.1.dev20+gc0d1d98-cp312-cp312-manylinux_2_35_x86_64.whl
peano=llvm_aie-22.0.0.2026120701+1ebbbcbd-py3-none-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl
fetch "https://github.com/Xilinx/mlir-aie/releases/download/latest-wheels-5/$mlir" "$build/wheels/$mlir" 7c5a779a8e1b47fef68956a3061c67ae8cdf752f5a3e8205b7a7c9c1d7bac4b2
fetch "https://github.com/Xilinx/llvm-aie/releases/download/nightly/$peano" "$build/wheels/$peano" 859255d7a0ebeda6322d87986bbe08407f58a515adf330adc6530df21bbdfe8f
key=F83FE7BE8F1A44E83CDA3625D47169167A18444E
curl -fsSL "https://keyserver.ubuntu.com/pks/lookup?op=get&search=0x$key" -o "$build/amd-xrt.asc"
[[ $(gpg --show-keys --with-colons "$build/amd-xrt.asc" | awk -F: '$1=="pub" {primary=1} $1=="fpr" && primary {print $10; primary=0}') == "$key" ]]
cp "$src/Dockerfile" "$build/"
"$engine" build --target runtime -t docker.io/library/air1s-npu-trial-runtime:local "$build"
"$engine" build --target compiler -t docker.io/library/air1s-npu-trial-compiler:local "$build"
cp "$src"/{compile-stripe.py,build-fast.py,scale.cc,build-fsr.py,fsr.cc,test-fsr.py,test-slots.py,frame-trial.py,try-scaler.sh,check-npu.sh,test-direct-commands.sh,npu-boot.py,npu-worker.py,start-worker.sh,session-gamescope,trial-qam.sh,test-pacing.py,test-fullscreen.py} "$out/"
# Match the runtime's GCC-built pyxrt bindings for the shared buffer adapter.
"$engine" run --rm --network none "${user_args[@]}" -v "$src:/src:ro" -v "$out:/out" \
    docker.io/library/air1s-npu-trial-compiler:local sh -ec 'cc -O2 -static -Wall -Wextra -Werror -s /src/query-npu.c -o /out/query-npu && g++ -O2 -std=c++17 -shared -fPIC -fvisibility=hidden \
    $(/usr/bin/python3-config --includes) -I/usr/include/xrt /src/shared-bo.cpp -lxrt_coreutil -o /out/air1s_buffers.so'
for script in compile-stripe.py build-fast.py build-fsr.py; do
    "$engine" run --rm --network none "${user_args[@]}" -e HOME=/tmp \
        -e PYTHONDONTWRITEBYTECODE=1 -v "$out:/trial" -w /trial docker.io/library/air1s-npu-trial-compiler:local python "$script"
done
echo "Compiled the three Phoenix kernels. The runtime tag is docker.io/library/air1s-npu-trial-runtime:local."
