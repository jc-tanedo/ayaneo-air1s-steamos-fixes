#!/usr/bin/env bash
set -euo pipefail
if [[ $# != 2 ]]; then echo "Usage: $0 OUTPUT_DIRECTORY VALVE_KEYRING_DIRECTORY" >&2; exit 2; fi
engine=${AIR1S_BUILD_ENGINE:-docker}
user_args=(--user "$(id -u):$(id -g)")
if [[ $engine == podman ]]; then user_args+=(--userns=keep-id); fi
src=$(cd -- "$(dirname -- "$0")" && pwd)
keys=$(realpath "$2")
mkdir -p "$1"
out=$(realpath "$1")
[[ $out != "$src" ]]
work=$(mktemp -d "$out/gamescope-build.XXXXXXXX")
sdk=$work/sdk
mkdir "$sdk"
cp -- "$keys"/holo{.gpg,-trusted,-revoked} "$sdk/"
cp "$src/Gamescope.Dockerfile" "$sdk/Dockerfile"
"$engine" build --tag docker.io/library/air1s-gamescope-sdk:3.9 "$sdk"
git clone --depth 1 --branch 3.16.30.2 --recurse-submodules --shallow-submodules \
    https://github.com/ValveSoftware/gamescope.git "$work/src"
[[ $(git -C "$work/src" rev-parse HEAD) == aa1b5879624dcc26efc21f57229ccca8e7809ae7 ]]
git -C "$work/src" apply "$src/gamescope-npu.patch"
# Meson fetches the revisions pinned in glm.wrap and stb.wrap on first setup.
"$engine" run --rm "${user_args[@]}" -e HOME=/tmp -v "$work/src:/src" -w /src \
    docker.io/library/air1s-gamescope-sdk:3.9 sh -ec 'meson setup build --prefix=/usr --buildtype=release \
    -Denable_gamescope_wsi_layer=false -Denable_tests=false -Dbenchmark=disabled && ninja -C build -j6 src/gamescope'
install -m 0755 "$work/src/build/src/gamescope" "$out/gamescope-npu"
mkdir -p "$work/frontend/src"
cp "$src/decky"/{plugin.json,package.json,pnpm-lock.yaml,rollup.config.js,tsconfig.json} "$work/frontend/"
cp "$src/decky/src/index.tsx" "$work/frontend/src/"
if [[ $engine == podman ]]; then
    "$engine" run --rm "${user_args[@]}" -e HOME=/tmp -v "$work/frontend:/app" -w /app \
        docker.io/library/node:22-bookworm sh -ec 'npx --yes pnpm@10.15.1 install --frozen-lockfile && npx --yes pnpm@10.15.1 build'
else
    (cd "$work/frontend" && pnpm install --frozen-lockfile && pnpm build)
fi
install -d "$out/decky/dist"
install -m 0644 "$src/decky"/{main.py,package.json,plugin.json} "$out/decky/"
install -m 0644 "$work/frontend/dist/index.js" "$out/decky/dist/"
echo "Built the Gaming Mode compositor and Decky plugin in $out."
